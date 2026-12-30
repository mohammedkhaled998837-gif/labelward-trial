"""Error, training, backup, labeler, and import-report GET routes."""

import re

from .store_common import StoreError
from .web_get_routes_base import _WebGetRouteMixin


class _WebGetRoutesErrorsTrainingMixin(_WebGetRouteMixin):
    def _web_get_routes_errors_training(
        self,
        path: str,
        query: dict[str, list[str]],
        message: str | None,
        error: str | None,
    ) -> bool:
        if path == "/errors":
            return self._web_get_send(200, self.app.errors_page(message, error))
        if path == "/errors/print":
            return self._web_get_send(200, self.app.errors_print_page())
        if path == "/errors.csv":
            return self._web_get_send_csv(
                self.app.errors_csv(), 'attachment; filename="errors.csv"'
            )
        if path == "/errors/categories/print":
            return self._web_get_send(200, self.app.cause_categories_print_page())
        if path == "/errors/categories.csv":
            return self._web_get_send_csv(
                self.app.cause_categories_csv(),
                'attachment; filename="cause-categories.csv"',
            )
        if path == "/errors/cause-decisions/print":
            return self._web_get_send(200, self.app.cause_decisions_print_page())
        if path == "/errors/cause-decisions.csv":
            return self._web_get_send_csv(
                self.app.cause_decisions_csv(),
                'attachment; filename="cause-decisions.csv"',
            )
        if path == "/errors/category-changes/print":
            return self._web_get_send(200, self.app.cause_category_changes_print_page())
        if path == "/errors/category-changes.csv":
            return self._web_get_send_csv(
                self.app.cause_category_changes_csv(),
                'attachment; filename="category-changes.csv"',
            )
        if path == "/training":
            return self._web_get_send(200, self.app.training_page(message, error))
        if path == "/training/print":
            return self._web_get_send(200, self.app.trainings_print_page())
        if path == "/training.csv":
            return self._web_get_send_csv(
                self.app.trainings_csv(), 'attachment; filename="training.csv"'
            )
        if path == "/training/decisions/print":
            return self._web_get_send(200, self.app.training_decisions_print_page())
        if path == "/training/decisions.csv":
            return self._web_get_send_csv(
                self.app.training_decisions_csv(),
                'attachment; filename="training-decisions.csv"',
            )
        if path == "/backup":
            return self._web_get_send(
                200,
                self.app.backup_page((query.get("folder") or [""])[0], message, error),
            )
        if path in ("/backup/print", "/backup.csv"):
            folder = (query.get("folder") or [""])[0]
            try:
                if path == "/backup/print":
                    return self._web_get_send(200, self.app.backups_print_page(folder))
                return self._web_get_send_csv(
                    self.app.backups_csv(folder), 'attachment; filename="backups.csv"'
                )
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.backup_page(folder, error=str(exc))
                )
        if path == "/backup/decisions/print":
            return self._web_get_send(200, self.app.backup_decisions_print_page())
        if path == "/backup/decisions.csv":
            return self._web_get_send_csv(
                self.app.backup_decisions_csv(),
                'attachment; filename="backup-decisions.csv"',
            )
        match = re.fullmatch(r"/training/(\d+)", path)
        if match:
            page = self.app.training_session_page(int(match.group(1)), message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/training/(\d+)/print(\.csv)?", path)
        if match:
            session_id = int(match.group(1))
            if match.group(2):
                csv_content = self.app.training_print_csv(session_id)
                if csv_content is None:
                    return self._web_get_send_not_found()
                return self._web_get_send_csv(
                    csv_content, f'attachment; filename="training-{session_id}.csv"'
                )
            printed = self.app.training_print_page(session_id)
            return self._web_get_send_or_not_found(printed)
        match = re.fullmatch(r"/labeler/(\d+)", path)
        if match:
            page = self.app.labeler_page(int(match.group(1)), message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/labeler/(\d+)/print(\.csv)?", path)
        if match:
            labeler_id = int(match.group(1))
            if match.group(2):
                content: str | bytes | None = self.app.labeler_print_csv(labeler_id)
                if content is None:
                    return self._web_get_send_not_found()
                return self._web_get_send_csv(
                    content, f'attachment; filename="labeler-{labeler_id}-print.csv"'
                )
            print_page = self.app.labeler_print_page(labeler_id)
            return self._web_get_send_or_not_found(print_page)
        match = re.fullmatch(r"/labeler/(\d+)/queue(/print|\.csv)", path)
        if match:
            labeler_id = int(match.group(1))
            if match.group(2) == ".csv":
                content = self.app.labeler_queue_csv(labeler_id)
                if content is None:
                    return self._web_get_send_not_found()
                return self._web_get_send_csv(
                    content, f'attachment; filename="labeler-{labeler_id}-queue.csv"'
                )
            print_page = self.app.labeler_queue_print_page(labeler_id)
            return self._web_get_send_or_not_found(print_page)
        match = re.fullmatch(r"/import-report/(\d+)(\.csv|/print)?", path)
        if match:
            report_id = int(match.group(1))
            if match.group(2) == "/print":
                sheet = self.app.import_report_print_page(report_id)
                return self._web_get_send_or_not_found(sheet)
            if match.group(2) == ".csv":
                content = self.app.store.import_report_csv(report_id)
                if content is None:
                    return self._web_get_send_not_found()
                return self._web_get_send_csv(
                    content, f'attachment; filename="import-report-{report_id}.csv"'
                )
            page = self.app.import_report_page(report_id, message, error)
            return self._web_get_send_or_not_found(page)
        return False
