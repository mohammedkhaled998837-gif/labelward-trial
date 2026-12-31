"""Printable periods sheet and CSV (pages/periods.py screen).

Both read the same store.period_view + store.list_issued_periods as
the Periods screen, so the paper numbers cannot disagree with it.
"""

import io
from typing import TYPE_CHECKING

from ..csv_writer import csv_writer
from ..store_common import StoreError, _csv_cell
from .common import esc
from .periods_types import (
    IssuedPeriod,
    PeriodsStore,
    PeriodView,
    median_period_finals_per_label,
    median_period_finals_text,
)
from .print_style import PRINT_SIGN_FOOTER, print_head


class PeriodsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> PeriodsStore: ...

    def _period_choice(self, level: str, period: str) -> PeriodView:
        if not level or not period:
            raise StoreError(
                "choose a level and first month (YYYY-MM) for the "
                "periods sheet; no period is assumed"
            )
        return self.store.period_view(level, period)

    def periods_print_page(self, level: str = "", period: str = "") -> bytes:
        """The chosen period as a clean printed sheet: state, now
        totals, then/now/delta when issued, and the issued-reports
        list, with no form."""
        view = self._period_choice(level, period)
        now, then = view["now"], view["then"]
        if view["issued"]:
            state = (
                f"issued v{view['issued']['version_no']} "
                f"by {esc(view['issued']['issuer'])} on "
                f"{esc(view['issued']['issued_date'])}; "
                f"Markdown SHA-256 "
                f"<code>{esc(view['issued']['md_sha256'])}</code>"
            )
        else:
            state = "not issued"
            if view["missing_children"]:
                state += " — missing issued " + esc(", ".join(view["missing_children"]))
        final_labels = esc(
            ", ".join(f"{k} {v}" for k, v in sorted(now["per_label_final"].items()))
            or "none"
        )
        delta_html = ""
        if then is not None:
            rows = "".join(
                f"<tr><td>{esc(d['measure'])}</td>"
                f"<td>{d['then']}</td><td>{d['now']}</td>"
                f"<td>{d['delta']:+d}</td>"
                f"<td>{esc(d['cause'])}</td></tr>"
                for d in view["delta_lines"]
            )
            delta_html = "<h2>Corrections since issue — then / now / delta</h2>" + (
                f"<table><tr><th>Measure</th><th>Then</th>"
                f"<th>Now</th><th>Delta</th><th>Cause</th>"
                f"</tr>{rows}</table>"
                if rows
                else "<p>No difference from the issued report.</p>"
            )
        if view["built_on_withdrawn"]:
            delta_html += (
                '<p class="warn">Built on a withdrawn child ('
                + esc(", ".join(view["built_on_withdrawn"]))
                + ") — re-issue to refresh.</p>"
            )
        issued_rows = (
            "".join(
                f"<tr><td>{esc(r['level'])}</td>"
                f"<td>{esc(r['period_start'][:7])}</td>"
                f"<td>v{r['version_no']}</td><td>{esc(r['status'])}</td>"
                f"<td>{esc(r['issuer'])}</td>"
                f"<td>{esc(r['issued_date'])}</td>"
                f"<td><code>{esc(r['md_sha256'])}</code>"
                + (
                    ""
                    if r.get("hash_ok", True)
                    else ' <strong class="warn">hash mismatch'
                    " — files not served</strong>"
                )
                + "</td></tr>"
                for r in self.store.list_issued_periods()
            )
            or '<tr><td colspan="7">None issued yet.</td></tr>'
        )
        body = (
            print_head(f"Printable periods — {esc(level)} {esc(period)}", "56rem")
            + f"""\
<p class="no-print"><a href="/periods?level={esc(level)}&amp;period={esc(period)}">
Back to periods</a>
<a href="/periods.csv?level={esc(level)}&amp;period={esc(period)}">
Download periods as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable periods — {esc(level)} {esc(period)}
({esc(view["start"])} to {esc(view["end"])})</h1>
<p>A quarter is exactly its 3 issued months; a year is exactly its
4 issued quarters. Issued reports are frozen versions with hashes;
a later correction shows as then / now / delta, never a silent
rewrite. A batch belongs by its creation date.</p>
<p>State: {state}.</p>
<p>Now: imported {now["imported"]} = delivered {now["delivered"]} + ready {
                now.get("ready", 0)
            } +
excluded {now["excluded"]} + unlabeled {now["unlabeled"]}.
Final labels: {final_labels}. Median finals per label: {
                median_period_finals_text(now["per_label_final"])
            } (the middle
final count over the period's labels, each label weighted equally
including a real zero, or the mean of the two middle counts for an
even label count, after NIST/SEMATECH e-Handbook 1.3.5.1; no label
counts is undefined, never 0, and no typical finals-per-label
count is invented).</p>
{delta_html}
<h2>Issued reports</h2>
<table><tr><th>Level</th><th>Period</th><th>Version</th>
<th>Status</th><th>Issuer</th><th>Date</th><th>SHA-256</th></tr>
{issued_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def periods_csv(self, level: str = "", period: str = "") -> str:
        """The same chosen period and issued list as CSV, formula
        cells escaped."""
        view = self._period_choice(level, period)
        now = view["now"]
        issued = view["issued"]
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "level",
                "period",
                "start",
                "end",
                "section",
                "state",
                "version",
                "issuer",
                "issued_date",
                "md_sha256",
                "imported",
                "delivered",
                "ready",
                "excluded",
                "unlabeled",
                "final_labels",
                "missing_children",
                "median_period_finals_per_label",
            ]
        )
        median = median_period_finals_per_label(now["per_label_final"])
        writer.writerow(
            [
                _csv_cell(level),
                _csv_cell(period),
                view["start"],
                view["end"],
                "period",
                "issued" if issued else "not issued",
                issued["version_no"] if issued else "",
                _csv_cell(issued["issuer"]) if issued else "",
                issued["issued_date"] if issued else "",
                issued["md_sha256"] if issued else "",
                now["imported"],
                now["delivered"],
                now.get("ready", 0),
                now["excluded"],
                now["unlabeled"],
                _csv_cell(
                    ", ".join(
                        f"{k} {v}" for k, v in sorted(now["per_label_final"].items())
                    )
                ),
                _csv_cell(", ".join(view["missing_children"])),
                "" if median is None else f"{median:.2f}",
            ]
        )
        for d in view["delta_lines"]:
            writer.writerow(
                [
                    _csv_cell(level),
                    _csv_cell(period),
                    view["start"],
                    view["end"],
                    "delta",
                    _csv_cell(d["measure"]),
                    "",
                    "",
                    "",
                    "",
                    d["then"],
                    d["now"],
                    f"{d['delta']:+d}",
                    "",
                    "",
                    _csv_cell(d["cause"]),
                    "",
                    "",
                ]
            )
        for r in self.store.list_issued_periods():
            writer.writerow(
                [
                    _csv_cell(r["level"]),
                    _csv_cell(r["period_start"][:7]),
                    r["period_start"],
                    r["period_end"],
                    "issued-report",
                    _csv_cell(r["status"]),
                    r["version_no"],
                    _csv_cell(r["issuer"]),
                    r["issued_date"],
                    r["md_sha256"],
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                ]
            )
        return out.getvalue()

    def _issued_report(self, report_id: int) -> IssuedPeriod | None:
        report = self.store.get_issued_period(report_id)
        if report is not None and not report.get("hash_ok", True):
            raise StoreError(
                "hash mismatch — this issued report's files no "
                "longer match its recorded SHA-256, so its sheet "
                "and CSV are not served"
            )
        return report

    def issued_report_print_page(self, report_id: int) -> bytes | None:
        """One frozen issued version as a clean printed sheet: the
        same get_issued_period totals as its MD/JSON downloads, so
        the paper numbers cannot disagree with the frozen files.
        Withdrawn versions are named with who and why and still
        print their frozen numbers; unknown ids return None."""
        report = self._issued_report(report_id)
        if report is None:
            return None
        totals = report["totals"]
        final_labels = esc(
            ", ".join(f"{k} {v}" for k, v in sorted(totals["per_label_final"].items()))
            or "none"
        )
        labeler_rows = (
            "".join(
                f"<tr><td>{esc(name)}</td>"
                f"<td>{p['matched_final']}/{p['compared_final']}</td>"
                f"<td>{esc(p['status'])}</td></tr>"
                for name, p in sorted(totals["per_labeler"].items())
            )
            or '<tr><td colspan="3">No labelers in this period.</td></tr>'
        )
        child_rows = "".join(
            f"<tr><td>{esc(c['level'])}</td><td>{esc(c['period'])}</td>"
            f"<td>v{c['version_no']}</td></tr>"
            for c in report["child_versions"]
        )
        children = (
            "<h2>Built from issued children</h2><table><tr><th>Level</th>"
            f"<th>Period</th><th>Version</th></tr>{child_rows}</table>"
            if child_rows
            else ""
        )
        withdrawn = ""
        if report["status"] == "withdrawn":
            withdrawn = (
                f"<p>Withdrawn by {esc(report['withdrawn_by'] or '')}: "
                f"{esc(report['withdraw_reason'] or '')}. The frozen "
                "numbers below are this version as issued.</p>"
            )
        note = f"<p>Note: {esc(report['note'])}</p>" if report["note"] else ""
        reason = (
            f"<p>Re-issue reason: {esc(report['reason'])}</p>"
            if report["reason"]
            else ""
        )
        body = (
            print_head(
                f"""Printable issued period report — {esc(report["level"])}
{esc(report["period_start"][:7])} v{report["version_no"]}""",
                "56rem",
            )
            + f"""<p class="no-print"><a href="/periods">Back to periods</a>
<a href="/period-report/{report["id"]}.csv">
Download this issued report as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable issued period report — {esc(report["level"])}
{esc(report["period_start"][:7])} v{report["version_no"]}
({esc(report["period_start"])} to {esc(report["period_end"])})</h1>
<p>State: {esc(report["status"])} v{report["version_no"]}
by {esc(report["issuer"])} on {esc(report["issued_date"])}.
This sheet reads the frozen totals of this version, the same
numbers as its Markdown and JSON files; a later correction never
rewrites it.</p>
{withdrawn}{note}{reason}
<p>Frozen totals: imported {totals["imported"]} =
delivered {totals["delivered"]} + ready {totals.get("ready", 0)} +
excluded {totals["excluded"]}
+ unlabeled {totals["unlabeled"]}. Final labels:
{final_labels}.</p>
<p>Markdown SHA-256 <code>{esc(report["md_sha256"])}</code><br>
JSON SHA-256 <code>{esc(report["json_sha256"])}</code></p>
{children}
<h2>Labelers</h2>
<table><tr><th>Labeler</th><th>Matched / compared final</th>
<th>Status</th></tr>{labeler_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def issued_report_csv(self, report_id: int) -> str | None:
        """The same frozen issued version as CSV: one report row,
        then labeler and child rows, formula cells escaped."""
        report = self._issued_report(report_id)
        if report is None:
            return None
        totals = report["totals"]
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "level",
                "period_start",
                "period_end",
                "version",
                "status",
                "issuer",
                "issued_date",
                "section",
                "name",
                "imported",
                "delivered",
                "ready",
                "excluded",
                "unlabeled",
                "final_labels",
                "matched_final",
                "compared_final",
                "md_sha256",
                "json_sha256",
            ]
        )
        base = [
            _csv_cell(report["level"]),
            report["period_start"],
            report["period_end"],
            report["version_no"],
            _csv_cell(report["status"]),
            _csv_cell(report["issuer"]),
            report["issued_date"],
        ]
        writer.writerow(
            base
            + [
                "report",
                "",
                totals["imported"],
                totals["delivered"],
                totals.get("ready", 0),
                totals["excluded"],
                totals["unlabeled"],
                _csv_cell(
                    ", ".join(
                        f"{k} {v}" for k, v in sorted(totals["per_label_final"].items())
                    )
                ),
                "",
                "",
                report["md_sha256"],
                report["json_sha256"],
            ]
        )
        for name, p in sorted(totals["per_labeler"].items()):
            writer.writerow(
                base
                + [
                    "labeler",
                    _csv_cell(name),
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    p["matched_final"],
                    p["compared_final"],
                    "",
                    "",
                ]
            )
        for c in report["child_versions"]:
            writer.writerow(
                base
                + [
                    "child",
                    _csv_cell(f"{c['level']} {c['period']} v{c['version_no']}"),
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                ]
            )
        return out.getvalue()
