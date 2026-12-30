"""Overview, labeler, month, and period GET routes; behavior unchanged."""

import re

from . import exporters
from .store_common import StoreError
from .web_get_routes_base import _WebGetRouteMixin


class _WebGetRoutesOverviewMixin(_WebGetRouteMixin):
    def _web_get_routes_overview(
        self,
        path: str,
        query: dict[str, list[str]],
        message: str | None,
        error: str | None,
    ) -> bool:
        if path == "/health":
            return self._web_get_send(200, "ok\n", "text/plain")
        if path == "/metrics":
            return self._web_get_send(
                200, self.app.metrics.render(), self.app.metrics.content_type
            )
        if path == "/":
            return self._web_get_send(200, self.app.dashboard(message, error))
        if path == "/batches/print":
            return self._web_get_send(200, self.app.batches_print_page())
        if path == "/batches.csv":
            return self._web_get_send_csv(
                self.app.batches_csv(), 'attachment; filename="batches.csv"'
            )
        if path == "/batches/deleted/print":
            return self._web_get_send(200, self.app.deleted_batches_print_page())
        if path == "/batches/deleted.csv":
            return self._web_get_send_csv(
                self.app.deleted_batches_csv(),
                'attachment; filename="deleted-batches.csv"',
            )
        if path == "/dashboard/print":
            return self._web_get_send(200, self.app.dashboard_print_page())
        if path == "/dashboard.csv":
            return self._web_get_send_csv(
                self.app.dashboard_csv(), 'attachment; filename="dashboard.csv"'
            )
        if path == "/import-reports/print":
            return self._web_get_send(200, self.app.import_reports_print_page())
        if path == "/import-reports.csv":
            return self._web_get_send_csv(
                self.app.import_reports_csv(),
                'attachment; filename="import-reports.csv"',
            )
        if path == "/labelers":
            return self._web_get_send(200, self.app.labelers_page(message, error))
        if path == "/labelers/print":
            return self._web_get_send(200, self.app.labelers_print_page())
        if path == "/labelers/merges/print":
            return self._web_get_send(200, self.app.labeler_merges_print_page())
        if path == "/labelers/merges.csv":
            return self._web_get_send_csv(
                self.app.labeler_merges_csv(),
                'attachment; filename="labeler-merges.csv"',
            )
        if path == "/labelers/merge-decisions/print":
            return self._web_get_send(
                200, self.app.labeler_merge_decisions_print_page()
            )
        if path == "/labelers/merge-decisions.csv":
            return self._web_get_send_csv(
                self.app.labeler_merge_decisions_csv(),
                'attachment; filename="labeler-merge-decisions.csv"',
            )
        if path == "/labelers/name-swaps/print":
            return self._web_get_send(200, self.app.labeler_name_swaps_print_page())
        if path == "/labelers/name-swaps.csv":
            return self._web_get_send_csv(
                self.app.labeler_name_swaps_csv(),
                'attachment; filename="labeler-name-swaps.csv"',
            )
        if path == "/labelers/status-history/print":
            return self._web_get_send(200, self.app.labeler_status_history_print_page())
        if path == "/labelers/status-history.csv":
            return self._web_get_send_csv(
                self.app.labeler_status_history_csv(),
                'attachment; filename="labeler-status-history.csv"',
            )
        if path == "/labelers.csv":
            return self._web_get_send_csv(
                self.app.labelers_csv(), 'attachment; filename="labelers.csv"'
            )
        if path == "/month":
            return self._web_get_send(
                200,
                self.app.month_page(
                    (query.get("start") or [""])[0],
                    (query.get("end") or [""])[0],
                    message,
                    error,
                ),
            )
        if path == "/month/print":
            start = (query.get("start") or [""])[0]
            end = (query.get("end") or [""])[0]
            try:
                sheet = self.app.month_print_page(start, end)
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.month_page(start, end, error=str(exc))
                )
            return self._web_get_send(200, sheet)
        if path == "/month.csv":
            start = (query.get("start") or [""])[0]
            end = (query.get("end") or [""])[0]
            try:
                content: str | bytes = self.app.month_csv(start, end)
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.month_page(start, end, error=str(exc))
                )
            return self._web_get_send_csv(
                content, f'attachment; filename="month-{start}-to-{end}.csv"'
            )
        if path == "/month/corrections/print":
            start = (query.get("start") or [""])[0]
            end = (query.get("end") or [""])[0]
            try:
                sheet = self.app.month_corrections_print_page(start, end)
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.month_page(start, end, error=str(exc))
                )
            return self._web_get_send(200, sheet)
        if path == "/month/corrections.csv":
            start = (query.get("start") or [""])[0]
            end = (query.get("end") or [""])[0]
            try:
                content = self.app.month_corrections_csv(start, end)
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.month_page(start, end, error=str(exc))
                )
            return self._web_get_send_csv(
                content,
                f'attachment; filename="month-corrections-{start}-to-{end}.csv"',
            )
        if path == "/month/projects/print":
            start = (query.get("start") or [""])[0]
            end = (query.get("end") or [""])[0]
            try:
                sheet = self.app.month_projects_print_page(start, end)
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.month_page(start, end, error=str(exc))
                )
            return self._web_get_send(200, sheet)
        if path == "/month/projects.csv":
            start = (query.get("start") or [""])[0]
            end = (query.get("end") or [""])[0]
            try:
                content = self.app.month_projects_csv(start, end)
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.month_page(start, end, error=str(exc))
                )
            return self._web_get_send_csv(
                content, f'attachment; filename="month-projects-{start}-to-{end}.csv"'
            )
        if path == "/month/labelers/print":
            start = (query.get("start") or [""])[0]
            end = (query.get("end") or [""])[0]
            try:
                sheet = self.app.month_labelers_print_page(start, end)
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.month_page(start, end, error=str(exc))
                )
            return self._web_get_send(200, sheet)
        if path == "/month/labelers.csv":
            start = (query.get("start") or [""])[0]
            end = (query.get("end") or [""])[0]
            try:
                content = self.app.month_labelers_csv(start, end)
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.month_page(start, end, error=str(exc))
                )
            return self._web_get_send_csv(
                content, f'attachment; filename="month-labelers-{start}-to-{end}.csv"'
            )
        if path == "/month/batches/print":
            start = (query.get("start") or [""])[0]
            end = (query.get("end") or [""])[0]
            try:
                sheet = self.app.month_batches_print_page(start, end)
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.month_page(start, end, error=str(exc))
                )
            return self._web_get_send(200, sheet)
        if path == "/month/batches.csv":
            start = (query.get("start") or [""])[0]
            end = (query.get("end") or [""])[0]
            try:
                content = self.app.month_batches_csv(start, end)
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.month_page(start, end, error=str(exc))
                )
            return self._web_get_send_csv(
                content, f'attachment; filename="month-batches-{start}-to-{end}.csv"'
            )
        if path == "/month/pooled/print":
            start = (query.get("start") or [""])[0]
            end = (query.get("end") or [""])[0]
            try:
                sheet = self.app.month_pooled_print_page(start, end)
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.month_page(start, end, error=str(exc))
                )
            return self._web_get_send(200, sheet)
        if path == "/month/pooled.csv":
            start = (query.get("start") or [""])[0]
            end = (query.get("end") or [""])[0]
            try:
                content = self.app.month_pooled_csv(start, end)
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.month_page(start, end, error=str(exc))
                )
            return self._web_get_send_csv(
                content, f'attachment; filename="month-pooled-{start}-to-{end}.csv"'
            )
        if path in ("/month/report.md", "/month/report.json"):
            start = (query.get("start") or [""])[0]
            end = (query.get("end") or [""])[0]
            try:
                if path.endswith(".md"):
                    content = exporters.monthly_report(self.app.store, start, end)
                    content_type = "text/markdown; charset=utf-8"
                    filename = f"monthly-report-{start}-to-{end}.md"
                else:
                    content = exporters.monthly_report_json(self.app.store, start, end)
                    content_type = "application/json; charset=utf-8"
                    filename = f"monthly-report-{start}-to-{end}.json"
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.month_page(start, end, error=str(exc))
                )
            return self._web_get_send(
                200,
                content,
                content_type,
                {"Content-Disposition": f'attachment; filename="{filename}"'},
            )
        if path == "/periods":
            return self._web_get_send(
                200,
                self.app.periods_page(
                    (query.get("level") or ["month"])[0],
                    (query.get("period") or [""])[0],
                    message,
                    error,
                ),
            )
        if path in ("/periods/print", "/periods.csv"):
            level = (query.get("level") or [""])[0]
            period = (query.get("period") or [""])[0]
            try:
                if path == "/periods/print":
                    return self._web_get_send(
                        200, self.app.periods_print_page(level, period)
                    )
                return self._web_get_send_csv(
                    self.app.periods_csv(level, period),
                    f'attachment; filename="periods-{level}-{period}.csv"',
                )
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.periods_page(level or "month", period, error=str(exc))
                )
        if path == "/periods/fiscal/print":
            return self._web_get_send(200, self.app.fiscal_print_page())
        if path == "/periods/fiscal.csv":
            return self._web_get_send_csv(
                self.app.fiscal_csv(), 'attachment; filename="fiscal-setting.csv"'
            )
        if path == "/periods/issued/print":
            return self._web_get_send(200, self.app.issued_reports_print_page())
        if path == "/periods/issued.csv":
            return self._web_get_send_csv(
                self.app.issued_reports_csv(),
                'attachment; filename="issued-reports.csv"',
            )
        if path == "/periods/archives/print":
            return self._web_get_send(200, self.app.archives_print_page())
        if path == "/periods/archives.csv":
            return self._web_get_send_csv(
                self.app.archives_csv(), 'attachment; filename="archives-register.csv"'
            )
        if path == "/periods/archive-decisions/print":
            return self._web_get_send(200, self.app.year_archive_decisions_print_page())
        if path == "/periods/archive-decisions.csv":
            return self._web_get_send_csv(
                self.app.year_archive_decisions_csv(),
                'attachment; filename="year-archive-decisions.csv"',
            )
        if path == "/calibration/decisions/print":
            return self._web_get_send(200, self.app.calibration_decisions_print_page())
        if path == "/calibration/decisions.csv":
            return self._web_get_send_csv(
                self.app.calibration_decisions_csv(),
                'attachment; filename="calibration-decisions.csv"',
            )
        if path == "/review-sla/decisions/print":
            return self._web_get_send(200, self.app.review_sla_decisions_print_page())
        if path == "/review-sla/decisions.csv":
            return self._web_get_send_csv(
                self.app.review_sla_decisions_csv(),
                'attachment; filename="review-sla-decisions.csv"',
            )
        match = re.fullmatch(r"/period-report/(\d+)(/print|\.csv)", path)
        if match:
            report_id = int(match.group(1))
            try:
                if match.group(2) == "/print":
                    issued_sheet = self.app.issued_report_print_page(report_id)
                    if issued_sheet is None:
                        return self._web_get_send_not_found()
                    return self._web_get_send(200, issued_sheet)
                content_csv = self.app.issued_report_csv(report_id)
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.page("Periods", "", error=str(exc))
                )
            if content_csv is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content_csv, f'attachment; filename="period-report-{report_id}.csv"'
            )
        match = re.fullmatch(r"/period-report/(\d+)\.(md|json)", path)
        if match:
            try:
                report = self.app.store.get_issued_period(int(match.group(1)))
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.page("Periods", "", error=str(exc))
                )
            if not report:
                return self._web_get_send_not_found()
            fmt = match.group(2)
            content = report["report_md"] if fmt == "md" else report["report_json"]
            return self._web_get_send(
                200,
                content,
                "text/markdown; charset=utf-8"
                if fmt == "md"
                else "application/json; charset=utf-8",
                {
                    "Content-Disposition": "attachment; filename="
                    f"{report['level']}-{report['period_start'][:7]}"
                    f"-v{report['version_no']}.{fmt}"
                },
            )
        return False
