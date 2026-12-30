"""Batch record register GET routes; behavior unchanged."""

import re

from .store_common import StoreError
from .web_get_routes_base import _WebGetRouteMixin


class _WebGetRoutesBatchRecordsMixin(_WebGetRouteMixin):
    def _web_get_routes_batch_records(
        self,
        path: str,
        query: dict[str, list[str]],
        message: str | None,
        error: str | None,
    ) -> bool:
        match = re.fullmatch(r"/batch/(\d+)/disagreements/print", path)
        if match:
            printed = self.app.disagreements_print_page(int(match.group(1)))
            return self._web_get_send_or_not_found(printed)
        match = re.fullmatch(r"/batch/(\d+)/disagreements\.csv", path)
        if match:
            batch_id = int(match.group(1))
            try:
                csv_content = self.app.store.agreement_csv(batch_id)
            except StoreError:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                csv_content, f'attachment; filename="batch-{batch_id}-agreement.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/quality(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.quality_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    csv_content = self.app.store.quality_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send(
                        404, f"Refused: {exc}", "text/plain; charset=utf-8"
                    )
                return self._web_get_send_csv(
                    csv_content, f'attachment; filename="batch-{batch_id}-quality.csv"'
                )
            page = self.app.quality_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/items(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                print_page = self.app.items_print_page(batch_id)
                return self._web_get_send_or_not_found(print_page)
            items_csv_content = self.app.items_csv(batch_id)
            if items_csv_content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                items_csv_content, f'attachment; filename="batch-{batch_id}-tasks.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/instructions(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.batch_instructions_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.batch_instructions_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-instructions.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/events(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.events_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.events_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-events.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/final-corrections(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.final_corrections_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.final_corrections_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content,
                f'attachment; filename="batch-{batch_id}-final-corrections.csv"',
            )
        match = re.fullmatch(r"/batch/(\d+)/label-set(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.label_set_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.label_set_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-label-set.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/quality-bar(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.quality_bar_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.quality_bar_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-quality-bar.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/accepted-singles(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.accepted_singles_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.accepted_singles_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-accepted-singles.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/project(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.batch_project_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.batch_project_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-project.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/name-history(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.batch_name_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.batch_name_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-name-history.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/adjudications(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.adjudications_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.adjudications_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-adjudications.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/undone-adjudications(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.undone_adjudications_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.undone_adjudications_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content,
                f'attachment; filename="batch-{batch_id}-undone-adjudications.csv"',
            )
        match = re.fullmatch(r"/batch/(\d+)/recalled-send-backs(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.recalled_send_backs_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.recalled_send_backs_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content,
                f'attachment; filename="batch-{batch_id}-recalled-send-backs.csv"',
            )
        match = re.fullmatch(r"/batch/(\d+)/send-backs(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.send_backs_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.send_backs_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-send-backs.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/acceptance-decisions(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.acceptance_decisions_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.acceptance_decisions_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content,
                f'attachment; filename="batch-{batch_id}-acceptance-decisions.csv"',
            )
        match = re.fullmatch(r"/batch/(\d+)/undone-acceptances(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.undone_acceptances_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.undone_acceptances_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content,
                f'attachment; filename="batch-{batch_id}-undone-acceptances.csv"',
            )
        match = re.fullmatch(r"/batch/(\d+)/cleared-verdicts(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.cleared_verdicts_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.cleared_verdicts_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-cleared-verdicts.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/review-verdicts(\.csv|/print)", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.review_verdicts_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            content = self.app.review_verdicts_csv(batch_id)
            if content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, f'attachment; filename="batch-{batch_id}-review-verdicts.csv"'
            )
        return False
