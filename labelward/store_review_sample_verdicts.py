"""Review-sample verdicts, sample status, and the sample export."""

import io
import math
import sqlite3
from typing import TYPE_CHECKING, TypedDict

from .csv_writer import csv_writer
from .store_common import (
    BatchKindDecisionRow,
    KindDecisionRow,
    StoreError,
    _csv_cell,
    batch_kind_decision_events,
    check_name_length,
    check_text_length,
    identity_key,
    kind_decision_events,
    now_iso,
)
from .store_contract import StoreContract

WILSON_Z = {90: 1.644854, 95: 1.959964, 99: 2.575829}


def wilson_interval(errors: int, reviewed: int, confidence: int) -> tuple[float, float]:
    """Wilson score interval for errors/reviewed at ``confidence``%."""
    z = WILSON_Z[confidence]
    p = errors / reviewed
    denominator = 1 + z * z / reviewed
    centre = (p + z * z / (2 * reviewed)) / denominator
    half = (
        z
        * math.sqrt(p * (1 - p) / reviewed + z * z / (4 * reviewed * reviewed))
        / denominator
    )
    return (max(0.0, centre - half), min(1.0, centre + half))


class ReviewSampleRow(TypedDict):
    id: int
    batch_id: int
    size: int
    seed: int
    confidence: int
    population: int
    drawn_by: str
    drawn_at: str
    status: str
    cancelled_by: str | None
    cancel_reason: str | None
    reviewed: int
    errors: int


SampleDecisionRow4024 = BatchKindDecisionRow


class ReviewSampleItemRow(TypedDict):
    item_id: int
    external_id: str
    text: str | None
    image: str | None
    final_text: str
    verdict: str | None
    reviewer: str | None
    note: str | None
    reviewed_at: str | None


class ReviewSampleDetailRow(ReviewSampleRow):
    items: list[ReviewSampleItemRow]
    error_rate: float | None
    interval_low: float | None
    interval_high: float | None
    census: bool


ReviewVerdictDecisionRow4013 = KindDecisionRow


def _sample_row(row: sqlite3.Row) -> ReviewSampleRow:
    return {
        "id": int(row["id"]),
        "batch_id": int(row["batch_id"]),
        "size": int(row["size"]),
        "seed": int(row["seed"]),
        "confidence": int(row["confidence"]),
        "population": int(row["population"]),
        "drawn_by": str(row["drawn_by"]),
        "drawn_at": str(row["drawn_at"]),
        "status": str(row["status"]),
        "cancelled_by": row["cancelled_by"],
        "cancel_reason": row["cancel_reason"],
        "reviewed": int(row["reviewed"]),
        "errors": int(row["errors"]),
    }


_SAMPLE_SELECT = """
SELECT s.*,
  (SELECT COUNT(*) FROM review_sample_items i
   WHERE i.sample_id = s.id AND i.verdict IS NOT NULL) AS reviewed,
  (SELECT COUNT(*) FROM review_sample_items i
   WHERE i.sample_id = s.id AND i.verdict = 'error') AS errors
FROM review_samples s
"""


