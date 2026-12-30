"""Batch history register GET routes; behavior unchanged."""

import re

from .web_get_routes_base import _WebGetRouteMixin


class _WebGetRoutesBatchHistoryMixin(_WebGetRouteMixin):
    def _web_get_routes_batch_history(
        self,
        path: str,
        query: dict[str, list[str]],
        message: str | None,
        error: str | None,
    ) -> bool:
        match = re.fullmatch(r"/batch/(\d+)/archive-history(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.archive_history_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.archive_history_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-archive-history.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/previous-answers(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.previous_answers_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.previous_answers_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-previous-answers.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/removed-assignments(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.removed_assignments_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.removed_assignments_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content,
                f'attachment; filename="batch-{batch_id}-removed-assignments.csv"',
            )
        match = re.fullmatch(r"/batch/(\d+)/withdrawn-labels(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.withdrawn_labels_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.withdrawn_labels_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-withdrawn-labels.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/restored-gold(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.restored_gold_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.restored_gold_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-restored-gold.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/reassigned-assignments(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.reassigned_assignments_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.reassigned_assignments_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content,
                f'attachment; filename="batch-{batch_id}-reassigned-assignments.csv"',
            )
        match = re.fullmatch(r"/batch/(\d+)/exclusions(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.exclusions_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.exclusions_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-exclusions.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/rework-note-edits(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.rework_note_edits_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.rework_note_edits_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content,
                f'attachment; filename="batch-{batch_id}-rework-note-edits.csv"',
            )
        match = re.fullmatch(r"/batch/(\d+)/sample-cancellations(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.sample_cancellations_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.sample_cancellations_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content,
                f'attachment; filename="batch-{batch_id}-sample-cancellations.csv"',
            )
        match = re.fullmatch(r"/batch/(\d+)/sample-draws(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.sample_draws_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.sample_draws_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-sample-draws.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/assignments(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.batch_assignments_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.batch_assignments_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-assignments.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/gold-tasks(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.gold_tasks_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.gold_tasks_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-gold-tasks.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/instructions-history(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.instructions_history_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.instructions_history_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content,
                f'attachment; filename="batch-{batch_id}-instructions-history.csv"',
            )
        match = re.fullmatch(r"/batch/(\d+)/gold-events(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.gold_events_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.gold_events_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-gold-events.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/deliveries(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.delivery_history_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.delivery_history_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-deliveries.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/deliver(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.delivery_plan_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.delivery_plan_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-delivery-plan.csv"'
            )
        return False
