"""Span review queue storage (span_review.py)."""

import json
import sqlite3
from collections import Counter
from typing import TypedDict, cast

from .queue_common import (
    QueueEntryFields,
    QueueKind,
    queue_add,
    queue_correct_entry,
    queue_decision_events,
    queue_rows,
    queue_withdraw,
)
from .span_review import (
    SpanReviewCandidate,
    SpanReviewRow,
    SpanReviewSummary,
    span_review_csv,
    span_review_summary,
)
from .store_common import StoreError
from .store_contract import StoreContract
from .store_row_lookup import batch_row

_KIND = QueueKind(
    items_table="span_review_items",
    history_table="span_review_history",
    person_column="reviewer",
    kind_word="span review",
    entry_label="span review entry",
    person_label="span reviewer",
    eligibility_message=(
        "only a task whose span sets differ can enter the "
        "span review queue; this task is not one, nothing was saved"
    ),
    subject_key="task",
    extra_key="answers",
)


class SpanReviewDecisionRow(TypedDict):
    batch_name: str
    task: str
    reviewer: str
    old_value: str
    new_value: str
    reason: str
    actor: str
    created_at: str


Span = tuple[str, int, int]


def _spans_of(annotations_json: str) -> list[Span]:
    """Stored annotations that carry text-span offsets, as spans."""
    spans: list[Span] = []
    try:
        annotations = json.loads(annotations_json)
    except (TypeError, ValueError):
        return spans
    if not isinstance(annotations, list):
        return spans
    for ann in annotations:
        if not isinstance(ann, dict):
            continue
        extra = ann.get("extra")
        if not isinstance(extra, dict):
            continue
        start, end = extra.get("start"), extra.get("end")
        label = ann.get("label")
        if (
            isinstance(label, str)
            and isinstance(start, int)
            and not isinstance(start, bool)
            and isinstance(end, int)
            and not isinstance(end, bool)
            and 0 <= start <= end
        ):
            spans.append((label, start, end))
    return spans


class StoreSpanReviewMixin(StoreContract):
    def _span_review_batch(self, batch_id: int) -> None:
        if self.get_batch(batch_id) is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")

    def _span_review_candidates(self, batch_id: int) -> list[SpanReviewCandidate]:
        candidates: list[SpanReviewCandidate] = []
        for item in self.db.execute(
            "SELECT id, external_id FROM items WHERE batch_id = ? ORDER BY id",
            (batch_id,),
        ):
            answers = self.db.execute(
                "SELECT l.name, s.annotations_json FROM submissions s "
                "JOIN labelers l ON l.id = s.labeler_id "
                "WHERE s.item_id = ? AND s.status = 'active' "
                "ORDER BY l.name",
                (item["id"],),
            ).fetchall()
            span_sets: list[tuple[str, list[Span]]] = []
            for row in answers:
                spans = _spans_of(str(row["annotations_json"]))
                if spans:
                    span_sets.append((str(row["name"]), spans))
            if len(span_sets) < 2:
                continue
            first = Counter(span_sets[0][1])
            if all(Counter(spans) == first for _, spans in span_sets[1:]):
                continue
            summary = "; ".join(
                f"{name}: "
                + ", ".join(
                    f"{label}[{start},{end}]" for label, start, end in sorted(spans)
                )
                for name, spans in span_sets
            )
            candidates.append(
                {
                    "item_id": int(item["id"]),
                    "external_id": str(item["external_id"]),
                    "answers": summary,
                }
            )
        return candidates

    def _span_review_candidate_ids(self, batch_id: int) -> set[int]:
        return {c["item_id"] for c in self._span_review_candidates(batch_id)}

    def add_span_review_item(
        self,
        batch_id: int,
        item_id: int,
        reviewer: str,
        assigned_date: str,
        note: str,
        state: str,
        actor: str,
        done_date: str | None = None,
        done_by: str | None = None,
        done_note: str | None = None,
    ) -> int:
        self._span_review_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        entry = QueueEntryFields(
            item_id, reviewer, assigned_date, note, state, done_date, done_by, done_note
        )
        return queue_add(
            self.db,
            _KIND,
            batch_id,
            entry,
            actor,
            lambda: self._span_review_candidate_ids(batch_id),
        )

    def _span_review_row(self, batch_id: int, entry_id: int) -> sqlite3.Row:
        return batch_row(
            self.db,
            "SELECT * FROM span_review_items WHERE id = ? AND batch_id = ?",
            "span review entry",
            entry_id=entry_id,
            batch_id=batch_id,
        )

    def correct_span_review_item(
        self,
        batch_id: int,
        entry_id: int,
        item_id: int,
        reviewer: str,
        assigned_date: str,
        note: str,
        state: str,
        reason: str,
        actor: str,
        done_date: str | None = None,
        done_by: str | None = None,
        done_note: str | None = None,
    ) -> None:
        self._span_review_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        row = self._span_review_row(batch_id, entry_id)
        queue_correct_entry(
            self.db,
            _KIND,
            batch_id,
            entry_id,
            row,
            item_id,
            reviewer,
            assigned_date,
            note,
            state,
            reason,
            actor,
            lambda: self._span_review_candidate_ids(batch_id),
            done_date=done_date,
            done_by=done_by,
            done_note=done_note,
        )

    def _span_review_withdraw(
        self, batch_id: int, entry_id: int, reason: str, actor: str, withdraw: bool
    ) -> None:
        self._span_review_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        row = self._span_review_row(batch_id, entry_id)
        queue_withdraw(self.db, _KIND, batch_id, entry_id, row, reason, actor, withdraw)

    def withdraw_span_review_item(
        self, batch_id: int, entry_id: int, reason: str, actor: str
    ) -> None:
        self._span_review_withdraw(batch_id, entry_id, reason, actor, True)

    def restore_span_review_item(
        self, batch_id: int, entry_id: int, reason: str, actor: str
    ) -> None:
        self._span_review_withdraw(batch_id, entry_id, reason, actor, False)

    def span_review(self, batch_id: int) -> SpanReviewSummary:
        self._span_review_batch(batch_id)
        candidates = self._span_review_candidates(batch_id)
        answers = {c["item_id"]: c["answers"] for c in candidates}
        rows = cast(
            "list[SpanReviewRow]", queue_rows(self.db, _KIND, batch_id, answers)
        )
        return span_review_summary(candidates, rows)

    def span_review_csv(self, batch_id: int) -> str:
        return span_review_csv(self.span_review(batch_id))

    def list_span_review_decision_events(self) -> list[SpanReviewDecisionRow]:
        """Every recorded span review decision, newest first."""
        return cast(
            "list[SpanReviewDecisionRow]", queue_decision_events(self.db, _KIND)
        )
