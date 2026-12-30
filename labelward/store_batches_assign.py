"""Batch assignment methods split from store_batches.py; behavior unchanged."""

import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable
from typing import TypedDict

from .store_common import StoreError, check_no_control_chars
from .store_contract import StoreContract
from .store_work_submit_types import _AssignmentBase


class _ExistingAssignment(TypedDict):
    """The assignment fields the overlap guard reads."""

    item_id: int
    labeler_id: int
    status: str


class AssignOutcome(TypedDict):
    """What assign_batch reports back to the screen."""

    created: int
    overlap_count: int
    overlap_items: list[str]
    unfilled: list[str]
    excluded_items: list[str]


class LabelerQueueRow(_AssignmentBase):
    """One assignments_for_labeler row: assignment plus task/batch names."""

    external_id: str
    text: str | None
    image: str | None
    batch_name: str
    task_type: str


class BatchAssignmentRow(TypedDict):
    """One assignments_for_batch row: assignment plus task/labeler names."""

    id: int
    item_id: int
    labeler_id: int
    kind: str
    status: str
    instruction_version_id: int | None
    created_at: str
    external_id: str
    labeler_name: str


class AllAssignmentRow4054(_AssignmentBase):
    """One list_all_assignments4054 row: assignment plus names."""

    batch_name: str
    external_id: str
    labeler_name: str


