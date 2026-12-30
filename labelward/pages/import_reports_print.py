"""Printable import-reports register and CSV.

Both read every recorded import report, not only the latest the
home screen shows, so the paper register cannot disagree with the
screen. A reversed import is named with when it was reversed,
outside the standing sums; an import that brought in nothing says
so and never reads as success.
"""

from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_batches_types import ImportReportRow
from ..store_common import (
    IMPORT_REPORT_CSV_HEADER,
    _csv_cell,
    csv_text,
    import_report_csv_cells,
)
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


def median_imported_per_standing_report(
    reports: Sequence[ImportReportRow],
) -> Fraction | None:
    """Median imported records per standing import report: each
    standing report weighted equally; the middle imported count,
    or the mean of the two middle counts for an even report count
    (NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
    Measures of Location). A reversed report stays outside the
    standing sums and outside this median; a standing report that
    imported nothing counts its recorded zero. With no standing
    report the median is undefined, never 0. No typical import
    size is imposed."""
    counts = sorted(
        report["records_imported"] for report in reports if not report["reversed_at"]
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_imported_per_standing_report_text(
    reports: Sequence[ImportReportRow],
) -> str:
    median = median_imported_per_standing_report(reports)
    return "undefined" if median is None else f"{float(median):.2f}"


class ImportReportsPrintStore(Protocol):
    def list_import_reports(self, limit: int) -> list[ImportReportRow]: ...

    def count_import_reports(self) -> int: ...


class ImportReportsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> ImportReportsPrintStore: ...

    @staticmethod
    def _import_report_state(report: ImportReportRow) -> tuple[str, str]:
        if report["reversed_at"]:
            return "reversed", f"reversed at {report['reversed_at']}"
        if report["records_imported"] == 0:
            return "nothing imported", "0 imported — nothing was imported"
        return "standing", ""

    def _all_import_reports(self) -> list[ImportReportRow]:
        return self.store.list_import_reports(self.store.count_import_reports())

    def import_reports_csv(self) -> bytes:
        """Every import report as CSV: the same reports the home
        screen lists (all of them, not only the latest 10), one row
        per report, reversed and nothing-imported named."""
        reports = self._all_import_reports()
        median_text = median_imported_per_standing_report_text(reports)
        rows = []
        for report in reports:
            state, detail = self._import_report_state(report)
            rows.append(
                [
                    *import_report_csv_cells(report),
                    report["annotations_imported"],
                    report["annotations_cancelled"],
                    state,
                    _csv_cell(detail),
                    _csv_cell(report["created_at"]),
                    median_text,
                ]
            )
        return csv_text(
            [
                *IMPORT_REPORT_CSV_HEADER,
                "annotations_imported",
                "annotations_cancelled",
                "state",
                "detail",
                "created_at",
                "median_imported_per_standing_report",
            ],
            rows,
        ).encode()

    def import_reports_print_page(self) -> bytes:
        """Every import report as a clean printed sheet: the same
        reports the home screen lists, all of them rather than only
        the latest 10, no form or navigation. A reversed import and
        an import that brought in nothing are named as such, and the
        record sums cover the standing reports only."""
        reports = self._all_import_reports()
        reversed_reports = [r for r in reports if r["reversed_at"]]
        standing = [r for r in reports if not r["reversed_at"]]
        nothing = [r for r in standing if r["records_imported"] == 0]
        median_text = median_imported_per_standing_report_text(reports)
        rows = (
            "".join(
                f"<tr><td>#{r['id']}</td><td>{esc(r['batch_name'])}</td>"
                f"<td>{esc(r['source_format'])}</td>"
                f"<td>{r['records_read']}</td>"
                f"<td>{r['records_imported']}</td>"
                f"<td>{r['records_rejected']}</td>"
                f"<td>{esc(self._import_report_state(r)[0])}"
                + (
                    f"<br>{esc(self._import_report_state(r)[1])}"
                    if self._import_report_state(r)[1]
                    else ""
                )
                + f"</td><td>{esc(r['created_at'])}</td></tr>"
                for r in reports
            )
            or '<tr><td colspan="8">No imports yet.</td></tr>'
        )
        body = (
            print_head("Printable import reports", "56rem")
            + f"""<p class="no-print"><a href="/">Back to home</a>
<a href="/import-reports.csv">Import reports CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable import reports</h1>
<p>Every import report as recorded, not only the latest the home
screen shows. A reversed import is named with when it was reversed,
outside the standing sums; an import that brought in nothing says
so and never reads as success. The median imported per standing
report weights each standing report equally, counts a standing
report that imported nothing as its recorded zero, and is
undefined, never 0, with no standing report; median definition:
NIST/SEMATECH e-Handbook 1.3.5.1. No typical import size is set.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Reports {len(reports)}</td>
<td>Standing {len(standing)}</td></tr>
<tr><td>Reversed {len(reversed_reports)}</td>
<td>Nothing imported {len(nothing)}</td></tr>
<tr><td>Read {sum(r["records_read"] for r in standing)}</td>
<td>Imported {sum(r["records_imported"] for r in standing)}</td></tr>
<tr><td>Rejected {sum(r["records_rejected"] for r in standing)}</td>
<td>Median imported per standing report: {median_text}</td></tr>
</table>
<table><tr><th>Report</th><th>Batch name</th><th>Format</th>
<th>Read</th><th>Imported</th><th>Rejected</th><th>State</th>
<th>When</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
