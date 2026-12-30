"""Archive a finished batch read-only; restore it with a reason.

A batch may be archived only when every task is finished: final or
excluded, none unfinished. While archived its screens and exports
stay readable, but work on it (assign, submit, adjudicate, exclude,
rename, gold, review sample, rework queue, client feedback, item
notes, review turnaround, quality gate, delivery checklist) is
refused naming the archive, so a
closed batch cannot quietly change after delivery. Restoring needs
an actor and a reason, like archiving; both are recorded as events.
No retention period is invented: how long a batch stays archived is
the QA lead's decision, made by restoring it.
"""

import io
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING, TypedDict

from .csv_writer import csv_writer
from .store_common import (
    BatchKindDecisionRow,
    StoreError,
    _csv_cell,
    batch_kind_decision_events,
    now_iso,
)
from .store_contract import StoreContract
from .store_delivery_types import SignatureEntry


class BatchArchiveState(TypedDict):
    batch_id: int
    name: str
    tasks: int
    final: int
    excluded: int
    unfinished: int
    finished_percent: Decimal | None
    archived: bool
    archived_at: str | None
    archived_by: str | None
    archive_reason: str | None


BatchArchiveDecisionRow4044 = BatchKindDecisionRow


def finished_percent(finished: int, tasks: int) -> Decimal | None:
    """Finished (final or excluded) tasks as a percent of all
    tasks, two decimals half-up; undefined when the batch has
    no tasks, never 0. No finished-share target is invented:
    archiving still needs every task finished."""
    if tasks == 0:
        return None
    return (Decimal(finished) * 100 / Decimal(tasks)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


class StoreBatchArchiveMixin(StoreContract):
    if TYPE_CHECKING:

        def delivery_signature(self, batch_id: int) -> list[SignatureEntry]: ...

    def batch_archive_state(self, batch_id: int) -> BatchArchiveState:
        batch = self.get_batch(batch_id)
        if batch is None:
            raise StoreError(f"batch {batch_id} does not exist")
        final = excluded = unfinished = 0
        for entry in self.delivery_signature(batch_id):
            if entry["excluded"]:
                excluded += 1
            elif entry["final_label"] is not None or entry["final_annotations"]:
                final += 1
            else:
                unfinished += 1
        return {
            "batch_id": batch_id,
            "name": batch["name"],
            "tasks": final + excluded + unfinished,
            "final": final,
            "excluded": excluded,
            "unfinished": unfinished,
            "finished_percent": finished_percent(
                final + excluded, final + excluded + unfinished
            ),
            "archived": batch["archived_at"] is not None,
            "archived_at": batch["archived_at"],
            "archived_by": batch["archived_by"],
            "archive_reason": batch["archive_reason"],
        }

    def _refuse_archived_batch(self, batch_id: int) -> None:
        batch = self.get_batch(batch_id)
        if batch is not None and batch["archived_at"] is not None:
            raise StoreError(
                f"batch {batch['name']!r} is archived "
                f"(by {batch['archived_by']}: {batch['archive_reason']}); "
                "it is read-only and nothing was changed. Restore it "
                "from its archive page first if work must resume"
            )

    @staticmethod
    def _archive_actor_reason(actor: str, reason: str, verb: str) -> tuple[str, str]:
        actor = actor.strip()
        reason = reason.strip()
        if not actor:
            raise StoreError(f"name who {verb} the batch; nothing was changed")
        if not reason:
            raise StoreError(f"write why the batch is {verb}; nothing was changed")
        return actor, reason

    def archive_batch(
        self, batch_id: int, actor: str, reason: str
    ) -> BatchArchiveState:
        actor, reason = self._archive_actor_reason(actor, reason, "archives")
        state = self.batch_archive_state(batch_id)
        if state["archived"]:
            raise StoreError(
                f"batch {state['name']!r} is already archived; nothing was changed"
            )
        if state["tasks"] == 0:
            raise StoreError(
                "this batch has no tasks, so it is not a finished "
                "batch; nothing was archived"
            )
        if state["unfinished"]:
            raise StoreError(
                f"this batch still has {state['unfinished']} "
                "unfinished task(s) with no final and no exclusion; "
                "finish or exclude them first, nothing was archived"
            )
        with self.db:
            self.db.execute(
                "UPDATE batches SET archived_at = ?, archived_by = ?, "
                "archive_reason = ? WHERE id = ?",
                (now_iso(), actor, reason, batch_id),
            )
            self._event(
                batch_id,
                None,
                "batch-archived",
                actor,
                f"archived finished batch: {reason}",
            )
        return self.batch_archive_state(batch_id)

    def restore_batch(
        self, batch_id: int, actor: str, reason: str
    ) -> BatchArchiveState:
        actor, reason = self._archive_actor_reason(actor, reason, "restores")
        state = self.batch_archive_state(batch_id)
        if not state["archived"]:
            raise StoreError(
                f"batch {state['name']!r} is not archived; nothing was changed"
            )
        with self.db:
            self.db.execute(
                "UPDATE batches SET archived_at = NULL, "
                "archived_by = NULL, archive_reason = NULL WHERE id = ?",
                (batch_id,),
            )
            self._event(
                batch_id,
                None,
                "batch-restored",
                actor,
                f"restored archived batch: {reason}",
            )
        return self.batch_archive_state(batch_id)

    def list_batch_archive_decision_events4044(
        self,
    ) -> list[BatchArchiveDecisionRow4044]:
        """Every recorded batch archive/restore decision across
        batches, newest first."""
        return batch_kind_decision_events(self.db, ["batch-archived", "batch-restored"])

    def batch_archive_csv(self, batch_id: int) -> str:
        state = self.batch_archive_state(batch_id)
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "batch_id",
                "name",
                "tasks",
                "final",
                "excluded",
                "unfinished",
                "finished_percent",
                "archived",
                "archived_at",
                "archived_by",
                "archive_reason",
            ]
        )
        writer.writerow(
            [
                state["batch_id"],
                _csv_cell(state["name"]),
                state["tasks"],
                state["final"],
                state["excluded"],
                state["unfinished"],
                ""
                if state["finished_percent"] is None
                else f"{state['finished_percent']:.2f}",
                "yes" if state["archived"] else "no",
                _csv_cell(state["archived_at"] or ""),
                _csv_cell(state["archived_by"] or ""),
                _csv_cell(state["archive_reason"] or ""),
            ]
        )
        return out.getvalue()
