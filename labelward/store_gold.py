"""Gold known-answer tasks mixed into a batch.

The QA lead supplies tasks whose answer is already known. They are
real items in the batch, assigned and answered like any other task,
so a labeler cannot tell them apart; the expected answer lives only
in gold_tasks and on the lead's gold screen. Gold items are excluded
from list_items, which is what agreement, quality, delivery finals
and batch counts read, so gold never enters those numbers. The
score is correct / answered per labeler over active gold tasks;
with nothing answered the score is undefined, never invented, and
no pass bar is set by the program.
"""

import csv
import io
from typing import TypedDict

from .store_batches_types import BatchRow
from .store_common import (
    StoreError,
    check_no_control_chars,
    check_text_length,
    identity_key,
    now_iso,
)
from .store_contract import StoreContract
from .store_gold_reports import GoldDecisionRow4025 as GoldDecisionRow4025
from .store_gold_reports import GoldRow as GoldRow
from .store_gold_reports import GoldScoreRow as GoldScoreRow
from .store_gold_reports import StoreGoldReportsMixin


class GoldImportResult(TypedDict):
    added: int


class StoreGoldMixin(StoreGoldReportsMixin, StoreContract):
    # ------------------------------------------------------------- helpers
    def _gold_batch(self, batch_id: int) -> BatchRow:
        batch = self.get_batch(batch_id)
        if batch is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        if batch["task_type"] != "classification":
            raise StoreError(
                "gold known-answer tasks need an expected label, so they "
                f"fit classification batches; this batch is "
                f"{batch['task_type']} and no gold was added"
            )
        return batch

    def _refuse_gold_item(self, item_id: int, what: str) -> None:
        """A known-answer task has no final to set or exclude.

        Gold items are real rows, so a direct adjudicate, accept,
        or exclude POST naming one would otherwise write a final
        or exclusion for a task that never enters agreement or
        delivery; refuse it by name and save nothing.
        """
        row = self.db.execute(
            "SELECT external_id FROM items WHERE id = ? AND EXISTS "
            "(SELECT 1 FROM gold_tasks g WHERE g.item_id = items.id)",
            (item_id,),
        ).fetchone()
        if row is not None:
            raise StoreError(
                f"task {row['external_id']} is a gold known-answer task; "
                f"it has no final to {what} and never enters delivery, "
                "so nothing was saved"
            )

    @staticmethod
    def _gold_actor(actor: str | None) -> str:
        check_no_control_chars(actor or "", "who recorded this")
        name = (actor or "").strip()
        if not name:
            raise StoreError("say who recorded this; nothing was changed")
        return name

    def _expected_label(self, batch: BatchRow, typed: str) -> str | None:
        key = identity_key(typed)
        for label in batch["label_set"]:
            if identity_key(label) == key:
                return label
        return None

    def _spread_gold_positions(self, batch_id: int) -> None:
        """Renumber positions so gold tasks sit spread through the
        batch instead of grouped at the end of a labeler's queue;
        real tasks keep their relative order."""
        rows = self.db.execute(
            "SELECT i.id, EXISTS (SELECT 1 FROM gold_tasks g "
            "WHERE g.item_id = i.id) AS is_gold FROM items i "
            "WHERE i.batch_id = ? ORDER BY i.position, i.id",
            (batch_id,),
        ).fetchall()
        real = [int(r["id"]) for r in rows if not r["is_gold"]]
        gold = [int(r["id"]) for r in rows if r["is_gold"]]
        if not gold:
            return
        merged: list[int] = []
        gi = 0
        for index, item_id in enumerate(real):
            while gi < len(gold) and (gi + 1) * (len(real) + 1) <= (index + 1) * (
                len(gold) + 1
            ):
                merged.append(gold[gi])
                gi += 1
            merged.append(item_id)
        merged.extend(gold[gi:])
        for position, item_id in enumerate(merged, start=1):
            self.db.execute(
                "UPDATE items SET position = ? WHERE id = ?", (position, item_id)
            )

    def _insert_gold(
        self,
        batch: BatchRow,
        external_id: str,
        text: str,
        expected_label: str,
        actor: str,
    ) -> int:
        position = int(
            self.db.execute(
                "SELECT COALESCE(MAX(position), 0) + 1 AS p FROM items "
                "WHERE batch_id = ?",
                (batch["id"],),
            ).fetchone()["p"]
        )
        cur = self.db.execute(
            "INSERT INTO items (batch_id, external_id, text, image, width, "
            "height, metadata_json, source_json, position) "
            "VALUES (?, ?, ?, NULL, NULL, NULL, '{}', '{}', ?)",
            (batch["id"], external_id, text, position),
        )
        item_id = int(cur.lastrowid or 0)
        self.db.execute(
            "INSERT INTO gold_tasks (item_id, batch_id, expected_label, "
            "status, set_by, created_at) VALUES (?, ?, ?, 'active', ?, ?)",
            (item_id, batch["id"], expected_label, actor, now_iso()),
        )
        return item_id

    # ------------------------------------------------------------- writing
    def add_gold_task(
        self,
        batch_id: int,
        external_id: str | None,
        text: str | None,
        expected_label: str | None,
        actor: str | None,
    ) -> int:
        batch = self._gold_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        who = self._gold_actor(actor)
        check_no_control_chars(external_id or "", "gold task id")
        check_no_control_chars(text or "", "gold task text", allow_newlines=True)
        check_text_length(text, "gold task text", limit=100_000)
        ext = (external_id or "").strip()
        body = (text or "").strip()
        if not ext:
            raise StoreError("gold task id is required; nothing was added")
        if not body:
            raise StoreError("gold task text is required; nothing was added")
        expected = self._expected_label(batch, (expected_label or "").strip())
        if expected is None:
            raise StoreError(
                f"expected label {expected_label!r} is not in this batch's "
                f"label set ({', '.join(batch['label_set'])}); "
                "nothing was added"
            )
        with self._lock, self.db:
            clash = self.db.execute(
                "SELECT id FROM items WHERE batch_id = ? AND external_id = ?",
                (batch_id, ext),
            ).fetchone()
            if clash:
                raise StoreError(
                    f"task id {ext!r} already exists in this batch; nothing was added"
                )
            item_id = self._insert_gold(batch, ext, body, expected, who)
            self._spread_gold_positions(batch_id)
            self._event(batch_id, item_id, "gold_added", who, f"gold task {ext} added")
        return item_id

    def import_gold_csv(
        self, batch_id: int, raw: bytes, actor: str | None
    ) -> GoldImportResult:
        """Import gold tasks from CSV: external_id,text,expected_label.

        Every problem is named by line and the whole file imports
        nothing when any line is wrong, so a half-known gold set is
        never scored as if it were the set the lead sent.
        """
        batch = self._gold_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        who = self._gold_actor(actor)
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise StoreError(
                "gold file is not UTF-8 text; 0 gold tasks imported"
            ) from None
        rows = list(csv.reader(io.StringIO(text)))
        if not rows:
            raise StoreError("gold file is empty; 0 gold tasks imported")
        header = [cell.strip() for cell in rows[0]]
        if header != ["external_id", "text", "expected_label"]:
            raise StoreError(
                "gold file header must be external_id,text,expected_label "
                f"(got {','.join(header) or 'nothing'}); "
                "0 gold tasks imported"
            )
        existing = {
            str(r["external_id"])
            for r in self.db.execute(
                "SELECT external_id FROM items WHERE batch_id = ?", (batch_id,)
            )
        }
        errors: list[str] = []
        seen: set[str] = set()
        parsed: list[tuple[str, str, str]] = []
        for line_no, row in enumerate(rows[1:], start=2):
            if not row or all(not cell.strip() for cell in row):
                continue
            if len(row) != 3:
                errors.append(
                    f"line {line_no}: {len(row)} fields, expected 3 "
                    "(external_id, text, expected_label)"
                )
                continue
            ext, body, typed = (cell.strip() for cell in row)
            if not ext:
                errors.append(f"line {line_no}: external_id is blank")
                continue
            if ext in seen or ext in existing:
                errors.append(
                    f"line {line_no}: task id {ext!r} already exists "
                    "in this batch or earlier in the file"
                )
                continue
            seen.add(ext)
            if not body:
                errors.append(f"line {line_no}: text is blank for {ext!r}")
                continue
            expected = self._expected_label(batch, typed)
            if expected is None:
                errors.append(
                    f"line {line_no}: expected label {typed!r} is not in "
                    f"the label set ({', '.join(batch['label_set'])})"
                )
                continue
            parsed.append((ext, body, expected))
        if errors:
            raise StoreError(
                f"0 gold tasks imported; {len(errors)} problem(s): " + "; ".join(errors)
            )
        if not parsed:
            raise StoreError("gold file has no task rows; 0 gold tasks imported")
        with self._lock, self.db:
            for ext, body, expected in parsed:
                self._insert_gold(batch, ext, body, expected, who)
            self._spread_gold_positions(batch_id)
            self._event(
                batch_id,
                None,
                "gold_imported",
                who,
                f"{len(parsed)} gold tasks imported",
            )
        return {"added": len(parsed)}

    def assign_gold(
        self, batch_id: int, labeler_ids: list[int], actor: str | None
    ) -> int:
        """Assign every active gold task to each chosen labeler.

        Assignments already present are kept as they stand, so
        assigning again after adding more gold fills only the gaps.
        """
        batch = self._gold_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        who = self._gold_actor(actor)
        if not labeler_ids:
            raise StoreError(
                "choose at least one labeler for the gold tasks; nothing was assigned"
            )
        known = {entry["id"]: entry for entry in self.list_labelers()}
        unknown = [lid for lid in labeler_ids if lid not in known]
        if unknown:
            raise StoreError(f"labeler id {unknown[0]} not found; nothing was assigned")
        for labeler_id in labeler_ids:
            labeler = known[labeler_id]
            if labeler.get("status") == "left":
                raise StoreError(
                    f"{labeler['name']} left the team "
                    f"({labeler.get('left_date') or labeler['left_at']}: "
                    f"{labeler['left_reason']}) "
                    "and gets no new gold assignments; nothing was assigned. "
                    "Reactivate them on the Labelers screen if that "
                    "record is wrong"
                )
        created = 0
        with self._lock, self.db:
            gold_items = [
                int(r["item_id"])
                for r in self.db.execute(
                    "SELECT item_id FROM gold_tasks WHERE batch_id = ? "
                    "AND status = 'active' ORDER BY item_id",
                    (batch_id,),
                )
            ]
            for item_id in gold_items:
                on_item = int(
                    self.db.execute(
                        "SELECT COUNT(*) AS n FROM assignments WHERE item_id = ?",
                        (item_id,),
                    ).fetchone()["n"]
                )
                for labeler_id in labeler_ids:
                    present = self.db.execute(
                        "SELECT id FROM assignments WHERE item_id = ? "
                        "AND labeler_id = ?",
                        (item_id, labeler_id),
                    ).fetchone()
                    if present:
                        continue
                    self._insert_assignment(
                        batch_id,
                        item_id,
                        labeler_id,
                        "primary" if on_item == 0 else "overlap",
                        "pending",
                        batch.get("instruction_version_id"),
                    )
                    on_item += 1
                    created += 1
            if created:
                self._event(
                    batch_id,
                    None,
                    "gold_assigned",
                    who,
                    f"{created} gold assignments created",
                )
        return created

    def set_gold_status(
        self,
        batch_id: int,
        item_id: int,
        status: str,
        actor: str | None,
        reason: str | None,
    ) -> None:
        """Withdraw or restore one gold task, with reason and history.

        A withdrawn gold task stays out of agreement and delivery
        counts and out of the score; answers already given are kept
        and score again if the task is restored.
        """
        self._gold_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        who = self._gold_actor(actor)
        check_no_control_chars(reason or "", "reason", allow_newlines=True)
        why = (reason or "").strip()
        if not why:
            raise StoreError("say why; nothing was changed")
        if status not in ("active", "withdrawn"):
            raise StoreError(f"unknown gold status {status!r}; nothing changed")
        with self._lock, self.db:
            row = self.db.execute(
                "SELECT g.status, i.external_id FROM gold_tasks g "
                "JOIN items i ON i.id = g.item_id "
                "WHERE g.item_id = ? AND g.batch_id = ?",
                (item_id, batch_id),
            ).fetchone()
            if row is None:
                raise StoreError("gold task not found; nothing was changed")
            if str(row["status"]) == status:
                raise StoreError(
                    f"gold task {row['external_id']} is already {status}; "
                    "nothing was changed"
                )
            self.db.execute(
                "UPDATE gold_tasks SET status = ?, status_by = ?, "
                "status_reason = ?, status_at = ? WHERE item_id = ?",
                (status, who, why, now_iso(), item_id),
            )
            self._event(
                batch_id,
                item_id,
                "gold_withdrawn" if status == "withdrawn" else "gold_restored",
                who,
                f"gold task {row['external_id']} {status}: {why}",
            )

    # ------------------------------------------------------------- reading
