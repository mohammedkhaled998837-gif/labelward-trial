"""Error-pattern screens: page, printable sheet, and CSV."""

from __future__ import annotations

import csv
import io
from fractions import Fraction
from typing import TYPE_CHECKING

from ..store_common import _csv_cell
from .cause_categories_print import (
    median_category_errors_text,
    median_category_patterns_text,
)
from .common import esc
from .guide_types import GuidePageContract, PageMessage
from .print_style import PRINT_SIGN_FOOTER, print_head

if TYPE_CHECKING:
    from ..store_training import ErrorPattern


class GuideErrorsPagesMixin(GuidePageContract):
    @staticmethod
    def _median_pattern_errors(
        patterns: list[ErrorPattern],
    ) -> Fraction | None:
        """Middle pattern count, each pattern weighing equally.

        The median is the middle pattern count (the mean of the
        two middle counts for an even number of patterns), after
        the NIST/SEMATECH e-Handbook of Statistical Methods,
        1.3.5.1 Measures of Location. No pattern means undefined,
        never 0, and no typical pattern size is imposed.
        """
        counts = sorted(pattern["count"] for pattern in patterns)
        if not counts:
            return None
        middle = len(counts) // 2
        if len(counts) % 2:
            return Fraction(counts[middle])
        return Fraction(counts[middle - 1] + counts[middle], 2)

    @classmethod
    def _median_pattern_text(cls, patterns: list[ErrorPattern]) -> str:
        median = cls._median_pattern_errors(patterns)
        value = "undefined" if median is None else f"{float(median):.2f}"
        return (
            f"Median pattern size: {value} errors per pattern "
            "(the middle pattern count, the mean of the two middle "
            "counts for an even number of patterns, each pattern "
            "weighing equally; NIST/SEMATECH e-Handbook of "
            "Statistical Methods, 1.3.5.1 Measures of Location; "
            "no typical pattern size is imposed, and no pattern "
            "means undefined, never 0)."
        )

    def errors_page(
        self, message: PageMessage = None, error: PageMessage = None
    ) -> bytes:
        result = self.store.error_patterns()
        categories = self.store.list_cause_categories()
        category_counts = [
            sum(
                pattern["count"]
                for pattern in result["patterns"]
                if pattern["cause"] == category["name"]
            )
            for category in categories
        ]
        category_pattern_counts = [
            sum(
                1
                for pattern in result["patterns"]
                if pattern["cause"] == category["name"]
            )
            for category in categories
        ]
        options = "".join(
            f'<option value="{c["id"]}">{esc(c["name"])}</option>' for c in categories
        )
        rows = ""
        for pattern in result["patterns"]:
            cause_form = ""
            if categories:
                cause_form = self.form(
                    "/errors/cause",
                    f'<input type="hidden" name="labeler_id" '
                    f'value="{pattern["labeler_id"]}">'
                    f'<input type="hidden" name="chose" '
                    f'value="{esc(pattern["chose"])}">'
                    f'<input type="hidden" name="final" '
                    f'value="{esc(pattern["final"])}">'
                    f'<input type="hidden" name="instruction_version_id" '
                    f'value="{pattern["instruction_version_id"] or ""}">'
                    f"<label>Cause (your taxonomy) "
                    f'<select name="cause_id">{options}</select></label> '
                    "<label>Recorded by "
                    '<input name="actor" required></label>',
                    "Record cause",
                )
                if pattern["cause"]:
                    cause_form += self.form(
                        "/errors/cause/clear",
                        f'<input type="hidden" name="labeler_id" '
                        f'value="{pattern["labeler_id"]}">'
                        f'<input type="hidden" name="chose" '
                        f'value="{esc(pattern["chose"])}">'
                        f'<input type="hidden" name="final" '
                        f'value="{esc(pattern["final"])}">'
                        f'<input type="hidden" '
                        f'name="instruction_version_id" '
                        f'value="{pattern["instruction_version_id"] or ""}">'
                        "<label>Cleared by "
                        '<input name="actor" required></label>',
                        "Clear cause (back to uncategorised)",
                    )
            rows += (
                f"<tr><td>{esc(pattern['labeler_name'])}</td>"
                f"<td>{esc(pattern['chose'])} → {esc(pattern['final'])}</td>"
                f"<td>{esc(pattern['instruction_label'])}</td>"
                f"<td>{pattern['count']}</td>"
                f"<td>{esc(', '.join(pattern['batches']))}: tasks "
                f"{esc(', '.join(pattern['task_ids']))}</td>"
                f"<td>{esc(' | '.join(pattern['reasons']))}</td>"
                f"<td>{esc(pattern['cause'] or 'uncategorised')}"
                f"{cause_form}</td></tr>"
            )
        cause_rows = "".join(
            f"<tr><td>{esc(c['cause'])}</td>"
            f"<td>{esc(c['labeler_name'])}</td>"
            f"<td>{esc(c['instruction_label'])}</td>"
            f"<td>{c['count']}</td></tr>"
            for c in result["cause_counts"]
        )
        category_items = "".join(
            f"<li>{esc(c['name'])}"
            + self.form(
                f"/errors/categories/{c['id']}/rename",
                '<label>New name <input name="name" required></label> '
                '<label>Renamed by <input name="actor"></label>',
                "Rename",
            )
            + self.form(
                f"/errors/categories/{c['id']}/remove",
                '<label>Removed by <input name="actor"></label>',
                "Remove (refused while in use)",
            )
            + "</li>"
            for c in categories
        )
        body = f"""
        <p>An error is an original answer that differs from an agreed
        or adjudicated final. The program groups them by labeler,
        label pair, and instruction version; it offers no diagnosis.
        Causes are your own taxonomy, recorded by you per pattern.
        Uncategorised errors are counted, not hidden:
        {result["uncategorised"]} of {result["total_errors"]}.
        {esc(self._median_pattern_text(result["patterns"]))}</p>
        {("<p>" + esc(result["note"]) + "</p>") if result["note"] else ""}
        <p><a href="/errors/print">Printable repeated errors
        sheet</a>, or <a href="/errors.csv">Download repeated
        errors as CSV</a>.</p>
        <table><tr><th>Labeler</th><th>Chose → final</th>
        <th>Instructions</th><th>Errors</th><th>Where</th>
        <th>Adjudication reasons</th><th>Cause</th></tr>
        {
            rows
            or '<tr><td colspan="7">No errors against '
            "agreed/adjudicated finals yet.</td></tr>"
        }
        </table>
        <h2>Counts by cause × labeler × version</h2>
        <table><tr><th>Cause</th><th>Labeler</th><th>Instructions</th>
        <th>Errors</th></tr>{cause_rows}</table>
        <h2>Your cause categories</h2>
        <p>{esc(median_category_errors_text(category_counts))}</p>
        <p>{esc(median_category_patterns_text(category_pattern_counts))}</p>
        <p><a href="/errors/categories/print">Printable cause
        categories sheet</a>, or
        <a href="/errors/categories.csv">Download cause categories
        as CSV</a>. <a href="/errors/cause-decisions/print">Printable
        pattern-cause decisions</a>, or
        <a href="/errors/cause-decisions.csv">Download pattern-cause
        decisions as CSV</a>. <a href="/errors/category-changes/print">
        Printable cause-category changes</a>, or
        <a href="/errors/category-changes.csv">Download cause-category
        changes as CSV</a>.</p>
        <ul>{category_items or "<li>None yet — name your own.</li>"}</ul>
        {
            self.form(
                "/errors/categories",
                '<label>Category name <input name="name" required></label> '
                '<label>Named by <input name="created_by" required></label>',
                "Add cause category",
            )
        }
        """
        return self.page("Repeated errors", body, message, error)

    def errors_print_page(self) -> bytes:
        """Repeated errors as a clean printed sheet: the same
        store.error_patterns the screen reads, no form, causes as
        recorded by the lead and uncategorised counted in the open."""
        result = self.store.error_patterns()
        rows = "".join(
            f"<tr><td>{esc(p['labeler_name'])}</td>"
            f"<td>{esc(p['chose'])} → {esc(p['final'])}</td>"
            f"<td>{esc(p['instruction_label'])}</td>"
            f"<td>{p['count']}</td>"
            f"<td>{esc(', '.join(p['batches']))}: tasks "
            f"{esc(', '.join(p['task_ids']))}</td>"
            f"<td>{esc(' | '.join(p['reasons']))}</td>"
            f"<td>{esc(p['cause'] or 'uncategorised')}</td></tr>"
            for p in result["patterns"]
        ) or (
            '<tr><td colspan="7">No errors against '
            "agreed/adjudicated finals yet.</td></tr>"
        )
        cause_rows = (
            "".join(
                f"<tr><td>{esc(c['cause'])}</td>"
                f"<td>{esc(c['labeler_name'])}</td>"
                f"<td>{esc(c['instruction_label'])}</td>"
                f"<td>{c['count']}</td></tr>"
                for c in result["cause_counts"]
            )
            or '<tr><td colspan="4">No errors counted yet.</td></tr>'
        )
        note = f"<p>{esc(result['note'])}</p>" if result["note"] else ""
        body = (
            print_head("Printable repeated errors", "56rem")
            + f"""<p class="no-print"><a href="/errors">Back to repeated errors</a>
<a href="/errors.csv">Download repeated errors as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable repeated errors</h1>
<p>An error is an original answer that differs from an agreed or
adjudicated final, grouped by labeler, label pair, and instruction
version. The program offers no diagnosis; causes are the lead's own
taxonomy. Uncategorised errors are counted, not hidden:
{result["uncategorised"]} of {result["total_errors"]}.
{esc(self._median_pattern_text(result["patterns"]))}</p>
{note}
<table><tr><th>Labeler</th><th>Chose → final</th>
<th>Instructions</th><th>Errors</th><th>Where</th>
<th>Adjudication reasons</th><th>Cause</th></tr>
{rows}</table>
<h2>Counts by cause × labeler × version</h2>
<table><tr><th>Cause</th><th>Labeler</th><th>Instructions</th>
<th>Errors</th></tr>{cause_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def errors_csv(self) -> str:
        """The same error patterns as CSV, formula cells escaped."""
        result = self.store.error_patterns()
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "labeler",
                "chose",
                "final",
                "instructions",
                "errors",
                "batches",
                "task_ids",
                "adjudication_reasons",
                "cause",
                "uncategorised_errors",
                "total_errors",
                "median_pattern_errors",
            ]
        )
        median = self._median_pattern_errors(result["patterns"])
        median_text = "" if median is None else f"{float(median):.2f}"
        for p in result["patterns"]:
            writer.writerow(
                [
                    _csv_cell(p["labeler_name"]),
                    _csv_cell(p["chose"]),
                    _csv_cell(p["final"]),
                    _csv_cell(p["instruction_label"]),
                    p["count"],
                    _csv_cell(", ".join(p["batches"])),
                    _csv_cell(", ".join(p["task_ids"])),
                    _csv_cell(" | ".join(p["reasons"])),
                    _csv_cell(p["cause"] or "uncategorised"),
                    result["uncategorised"],
                    result["total_errors"],
                    median_text,
                ]
            )
        return out.getvalue()
