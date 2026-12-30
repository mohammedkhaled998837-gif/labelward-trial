"""Quiz, item-note, handover, project, import, and instruction GET routes."""

import re

from .store_common import StoreError
from .web_get_routes_base import _WebGetRouteMixin


class _WebGetRoutesOperationsMixin(_WebGetRouteMixin):
    def _web_get_routes_operations(
        self,
        path: str,
        query: dict[str, list[str]],
        message: str | None,
        error: str | None,
    ) -> bool:
        if path == "/quiz":
            return self._web_get_send(200, self.app.quiz_page(message, error))
        if path == "/quiz/print":
            return self._web_get_send(200, self.app.quizzes_print_page())
        if path == "/quiz.csv":
            return self._web_get_send_csv(
                self.app.quizzes_csv(), 'attachment; filename="quizzes.csv"'
            )
        if path == "/quiz/decisions/print":
            return self._web_get_send(200, self.app.quiz_decisions_print_page())
        if path == "/quiz/decisions.csv":
            return self._web_get_send_csv(
                self.app.quiz_decisions_csv(),
                'attachment; filename="quiz-decisions.csv"',
            )
        match = re.fullmatch(r"/quiz/(\d+)(\.csv|/print)?", path)
        if match:
            quiz_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.quiz_print_page(quiz_id)
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    content = self.app.store.quiz_attempts_csv(quiz_id)
                except StoreError as exc:
                    return self._web_get_send(
                        400, self.app.page("Guideline quiz", "", error=str(exc))
                    )
                return self._web_get_send_csv(
                    content, f'attachment; filename="quiz-{quiz_id}-attempts.csv"'
                )
            page = self.app.quiz_detail_page(quiz_id, message, error)
            return self._web_get_send_or_not_found(page)
        if path == "/item-notes":
            return self._web_get_send(200, self.app.item_notes_page(message, error))
        if path == "/item-notes/print":
            return self._web_get_send(200, self.app.item_notes_print_page())
        if path == "/item-notes/decisions/print":
            return self._web_get_send(200, self.app.item_note_decisions_print_page())
        if path == "/item-notes/decisions.csv":
            return self._web_get_send_csv(
                self.app.item_note_decisions_csv(),
                'attachment; filename="item-note-decisions.csv"',
            )
        if path == "/guideline/decisions/print":
            return self._web_get_send(200, self.app.guideline_decisions_print_page())
        if path == "/guideline/decisions.csv":
            return self._web_get_send_csv(
                self.app.guideline_decisions_csv(),
                'attachment; filename="guideline-decisions.csv"',
            )
        if path == "/item-notes.csv":
            return self._web_get_send_csv(
                self.app.store.item_notes_csv(), 'attachment; filename="item-notes.csv"'
            )
        if path == "/handover":
            return self._web_get_send(200, self.app.handover_page(message, error))
        if path == "/handover/print":
            return self._web_get_send(200, self.app.handovers_print_page())
        if path == "/handover.csv":
            return self._web_get_send_csv(
                self.app.handovers_csv(), 'attachment; filename="handovers.csv"'
            )
        if path == "/handover/open-items/print":
            return self._web_get_send(200, self.app.handover_open_items_print_page())
        if path == "/handover/open-items.csv":
            return self._web_get_send_csv(
                self.app.handover_open_items_csv(),
                'attachment; filename="handover-open-items.csv"',
            )
        if path == "/handover/decisions/print":
            return self._web_get_send(200, self.app.handover_decisions_print_page())
        if path == "/handover/decisions.csv":
            return self._web_get_send_csv(
                self.app.handover_decisions_csv(),
                'attachment; filename="handover-decisions.csv"',
            )
        match = re.fullmatch(r"/handover/(\d+)(\.csv|/print)?", path)
        if match:
            handover_id = int(match.group(1))
            if match.group(2) == ".csv":
                try:
                    content = self.app.store.handover_csv(handover_id)
                except StoreError as exc:
                    return self._web_get_send(
                        400, self.app.page("Shift handover", "", error=str(exc))
                    )
                return self._web_get_send_csv(
                    content, f'attachment; filename="handover-{handover_id}.csv"'
                )
            if match.group(2) == "/print":
                printed = self.app.handover_print_page(handover_id)
                return self._web_get_send_or_not_found(printed)
            page = self.app.handover_detail_page(handover_id, message, error)
            return self._web_get_send_or_not_found(page)
        if path == "/projects":
            return self._web_get_send(200, self.app.projects_page(message, error))
        if path == "/projects/print":
            return self._web_get_send(200, self.app.projects_print_page())
        if path == "/projects.csv":
            return self._web_get_send_csv(
                self.app.projects_csv(), 'attachment; filename="projects.csv"'
            )
        if path == "/projects/history/print":
            return self._web_get_send(200, self.app.project_history_print_page())
        if path == "/projects/history.csv":
            return self._web_get_send_csv(
                self.app.project_history_csv(),
                'attachment; filename="project-history.csv"',
            )
        if path == "/import":
            return self._web_get_send(200, self.app.import_page(message, error))
        if path == "/import/print":
            return self._web_get_send(200, self.app.import_guide_print_page())
        if path == "/import.csv":
            return self._web_get_send_csv(
                self.app.import_guide_csv(), 'attachment; filename="import-guide.csv"'
            )
        if path == "/instructions":
            return self._web_get_send(200, self.app.instructions_page(message, error))
        if path == "/instructions/print":
            return self._web_get_send(200, self.app.instructions_print_page())
        if path == "/instructions.csv":
            return self._web_get_send_csv(
                self.app.instructions_csv(), 'attachment; filename="instructions.csv"'
            )
        if path == "/instructions/decisions/print":
            return self._web_get_send(200, self.app.instruction_decisions_print_page())
        if path == "/instructions/decisions.csv":
            return self._web_get_send_csv(
                self.app.instruction_decisions_csv(),
                'attachment; filename="instruction-decisions.csv"',
            )
        if path == "/client-feedback/decisions/print":
            return self._web_get_send(
                200, self.app.client_feedback_decisions_print_page()
            )
        if path == "/client-feedback/decisions.csv":
            return self._web_get_send_csv(
                self.app.client_feedback_decisions_csv(),
                'attachment; filename="client-feedback-decisions.csv"',
            )
        if path == "/quality-gate/decisions/print":
            return self._web_get_send(200, self.app.quality_gate_decisions_print_page())
        if path == "/quality-gate/decisions.csv":
            return self._web_get_send_csv(
                self.app.quality_gate_decisions_csv(),
                'attachment; filename="quality-gate-decisions.csv"',
            )
        if path == "/rework-queue/decisions/print":
            return self._web_get_send(200, self.app.rework_queue_decisions_print_page())
        if path == "/rework-queue/decisions.csv":
            return self._web_get_send_csv(
                self.app.rework_queue_decisions_csv(),
                'attachment; filename="rework-queue-decisions.csv"',
            )
        if path == "/delivery-checklist/decisions/print":
            return self._web_get_send(
                200, self.app.delivery_checklist_decisions_print_page()
            )
        if path == "/delivery-checklist/decisions.csv":
            return self._web_get_send_csv(
                self.app.delivery_checklist_decisions_csv(),
                'attachment; filename="delivery-checklist-decisions.csv"',
            )
        if path == "/span-review/decisions/print":
            return self._web_get_send(200, self.app.span_review_decisions_print_page())
        if path == "/span-review/decisions.csv":
            return self._web_get_send_csv(
                self.app.span_review_decisions_csv(),
                'attachment; filename="span-review-decisions.csv"',
            )
        return False