class StoreReviewSampleVerdictsMixin(StoreContract):
    if TYPE_CHECKING:

        def get_review_sample(self, sample_id: int) -> ReviewSampleDetailRow | None: ...

        def _active_sample(self, batch_id: int, sample_id: int) -> ReviewSampleRow: ...

    def _refuse_left_reviewer(self, who: str) -> None:
        """A verdict stamped today cannot be a left labeler's work.

        A registered labeler recorded as left before today no
        longer works here, so recording or clearing a verdict in
        her name is refused naming the left date. An unregistered
        reviewer is not refused.
        """
        today = now_iso()[:10]
        for row in self.db.execute(
            "SELECT name, status, left_date, left_reason FROM labelers"
        ):
            if identity_key(str(row["name"])) != identity_key(who):
                continue
            left_date = str(row["left_date"] or "")
            if row["status"] == "left" and left_date and left_date < today:
                raise StoreError(
                    f"{row['name']} is recorded as left on {left_date} "
                    f"({row['left_reason']}), so a review verdict "
                    "recorded today cannot be theirs; nothing was saved"
                )
            return

    def record_review_verdict(
        self,
        batch_id: int,
        sample_id: int,
        item_id: int,
        verdict: str,
        reviewer: str,
        note: str,
    ) -> None:
        self._active_sample(batch_id, sample_id)
        if verdict not in ("correct", "error"):
            raise StoreError(
                f"verdict must be correct or error, got {verdict!r}; nothing was saved"
            )
        who = reviewer.strip()
        if not who:
            raise StoreError("who reviewed is required; nothing was saved")
        check_name_length(who, "who reviewed")
        self._refuse_left_reviewer(who)
        check_text_length(note, "review note")
        with self.db:
            cursor = self.db.execute(
                "UPDATE review_sample_items SET verdict = ?, "
                "reviewer = ?, note = ?, reviewed_at = ? "
                "WHERE sample_id = ? AND item_id = ?",
                (verdict, who, note.strip() or None, now_iso(), sample_id, item_id),
            )
            if cursor.rowcount != 1:
                raise StoreError(
                    f"task {item_id} is not in review sample "
                    f"{sample_id}; nothing was saved"
                )
            self._event(
                batch_id,
                item_id,
                "review_verdict",
                who,
                f"sample {sample_id}: {verdict}",
            )

    def clear_review_verdict(
        self, batch_id: int, sample_id: int, item_id: int, actor: str
    ) -> None:
        self._active_sample(batch_id, sample_id)
        who = actor.strip()
        if not who:
            raise StoreError("who clears the verdict is required; nothing changed")
        check_name_length(who, "who clears the verdict")
        self._refuse_left_reviewer(who)
        with self.db:
            cursor = self.db.execute(
                "UPDATE review_sample_items SET verdict = NULL, "
                "reviewer = NULL, note = NULL, reviewed_at = NULL "
                "WHERE sample_id = ? AND item_id = ? AND verdict IS NOT NULL",
                (sample_id, item_id),
            )
            if cursor.rowcount != 1:
                raise StoreError(
                    f"task {item_id} has no verdict in review sample "
                    f"{sample_id} to clear; nothing changed"
                )
            self._event(
                batch_id, item_id, "review_verdict_cleared", who, f"sample {sample_id}"
            )

    def list_review_verdict_decision_events4013(
        self,
    ) -> list[ReviewVerdictDecisionRow4013]:
        """Every recorded review verdict decision, newest first."""
        return kind_decision_events(
            self.db, ["review_verdict", "review_verdict_cleared"]
        )

    def set_review_sample_status(
        self, batch_id: int, sample_id: int, status: str, actor: str, reason: str
    ) -> None:
        self._refuse_archived_batch(batch_id)
        who = actor.strip()
        if not who:
            raise StoreError("who does this is required; nothing changed")
        check_name_length(who, "who does this")
        row = self.db.execute(
            "SELECT status FROM review_samples WHERE id = ? AND batch_id = ?",
            (sample_id, batch_id),
        ).fetchone()
        if row is None:
            raise StoreError(
                f"review sample {sample_id} not found in this batch; nothing changed"
            )
        if status == "cancelled":
            if row["status"] == "cancelled":
                raise StoreError(
                    f"review sample {sample_id} is already cancelled; nothing changed"
                )
            if not reason.strip():
                raise StoreError(
                    "cancelling a review sample needs a reason; nothing changed"
                )
            check_text_length(reason, "cancel reason")
            with self.db:
                self.db.execute(
                    "UPDATE review_samples SET status = 'cancelled', "
                    "cancelled_by = ?, cancel_reason = ? WHERE id = ?",
                    (who, reason.strip(), sample_id),
                )
                self._event(
                    batch_id,
                    None,
                    "review_sample_cancelled",
                    who,
                    f"sample {sample_id}: {reason.strip()}",
                )
        elif status == "active":
            if row["status"] == "active":
                raise StoreError(
                    f"review sample {sample_id} is already active; nothing changed"
                )
            with self.db:
                self.db.execute(
                    "UPDATE review_samples SET status = 'active', "
                    "cancelled_by = NULL, cancel_reason = NULL WHERE id = ?",
                    (sample_id,),
                )
                self._event(
                    batch_id, None, "review_sample_restored", who, f"sample {sample_id}"
                )
        else:
            raise StoreError(f"unknown sample status {status!r}; nothing changed")

    def list_sample_decision_events4024(
        self,
    ) -> list[SampleDecisionRow4024]:
        """Every recorded sample draw, cancellation, and
        restoration across batches, newest first."""
        return batch_kind_decision_events(
            self.db,
            [
                "review_sample_drawn",
                "review_sample_cancelled",
                "review_sample_restored",
            ],
        )

    def review_sample_csv(self, batch_id: int, sample_id: int) -> str:
        sample = self.get_review_sample(sample_id)
        if sample is None or sample["batch_id"] != batch_id:
            raise StoreError(
                f"review sample {sample_id} not found in this batch; "
                "nothing was exported"
            )
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(["key", "value"])
        for key, value in (
            ("batch_id", sample["batch_id"]),
            ("sample_id", sample["id"]),
            ("status", sample["status"]),
            ("size", sample["size"]),
            ("seed", sample["seed"]),
            ("confidence_percent", sample["confidence"]),
            ("population_finals", sample["population"]),
            ("reviewed", sample["reviewed"]),
            ("errors", sample["errors"]),
            (
                "error_rate",
                "" if sample["error_rate"] is None else f"{sample['error_rate']:.4f}",
            ),
            (
                "wilson_low",
                ""
                if sample["interval_low"] is None
                else f"{sample['interval_low']:.4f}",
            ),
            (
                "wilson_high",
                ""
                if sample["interval_high"] is None
                else f"{sample['interval_high']:.4f}",
            ),
            ("census", "yes" if sample["census"] else "no"),
            ("drawn_by", sample["drawn_by"]),
            ("drawn_at", sample["drawn_at"]),
        ):
            writer.writerow([key, _csv_cell(value)])
        writer.writerow([])
        writer.writerow(
            ["external_id", "final", "verdict", "reviewer", "note", "reviewed_at"]
        )
        for item in sample["items"]:
            writer.writerow(
                [
                    _csv_cell(item["external_id"]),
                    _csv_cell(item["final_text"]),
                    _csv_cell(item["verdict"] or ""),
                    _csv_cell(item["reviewer"] or ""),
                    _csv_cell(item["note"] or ""),
                    _csv_cell(item["reviewed_at"] or ""),
                ]
            )
        return out.getvalue()
