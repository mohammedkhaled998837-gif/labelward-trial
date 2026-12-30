"""Cross-batch decision register GET routes; behavior unchanged."""

from .store_common import StoreError
from .web_get_routes_base import _WebGetRouteMixin


class _WebGetRoutesDecisionsMixin(_WebGetRouteMixin):
    def _web_get_routes_decisions(
        self,
        path: str,
        query: dict[str, list[str]],
        message: str | None,
        error: str | None,
    ) -> bool:
        if path == "/acceptance-decisions/print":
            return self._web_get_send(
                200, self.app.all_acceptance_decisions_print_page()
            )
        if path == "/acceptance-decisions.csv":
            return self._web_get_send_csv(
                self.app.all_acceptance_decisions_csv(),
                'attachment; filename="acceptance-decisions.csv"',
            )
        if path == "/exclusion-decisions/print":
            return self._web_get_send(
                200, self.app.all_exclusion_decisions_print_page4008()
            )
        if path == "/exclusion-decisions.csv":
            return self._web_get_send_csv(
                self.app.all_exclusion_decisions_csv4008(),
                'attachment; filename="exclusion-decisions.csv"',
            )
        if path == "/final-corrections/print":
            return self._web_get_send(200, self.app.all_final_corrections_print_page())
        if path == "/final-corrections.csv":
            return self._web_get_send_csv(
                self.app.all_final_corrections_csv(),
                'attachment; filename="final-corrections.csv"',
            )
        if path == "/adjudication-decisions/print":
            return self._web_get_send(
                200, self.app.all_adjudication_decisions_print_page()
            )
        if path == "/adjudication-decisions.csv":
            return self._web_get_send_csv(
                self.app.all_adjudication_decisions_csv(),
                'attachment; filename="adjudication-decisions.csv"',
            )
        if path == "/send-back-decisions/print":
            return self._web_get_send(
                200, self.app.all_send_back_decisions_print_page4000()
            )
        if path == "/send-back-decisions.csv":
            return self._web_get_send_csv(
                self.app.all_send_back_decisions_csv4000(),
                'attachment; filename="send-back-decisions.csv"',
            )
        if path == "/withdrawn-label-decisions/print":
            return self._web_get_send(
                200, self.app.all_withdrawn_label_decisions_print_page4014()
            )
        if path == "/withdrawn-label-decisions.csv":
            return self._web_get_send_csv(
                self.app.all_withdrawn_label_decisions_csv4014(),
                'attachment; filename="withdrawn-label-decisions.csv"',
            )
        if path == "/review-verdict-decisions/print":
            return self._web_get_send(
                200, self.app.all_review_verdict_decisions_print_page4013()
            )
        if path == "/review-verdict-decisions.csv":
            return self._web_get_send_csv(
                self.app.all_review_verdict_decisions_csv4013(),
                'attachment; filename="review-verdict-decisions.csv"',
            )
        if path == "/reassignment-decisions/print":
            return self._web_get_send(
                200, self.app.all_reassignment_decisions_print_page4020()
            )
        if path == "/reassignment-decisions.csv":
            return self._web_get_send_csv(
                self.app.all_reassignment_decisions_csv4020(),
                'attachment; filename="reassignment-decisions.csv"',
            )
        if path == "/gold-decisions/print":
            return self._web_get_send(200, self.app.all_gold_decisions_print_page4025())
        if path == "/gold-decisions.csv":
            return self._web_get_send_csv(
                self.app.all_gold_decisions_csv4025(),
                'attachment; filename="gold-decisions.csv"',
            )
        if path == "/all-gold-tasks/print":
            return self._web_get_send(200, self.app.all_gold_tasks_print_page4068())
        if path == "/all-gold-tasks.csv":
            return self._web_get_send_csv(
                self.app.all_gold_tasks_csv4068(),
                'attachment; filename="all-gold-tasks.csv"',
            )
        if path == "/quality-bar-decisions/print":
            return self._web_get_send(
                200, self.app.all_quality_bar_decisions_print_page4035()
            )
        if path == "/quality-bar-decisions.csv":
            return self._web_get_send_csv(
                self.app.all_quality_bar_decisions_csv4035(),
                'attachment; filename="quality-bar-decisions.csv"',
            )
        if path == "/instruction-attachment-decisions/print":
            return self._web_get_send(
                200, self.app.all_instruction_attachment_decisions_print_page4055()
            )
        if path == "/instruction-attachment-decisions.csv":
            return self._web_get_send_csv(
                self.app.all_instruction_attachment_decisions_csv4055(),
                'attachment; filename="instruction-attachment-decisions.csv"',
            )
        if path == "/all-accepted-singles/print":
            return self._web_get_send(
                200, self.app.all_accepted_singles_print_page4063()
            )
        if path == "/all-accepted-singles.csv":
            return self._web_get_send_csv(
                self.app.all_accepted_singles_csv4063(),
                'attachment; filename="all-accepted-singles.csv"',
            )
        if path == "/all-events/print":
            return self._web_get_send(200, self.app.all_events_print_page4064())
        if path == "/all-events.csv":
            return self._web_get_send_csv(
                self.app.all_events_csv4064(), 'attachment; filename="all-events.csv"'
            )
        if path == "/remaining-work/print":
            return self._web_get_send(200, self.app.all_remaining_work_print_page4061())
        if path == "/remaining-work.csv":
            return self._web_get_send_csv(
                self.app.all_remaining_work_csv4061(),
                'attachment; filename="remaining-work.csv"',
            )
        if path in ("/all-adjudication-aging/print", "/all-adjudication-aging.csv"):
            as_of_text = next(iter(query.get("as_of") or []), None)
            max_wait_text = next(iter(query.get("max_wait_days") or []), None)
            try:
                if path.endswith("/print"):
                    return self._web_get_send(
                        200,
                        self.app.all_adjudication_aging_print_page4075(
                            as_of_text, max_wait_text
                        ),
                    )
                content = self.app.all_adjudication_aging_csv4075(
                    as_of_text, max_wait_text
                )
            except StoreError as exc:
                return self._web_get_send_refused(f"Refused: {exc}")
            return self._web_get_send_csv(
                content, 'attachment; filename="all-adjudication-aging.csv"'
            )
        if path == "/sample-decisions/print":
            return self._web_get_send(
                200, self.app.all_sample_decisions_print_page4024()
            )
        if path == "/sample-decisions.csv":
            return self._web_get_send_csv(
                self.app.all_sample_decisions_csv4024(),
                'attachment; filename="sample-decisions.csv"',
            )
        if path == "/label-change-decisions/print":
            return self._web_get_send(
                200, self.app.all_label_change_decisions_print_page4030()
            )
        if path == "/label-change-decisions.csv":
            return self._web_get_send_csv(
                self.app.all_label_change_decisions_csv4030(),
                'attachment; filename="label-change-decisions.csv"',
            )
        if path == "/rework-note-decisions/print":
            return self._web_get_send(
                200, self.app.all_rework_note_decisions_print_page4038()
            )
        if path == "/rework-note-decisions.csv":
            return self._web_get_send_csv(
                self.app.all_rework_note_decisions_csv4038(),
                'attachment; filename="rework-note-decisions.csv"',
            )
        if path == "/all-assignments/print":
            return self._web_get_send(200, self.app.all_assignments_print_page4054())
        if path == "/all-assignments.csv":
            return self._web_get_send_csv(
                self.app.all_assignments_csv4054(),
                'attachment; filename="all-assignments.csv"',
            )
        if path == "/all-deliveries/print":
            return self._web_get_send(200, self.app.all_deliveries_print_page4046())
        if path == "/all-deliveries.csv":
            return self._web_get_send_csv(
                self.app.all_deliveries_csv4046(),
                'attachment; filename="all-deliveries.csv"',
            )
        if path == "/batch-identity-decisions/print":
            return self._web_get_send(
                200, self.app.all_batch_identity_decisions_print_page4040()
            )
        if path == "/batch-identity-decisions.csv":
            return self._web_get_send_csv(
                self.app.all_batch_identity_decisions_csv4040(),
                'attachment; filename="batch-identity-decisions.csv"',
            )
        if path == "/batch-archive-decisions/print":
            return self._web_get_send(
                200, self.app.all_batch_archive_decisions_print_page4044()
            )
        if path == "/batch-archive-decisions.csv":
            return self._web_get_send_csv(
                self.app.all_batch_archive_decisions_csv4044(),
                'attachment; filename="batch-archive-decisions.csv"',
            )
        return False
