"""Accepting single-labeled items as final."""

from typing import TYPE_CHECKING, TypedDict

from .store_common import (
    Annotation,
    StoreError,
    atomic_press,
    check_no_control_chars,
    now_iso,
)
from .store_contract import StoreContract

MAX_ADJUDICATION_REASON = 50000


class _ItemRef(TypedDict):
    """The task fields the finished-work guards read; both the
    full item row and narrower sibling shapes carry them."""

    id: int
    batch_id: int
    external_id: str
    width: float | None
    height: float | None


class _BatchRef(TypedDict):
    """The batch fields submission validation reads."""

    task_type: str
    label_set: list[str]
    box_coord: str | None


class StoreWorkAcceptMixin(StoreContract):
    if TYPE_CHECKING:
        # Provided by sibling store mixins in the Store MRO.

        def _validate_submission_annotations(
            self,
            batch: _BatchRef,
            item: _ItemRef,
            annotations: list[Annotation],
        ) -> list[Annotation]: ...

    if TYPE_CHECKING:

        def _refuse_quiet_final_change(self, item: _ItemRef) -> None: ...

    @atomic_press("accepting the single label")
    def accept_single(
        self, item_id: int, accepted_by: str | None, reason: str | None
    ) -> None:
        item = self.get_item(item_id)
        if not item:
            raise StoreError("task not found")
        self._refuse_archived_batch(item["batch_id"])
        self._refuse_gold_item(item_id, "accept as final")
        check_no_control_chars(accepted_by or "", "who accepts this single label")
        check_no_control_chars(reason or "", "acceptance reason", allow_newlines=True)
        accepted_by = (accepted_by or "").strip()
        reason = (reason or "").strip()
        batch = self.get_batch(item["batch_id"])
        if batch is None:
            raise StoreError("batch not found; nothing was saved")
        detection = batch["task_type"] == "detection"
        noun = "box set" if detection else "label"
        if not accepted_by:
            raise StoreError("name who accepts this single-labeled task")
        if not reason:
            raise StoreError(f"write why the single {noun} is accepted")
        if len(reason) > MAX_ADJUDICATION_REASON:
            raise StoreError(
                f"Not saved: the acceptance reason is {len(reason)} "
                f"characters; the limit is {MAX_ADJUDICATION_REASON}; "
                "shorten it and save again; nothing was saved."
            )
        self._refuse_quiet_final_change(item)
        state = self.item_state(item_id)
        exclusion = state.get("exclusion")
        if exclusion:
            raise StoreError(
                f"Not saved: task {item['external_id']} is excluded "
                f"from delivery ({exclusion['reason']} by "
                f"{exclusion['excluded_by']}), so its single {noun} "
                "cannot be accepted as final while excluded; nothing "
                "was saved. Undo the exclusion on the task page "
                "first, then accept in the open."
            )
        if state["final"] is not None:
            raise StoreError(f"this task already has a final {noun}")
        if len(state["active_submissions"]) != 1 or state["open_assignments"]:
            raise StoreError(
                f"only a task with exactly one finished {noun} and no "
                "open assignments can be accepted as single-labeled"
            )
        with self.atomic("accepting the single label"):
            self.db.execute(
                "INSERT OR REPLACE INTO accepted_singles (item_id, accepted_by, "
                "reason, created_at) VALUES (?, ?, ?, ?)",
                (item_id, accepted_by, reason, now_iso()),
            )
            self._event(
                item["batch_id"],
                item_id,
                "accepted_single",
                accepted_by,
                f"task {item['external_id']} — {reason}",
            )

    @atomic_press("accepting all single labels")
    def accept_all_singles(
        self, batch_id: int, accepted_by: str | None, reason: str | None
    ) -> list[str]:
        # Refuse a poisoned name/reason even when no single is
        # eligible, instead of answering with an empty list quietly.
        check_no_control_chars(accepted_by or "", "who accepts this single label")
        check_no_control_chars(reason or "", "acceptance reason", allow_newlines=True)
        self._refuse_archived_batch(batch_id)
        accepted: list[str] = []
        for item in self.list_items(batch_id):
            state = self.item_state(item["id"])
            if (
                state["final"] is None
                and not state.get("exclusion")
                and len(state["active_submissions"]) == 1
                and not state["open_assignments"]
            ):
                self.accept_single(item["id"], accepted_by, reason)
                accepted.append(item["external_id"])
        return accepted
