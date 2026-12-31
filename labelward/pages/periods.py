"""Screen page methods split from web.py; behavior unchanged."""

from ..store_common import StoreError, check_no_control_chars
from .archives_print import (
    archive_drill_share_text,
    median_archives_per_creator_text,
)
from .common import PagesShellContract, esc
from .issued_reports_print import (
    median_versions_per_issued_period_text,
    standing_share_text,
)
from .periods_month import PeriodsMonthPagesMixin
from .periods_types import median_period_finals_text


class PeriodsPagesMixin(PeriodsMonthPagesMixin, PagesShellContract):
    def periods_page(
        self,
        level: str = "month",
        period: str = "",
        message: str | None = None,
        error: str | None = None,
    ) -> bytes:
        import calendar as _cal

        fiscal = self.store.fiscal_start_month()
        options = "".join(
            f'<option value="{m}"'
            + (" selected" if fiscal == m else "")
            + f">{_cal.month_name[m]}</option>"
            for m in range(1, 13)
        )
        body = f"""
        <p>A quarter is exactly its 3 issued months; a year is
        exactly its 4 issued quarters. Issued reports are frozen
        versions with hashes. A later correction shows as
        then / now / delta, never a silent rewrite. A batch
        belongs by its creation date.</p>
        <h2>Fiscal year</h2>
        {
            self.form(
                "/periods/fiscal",
                f'''
        <label>Fiscal year starts in:
        <select name="month" required>
        <option value="">— choose —</option>{options}</select></label>
        <label>Set by <input name="actor" required></label>
        <label>Reason (needed to change it)
        <input name="reason"></label>''',
                "Save fiscal start",
            )
        }
        <p><a href="/periods/fiscal/print">Printable fiscal-year
        setting</a> · <a href="/periods/fiscal.csv">Fiscal-year
        setting (CSV)</a></p>
        <h2>Period</h2>
        <form method="get" action="/periods">
        <label>Level <select name="level">
        {
            "".join(
                f'<option value="{entry}"'
                + (" selected" if level == entry else "")
                + f">{entry}</option>"
                for entry in ("month", "quarter", "year")
            )
        }
        </select></label>
        <label>First month (YYYY-MM)
        <input name="period" value="{esc(period)}"
        placeholder="2027-04" required></label>
        <button type="submit">Show period</button></form>
        """
        if level not in ("month", "quarter", "year"):
            # A blank or unknown level typed in the address is refused
            # by name even with no period yet; it never silently
            # becomes the month.
            try:
                check_no_control_chars(level, "period level")
            except StoreError as exc:
                return self.page("Periods", body, message, str(exc))
            return self.page(
                "Periods",
                body,
                message,
                f"unknown period level {level!r}; choose month, "
                "quarter, or year; nothing was issued",
            )
        if period:
            try:
                view = self.store.period_view(level, period)
            except StoreError as exc:
                return self.page("Periods", body, message, str(exc))
            now, then = view["now"], view["then"]
            if view["issued"]:
                state = (
                    f"issued v{view['issued']['version_no']} "
                    f"by {esc(view['issued']['issuer'])} on "
                    f"{esc(view['issued']['issued_date'])}; "
                    f"Markdown SHA-256 "
                    f"<code>{esc(view['issued']['md_sha256'])}</code>; "
                    f'<a href="/period-report/'
                    f'{view["issued"]["id"]}.md">download MD</a> · '
                    f'<a href="/period-report/'
                    f'{view["issued"]["id"]}.json">download JSON</a> · '
                    f'<a href="/period-report/'
                    f'{view["issued"]["id"]}/print">printable sheet</a> · '
                    f'<a href="/period-report/'
                    f'{view["issued"]["id"]}.csv">CSV</a>'
                )
            else:
                state = "not issued"
                if view["missing_children"]:
                    state += " — missing issued " + ", ".join(view["missing_children"])
            final_labels = esc(
                ", ".join(f"{k} {v}" for k, v in sorted(now["per_label_final"].items()))
                or "none"
            )
            body += f"""
            <h2>{esc(level)} {esc(period)} ({esc(view["start"])} to
            {esc(view["end"])})</h2>
            <p>State: {state}.</p>
            <p>Now: imported {now["imported"]} = delivered
            {now["delivered"]} + ready {now.get("ready", 0)} + excluded {
                now["excluded"]
            } +
            unlabeled {now["unlabeled"]}. Final labels:
            {final_labels}. Median finals per label: {
                median_period_finals_text(now["per_label_final"])
            } (the middle final count over the period's labels,
            each label weighted equally including a real zero, or
            the mean of the two middle counts for an even label
            count, after NIST/SEMATECH e-Handbook 1.3.5.1; no
            label counts is undefined, never 0, and no typical
            finals-per-label count is invented).</p>
            """
            body += (
                f'<p><a href="/periods/print?level={esc(level)}'
                f'&amp;period={esc(period)}">Printable periods sheet</a> '
                f'<a href="/periods.csv?level={esc(level)}'
                f'&amp;period={esc(period)}">Download periods as CSV</a></p>'
            )
            body += self._project_split_html(now.get("project_split"))
            if then is not None:
                then_final_labels = esc(
                    ", ".join(
                        f"{k} {v}" for k, v in sorted(then["per_label_final"].items())
                    )
                    or "none"
                )
                body += f"""<p>Then (as issued): imported
                {then["imported"]}, delivered {then["delivered"]},
                ready {then.get("ready", 0)},
                excluded {then["excluded"]}. Final labels:
                {then_final_labels}.</p>"""
                rows = "".join(
                    f"<tr><td>{esc(d['measure'])}</td>"
                    f"<td>{d['then']}</td><td>{d['now']}</td>"
                    f"<td>{d['delta']:+d}</td>"
                    f"<td>{esc(d['cause'])}</td></tr>"
                    for d in view["delta_lines"]
                )
                body += "<h3>Corrections since issue — then / now / delta</h3>" + (
                    f"<table><tr><th>Measure</th><th>Then</th>"
                    f"<th>Now</th><th>Delta</th><th>Cause</th>"
                    f"</tr>{rows}</table>"
                    if rows
                    else "<p>No difference from the issued report.</p>"
                )
            if view["built_on_withdrawn"]:
                body += (
                    '<p class="warn">Built on a withdrawn '
                    "child ("
                    + esc(", ".join(view["built_on_withdrawn"]))
                    + ") — re-issue to refresh.</p>"
                )
            body += self.form(
                "/periods/issue",
                f"""
            <input type="hidden" name="level" value="{esc(level)}">
            <input type="hidden" name="period" value="{esc(period)}">
            <label>Issuer <input name="issuer" required></label>
            <label>Issue date <input name="issued_date" type="date"
            required></label>
            <label>Note <input name="note"></label>
            <label><input type="checkbox" name="no_note" value="1">
            No note (explicit)</label>
            <label>Re-issue reason (needed for a new version)
            <input name="reason"></label>""",
                "Issue this period report",
            )
            if view["issued"]:
                body += self.form(
                    "/periods/withdraw",
                    f"""
                <input type="hidden" name="report_id"
                value="{view["issued"]["id"]}">
                <label>Withdraw reason <input name="reason"
                required></label>
                <label>Withdrawn by <input name="actor" required>
                </label>""",
                    "Withdraw issued version",
                )
        issued = self.store.list_issued_periods()
        rows = "".join(
            f"<tr><td>{esc(r['level'])}</td>"
            f"<td>{esc(r['period_start'][:7])}</td>"
            f"<td>v{r['version_no']}</td><td>{esc(r['status'])}</td>"
            f"<td>{esc(r['issuer'])}</td>"
            f"<td>{esc(r['issued_date'])}</td>"
            f'<td><a href="/period-report/{r["id"]}.md">MD</a> · '
            f'<a href="/period-report/{r["id"]}.json">JSON</a> · '
            f'<a href="/period-report/{r["id"]}/print">Print</a> · '
            f'<a href="/period-report/{r["id"]}.csv">CSV</a></td>'
            f"<td><code>{esc(r['md_sha256'][:12])}…</code>"
            + (
                ""
                if r.get("hash_ok", True)
                else ' <strong class="warn">hash mismatch — files not served</strong>'
            )
            + "</td></tr>"
            for r in issued
        )
        standing = sum(1 for r in issued if r["status"] == "issued")
        body += (
            "<h2>Issued reports</h2>"
            f"<p>Median versions per issued period: "
            f"{median_versions_per_issued_period_text(issued)} "
            "(the middle version count per issued period, withdrawn "
            "versions included; NIST/SEMATECH e-Handbook 1.3.5.1, "
            "no typical version count imposed).</p>"
            f"<p>Issued reports {len(issued)}: issued {standing}, "
            f"withdrawn {len(issued) - standing}, standing share "
            f"{standing_share_text(issued)} (issued versions over "
            "all versions, withdrawn versions staying in the "
            "denominator; no target share is set).</p>"
            '<p><a href="/periods/issued/print">Printable issued '
            "reports register</a> · "
            '<a href="/periods/issued.csv">Issued reports (CSV)</a></p>'
        ) + (
            f"<table><tr><th>Level</th><th>Period</th>"
            f"<th>Version</th><th>Status</th><th>Issuer</th>"
            f"<th>Date</th><th>Files</th><th>SHA-256</th></tr>"
            f"{rows}</table>"
            if rows
            else "<p>None issued yet.</p>"
        )
        archives = self.store.list_archives()
        archive_rows = ""
        for archive in archives:
            archive_rows += (
                f"<tr><td>{esc(archive['period'])} "
                f"v{archive['version_no']}</td>"
                f"<td>{esc(archive['path'])}</td>"
                f"<td>retention until "
                f"{esc(archive['retention_until'])}</td>"
                "<td>"
                + (
                    "verified " + esc(archive["verified_at"])
                    if archive["verified_at"]
                    else "NOT verified"
                )
                + "</td>"
                f"<td>{esc(archive['drill_result'] or 'no drill yet')}"
                + (f" {esc(archive['drill_at'])}" if archive["drill_at"] else "")
                + "</td><td>"
                + self.form(
                    f"/periods/archive/{archive['id']}/verify", "", "Verify archive"
                )
                + self.form(
                    f"/periods/archive/{archive['id']}/drill",
                    "<label>Drill copy path "
                    '<input name="target_path" required></label> '
                    '<label>Drill by <input name="actor" required>'
                    "</label>",
                    "Restore drill to separate copy",
                )
                + self.form(
                    f"/periods/archive/{archive['id']}/retention",
                    '<label>Keep until <input name="retention_until" '
                    'type="date" required></label> '
                    '<label>Changed by <input name="actor" required>'
                    "</label> <label>Reason "
                    '<input name="reason" required></label>',
                    "Change retention (old date kept in history)",
                )
                + "</td></tr>"
            )
        tombstones = "".join(
            f"<li>{esc(t['period'])} deleted {esc(t['created_at'])} "
            f"by {esc(t['actor'])}: {esc(t['reason'])}; archive "
            f"manifest <code>{esc(t['manifest_sha256'])}</code>; "
            f"retained shared: {esc(t['retained_shared'])}</li>"
            for t in self.store.list_tombstones()
        )
        body += f"""
        <h2>Archive an issued year</h2>
        <p>Archive only an issued fiscal year. You choose the
        folder and how long to keep it; nothing is preselected
        and no purge is ever scheduled. The bundle holds a
        whole-database copy, the issued report files, delivery
        files, and a manifest with SHA-256 hashes and counts;
        it is verified immediately, and a failed verification
        means the year is not marked archived.</p>
        {
            self.form(
                "/periods/archive",
                f'''
        <label>Fiscal year first month (YYYY-MM)
        <input name="period" value="{
                    esc(period if level == 'year' else '')
                }" required></label>
        <label>Archive folder <input name="folder" required></label>
        <label>Keep until (retention date you choose)
        <input name="retention_until" type="date" required></label>
        <label>Archived by <input name="actor" required></label>
        <label>Note <input name="note"></label>''',
                "Archive issued year and verify it",
            )
        }
        <h2>Archives</h2>
        <p>Drill share: {archive_drill_share_text(archives)}
        (archives with a recorded restore drill over all archives;
        no drill-share target is imposed).
        Median archives per creator: {median_archives_per_creator_text(archives)}
        (median recorded archive count per named creator, each
        such creator weighted equally; a creator with no archive
        is not invented as a zero, and no typical archive count
        is invented).</p>
        <p><a href="/periods/archives/print">Printable archives
        and tombstones register</a> ·
        <a href="/periods/archives.csv">Download archives register
        as CSV</a> ·
        <a href="/periods/archive-decisions/print">Printable
        year-archive decisions</a> ·
        <a href="/periods/archive-decisions.csv">Year-archive
        decisions (CSV)</a></p>
        {
            f"<table><tr><th>Year</th><th>Bundle</th><th>Retention</th><th>Verified</th><th>Drill</th><th>Actions</th></tr>{archive_rows}</table>"
            if archive_rows
            else "<p>None archived yet.</p>"
        }
        <h2>Delete a fiscal year after retention</h2>
        <p class="warn">Deletion is final. It is refused unless a
        verified archive exists and today is after its retention
        date. A tombstone keeps the year, archive manifest hash,
        who, when, why, and the shared labelers, projects, and
        instruction sets retained.</p>
        {
            self.form(
                "/periods/delete-year",
                '''
        <label>Fiscal year first month (YYYY-MM)
        <input name="period" required></label>
        <label>Type the fiscal year again to confirm
        <input name="typed_period" required></label>
        <label>Reason <input name="reason" required></label>
        <label>Deleted by <input name="actor" required></label>''',
                "Delete fiscal year (final)",
            )
        }
        <h2>Tombstones</h2>
        <ul>{tombstones or "<li>No year deleted.</li>"}</ul>
        """
        return self.page("Periods", body, message, error)
