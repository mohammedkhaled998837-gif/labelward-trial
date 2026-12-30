"""Training-session corrections feeding the monthly report."""

from collections.abc import Sequence
from typing import TYPE_CHECKING, Literal

from .store_common import (
    StoreError,
    check_no_control_chars,
    typed_percent,
)
from .store_contract import StoreContract
from .store_periods_split import PeriodTotalsRow, SplitBatchRow, SplitRow
from .store_quality_agreement import AgreementRow, ItemStateRow
from .store_training import ErrorPatterns
from .store_training_types import TrainingSessionRow


class StorePeriodsMonthTrainingMixin(StoreContract):
    if TYPE_CHECKING:
        # Provided by sibling store mixins in the Store MRO.
        def get_training_session(
            self, session_id: int
        ) -> TrainingSessionRow | None: ...

        def list_training_sessions(self) -> list[TrainingSessionRow]: ...

        def _training_session_open(self, session_id: int) -> TrainingSessionRow: ...

        def _refuse_left_training(self, labeler_id: int, action: str) -> None: ...

        def _agreement(
            self,
            states: Sequence[ItemStateRow],
            submissions_key: Literal["active_submissions", "all_submissions"],
            label_key: Literal["label", "original_label"],
            task_type: str,
            labelers: dict[int, str],
            categories: int = 0,
        ) -> AgreementRow: ...

        def error_patterns(
            self,
            batch_id: int | None = None,
            batch_ids: list[int] | None = None,
        ) -> ErrorPatterns: ...

        @classmethod
        def _project_split(cls, batches: Sequence[SplitBatchRow]) -> list[SplitRow]: ...

        @classmethod
        def _check_project_split(
            cls, split: Sequence[SplitRow], totals: PeriodTotalsRow
        ) -> None: ...

    def reopen_training_session(
        self, session_id: int, actor: str | None, reason: str | None = None
    ) -> TrainingSessionRow:
        check_no_control_chars(actor or "", "who reopens the training")
        check_no_control_chars(
            reason or "", "training reopening reason", allow_newlines=True
        )
        session = self.get_training_session(session_id)
        if not session:
            raise StoreError("training session not found")
        if session["status"] == "open":
            raise StoreError("session is already open")
        if not (reason or "").strip():
            raise StoreError(
                "write why this finished session is reopened; its "
                "completed measurement stays in history"
            )
        self._refuse_left_training(
            session["labeler_id"], "takes no reopened training session"
        )
        with self.db:
            self.db.execute(
                "UPDATE training_sessions SET status = 'open', "
                "completed_at = NULL, completed_by = NULL, "
                "cancelled_at = NULL, cancelled_by = NULL, "
                "cancel_reason = NULL WHERE id = ?",
                (session_id,),
            )
            self._event(
                None,
                None,
                "training-reopened",
                actor,
                f"{session['name']}: {(reason or '').strip()}",
            )
        reopened = self.get_training_session(session_id)
        if reopened is None:
            raise StoreError("training session not found")
        return reopened

    def correct_training_bar(
        self,
        session_id: int,
        bar_name: str | None,
        bar_percent: float | str | None,
        reason: str | None,
        actor: str | None,
    ) -> TrainingSessionRow:
        check_no_control_chars(bar_name or "", "training bar name")
        check_no_control_chars(
            reason or "", "bar correction reason", allow_newlines=True
        )
        check_no_control_chars(actor or "", "who corrects the bar")
        bar_label = (bar_name or "").strip()
        reason_text = (reason or "").strip()
        if not bar_label or bar_percent is None or str(bar_percent) == "":
            raise StoreError("name the bar and set its percent")
        if not reason_text:
            raise StoreError("write why the bar is being corrected")
        bar = typed_percent(bar_percent, "bar percent")
        if not 0 <= bar <= 100:
            raise StoreError("bar percent must be between 0 and 100")
        if bar == 0 and "confirm 0" not in reason_text.lower():
            raise StoreError(
                "a bar of 0% cannot be missed; include 'confirm 0' "
                "in the correction reason if that is intended"
            )
        session = self._training_session_open(session_id)
        with self.db:
            self.db.execute(
                "UPDATE training_sessions SET bar_name = ?, "
                "bar_percent = ? WHERE id = ?",
                (bar_label, bar, session_id),
            )
            self._event(
                None,
                None,
                "training-bar-corrected",
                actor,
                f"{session['bar_name']} "
                f"{session['bar_percent']:.2f}% -> {bar_label} "
                f"{bar:.2f}%: {reason_text}",
            )
        corrected = self.get_training_session(session_id)
        if corrected is None:
            raise StoreError("training session not found")
        return corrected