class StoreBatchesAssignMixin(StoreContract):
    # ------------------------------------------------------------ assignment

    def assign_batch(
        self,
        batch_id: int,
        labeler_ids: Iterable[int],
        overlap_count: int | str | None,
    ) -> AssignOutcome:
        batch = self.get_batch(batch_id)
        if not batch:
            raise StoreError("batch not found")
        self._refuse_archived_batch(batch_id)
        if self._has_deliveries(batch_id):
            raise StoreError(
                "this batch has been delivered, so no new assignments "
                "are created quietly here; use Correct delivered "
                "final on the task page for a wrong final, with a "
                "new fact and a written reason, beside the frozen "
                "old delivery; nothing was assigned"
            )
        try:
            chosen_labeler_ids = list(dict.fromkeys(int(i) for i in labeler_ids))
        except (TypeError, ValueError):
            raise StoreError(
                "labeler choice is not a labeler; choose labelers "
                "from the list; nothing was assigned"
            ) from None
        if not chosen_labeler_ids:
            raise StoreError("choose at least one labeler")
        for labeler_id in chosen_labeler_ids:
            labeler = self.get_labeler(labeler_id)
            if not labeler:
                raise StoreError(f"labeler {labeler_id} not found")
            if labeler.get("status") == "left":
                raise StoreError(
                    f"{labeler['name']} left the team "
                    f"({labeler.get('left_date') or labeler['left_at']}: "
                    f"{labeler['left_reason']}) "
                    "and gets no new assignments; nothing was assigned. "
                    "Reactivate them on the Labelers screen if that "
                    "record is wrong"
                )
        all_items = self.list_items(batch_id)
        excluded_ids: set[int] = {
            int(r["item_id"])
            for r in self.db.execute(
                "SELECT item_id FROM exclusions WHERE item_id IN "
                "(SELECT id FROM items WHERE batch_id = ?)",
                (batch_id,),
            )
        }
        # Excluded tasks get no assignments; they are named in the
        # outcome instead of silently receiving work.
        items = [i for i in all_items if i["id"] not in excluded_ids]
        excluded_items = [
            i["external_id"] for i in all_items if i["id"] in excluded_ids
        ]
        if overlap_count is None or str(overlap_count).strip(" \t") == "":
            raise StoreError(
                "choose how many tasks are double-labeled (overlap); "
                "0 is a choice, but it must be made"
            )
        # Read the count as typed: raw int() would silently accept
        # spellings like "+1" or "1_0" (ten) and strip whitespace
        # control characters, assigning an overlap the lead did not
        # type as a plain whole number. Arabic-Indic digits are the
        # same number typed plainly and pass.
        typed_overlap = str(overlap_count)
        check_no_control_chars(typed_overlap, "overlap count")
        digits = typed_overlap.strip(" \t")
        if digits.startswith("-"):
            digits = digits[1:]
        if not digits or not digits.isdecimal():
            raise StoreError(
                f"overlap count {typed_overlap!r} is not a whole "
                f"number of tasks; overlap must be between 0 and "
                f"{len(items)} tasks; nothing was assigned"
            )
        # Leading zeros in any decimal script are padding, not
        # size: 5000 zeros then 1 is overlap 1. More than 18
        # significant digits is above any task count and is
        # refused by name instead of crashing int() conversion.
        significant = digits
        while significant and unicodedata.decimal(significant[0]) == 0:
            significant = significant[1:]
        if len(significant) > 18:
            raise StoreError(
                f"overlap count has {len(significant)} digits; "
                f"overlap must be between 0 and {len(items)} tasks; "
                "nothing was assigned"
            )
        overlap_count = int(significant or "0")
        if typed_overlap.strip(" \t").startswith("-"):
            overlap_count = -overlap_count
        if overlap_count < 0 or overlap_count > len(items):
            raise StoreError(
                f"overlap must be between 0 and {len(items)} tasks"
                + (
                    f" ({len(excluded_items)} excluded task(s) get no assignments)"
                    if excluded_items
                    else ""
                )
            )
        if overlap_count > 0 and len(chosen_labeler_ids) < 2:
            raise StoreError("double-labeling needs at least two labelers chosen")
        existing: defaultdict[int, list[_ExistingAssignment]] = defaultdict(list)
        for row in self.db.execute(
            "SELECT * FROM assignments WHERE batch_id = ?", (batch_id,)
        ):
            existing[int(row["item_id"])].append(
                {
                    "item_id": int(row["item_id"]),
                    "labeler_id": int(row["labeler_id"]),
                    "status": str(row["status"]),
                }
            )
        # The chosen overlap is a statement about the batch, so it
        # cannot be rewritten below the double-labeled work that
        # already exists; shrinking it would misstate the batch page
        # while the double labels stay. Refuse by name instead.
        double_items = [
            item["external_id"]
            for item in all_items
            if len(
                {
                    row["labeler_id"]
                    for row in existing[item["id"]]
                    if row["status"] != "cancelled"
                }
            )
            >= 2
        ]
        if overlap_count < len(double_items):
            named = ", ".join(double_items[:10])
            if len(double_items) > 10:
                named += f", and {len(double_items) - 10} more"
            raise StoreError(
                f"overlap {overlap_count} is below the "
                f"{len(double_items)} task(s) already double-labeled "
                f"({named}); choose at least {len(double_items)}; "
                "nothing was assigned and the chosen overlap was "
                "not changed"
            )
        # The overlap subset prefers tasks already double-labeled by the
        # import (confirming the overlap never duplicates finished work),
        # then tasks with one label, then unlabeled tasks; within each
        # group it spreads evenly through the batch in import order,
        # deterministically, so re-running assignment is stable.
        overlap_positions: set[int] = set()
        if overlap_count:

            def existing_count(position: int) -> int:
                return len(
                    [
                        r
                        for r in existing[items[position]["id"]]
                        if r["status"] != "cancelled"
                    ]
                )

            tiers = [
                [p for p in range(len(items)) if existing_count(p) >= 2],
                [p for p in range(len(items)) if existing_count(p) == 1],
                [p for p in range(len(items)) if existing_count(p) == 0],
            ]
            for tier in tiers:
                needed = overlap_count - len(overlap_positions)
                if needed <= 0:
                    break
                if len(tier) <= needed:
                    overlap_positions.update(tier)
                else:
                    overlap_positions.update(
                        tier[(i * len(tier)) // needed] for i in range(needed)
                    )
        load: Counter[int] = Counter()
        for rows in existing.values():
            for row in rows:
                if row["status"] in ("pending", "rework"):
                    load[row["labeler_id"]] += 1
        created = 0
        unfilled: list[str] = []
        with self.db:
            self.db.execute(
                "UPDATE batches SET overlap_count = ? WHERE id = ?",
                (overlap_count, batch_id),
            )
            for position, item in enumerate(items):
                rows = existing[item["id"]]
                on_item = {r["labeler_id"] for r in rows if r["status"] != "cancelled"}
                cancelled_by = {
                    r["labeler_id"] for r in rows if r["status"] == "cancelled"
                }
                desired = 2 if position in overlap_positions else 1
                while len(on_item) < desired:
                    candidates = [
                        lid
                        for lid in chosen_labeler_ids
                        if lid not in on_item and lid not in cancelled_by
                    ]
                    if not candidates:
                        unfilled.append(item["external_id"])
                        break
                    chosen = min(
                        candidates,
                        key=lambda lid: (load[lid], chosen_labeler_ids.index(lid)),
                    )
                    kind = "primary" if not on_item else "overlap"
                    self._insert_assignment(
                        batch_id,
                        item["id"],
                        chosen,
                        kind,
                        "pending",
                        batch.get("instruction_version_id"),
                    )
                    on_item.add(chosen)
                    load[chosen] += 1
                    created += 1
        return {
            "created": created,
            "overlap_count": overlap_count,
            "overlap_items": [
                items[p]["external_id"] for p in sorted(overlap_positions)
            ],
            "unfilled": unfilled,
            "excluded_items": excluded_items,
        }

    def assignments_for_labeler(self, labeler_id: int) -> list[LabelerQueueRow]:
        rows = self.db.execute(
            "SELECT a.*, i.external_id, i.text, i.image, b.name AS batch_name, "
            "b.task_type FROM assignments a JOIN items i ON i.id = a.item_id "
            "JOIN batches b ON b.id = a.batch_id WHERE a.labeler_id = ? "
            "ORDER BY CASE a.status WHEN 'rework' THEN 0 WHEN 'pending' THEN 1 "
            "ELSE 2 END, a.batch_id, i.position",
            (labeler_id,),
        ).fetchall()
        return [
            {
                "id": int(r["id"]),
                "batch_id": int(r["batch_id"]),
                "item_id": int(r["item_id"]),
                "labeler_id": int(r["labeler_id"]),
                "kind": str(r["kind"]),
                "status": str(r["status"]),
                "instruction_version_id": (
                    int(r["instruction_version_id"])
                    if r["instruction_version_id"] is not None
                    else None
                ),
                "created_at": str(r["created_at"]),
                "external_id": str(r["external_id"]),
                "text": str(r["text"]) if r["text"] is not None else None,
                "image": str(r["image"]) if r["image"] is not None else None,
                "batch_name": str(r["batch_name"]),
                "task_type": str(r["task_type"]),
            }
            for r in rows
        ]

    def assignments_for_batch(self, batch_id: int) -> list[BatchAssignmentRow]:
        """Every assignment of one batch in task order (primary
        before overlap on the same task), with task and labeler
        names; no answer or final is read."""
        rows = self.db.execute(
            "SELECT a.*, i.external_id, l.name AS labeler_name "
            "FROM assignments a JOIN items i ON i.id = a.item_id "
            "JOIN labelers l ON l.id = a.labeler_id "
            "WHERE a.batch_id = ? "
            "ORDER BY i.position, CASE a.kind WHEN 'primary' THEN 0 "
            "ELSE 1 END, a.id",
            (batch_id,),
        ).fetchall()
        return [
            {
                "id": int(r["id"]),
                "item_id": int(r["item_id"]),
                "labeler_id": int(r["labeler_id"]),
                "kind": str(r["kind"]),
                "status": str(r["status"]),
                "instruction_version_id": (
                    int(r["instruction_version_id"])
                    if r["instruction_version_id"] is not None
                    else None
                ),
                "created_at": str(r["created_at"]),
                "external_id": str(r["external_id"]),
                "labeler_name": str(r["labeler_name"]),
            }
            for r in rows
        ]

    def list_all_assignments4054(self) -> list[AllAssignmentRow4054]:
        """Every assignment across batches, batch by batch in task
        order (primary before overlap on the same task), with
        batch, task, and labeler names as recorded now; no answer
        or final is read."""
        rows = self.db.execute(
            "SELECT a.*, b.name AS batch_name, i.external_id, "
            "l.name AS labeler_name "
            "FROM assignments a JOIN batches b ON b.id = a.batch_id "
            "JOIN items i ON i.id = a.item_id "
            "JOIN labelers l ON l.id = a.labeler_id "
            "ORDER BY a.batch_id, i.position, "
            "CASE a.kind WHEN 'primary' THEN 0 ELSE 1 END, a.id"
        ).fetchall()
        return [
            {
                "id": int(r["id"]),
                "batch_id": int(r["batch_id"]),
                "batch_name": str(r["batch_name"]),
                "item_id": int(r["item_id"]),
                "labeler_id": int(r["labeler_id"]),
                "kind": str(r["kind"]),
                "status": str(r["status"]),
                "instruction_version_id": (
                    int(r["instruction_version_id"])
                    if r["instruction_version_id"] is not None
                    else None
                ),
                "created_at": str(r["created_at"]),
                "external_id": str(r["external_id"]),
                "labeler_name": str(r["labeler_name"]),
            }
            for r in rows
        ]
