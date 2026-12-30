"""Guideline version screen: version per batch, who acknowledged."""

from typing import TYPE_CHECKING, Protocol

from ..guideline_version import AckRow, GuidelineReport, VersionRow
from ..store_batches_types import BatchRow
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head


class GuidelineStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def guideline_version(self, batch_id: int) -> GuidelineReport: ...


def _version_fields(version: str = "", effective: str = "", summary: str = "") -> str:
    return (
        f'<label>Version <input name="version" value="{esc(version)}" '
        "required></label> "
        "<label>Effective date (YYYY-MM-DD) "
        f'<input name="effective_date" value="{esc(effective)}" required></label> '
        f'<label>What changed <input name="summary" value="{esc(summary)}" '
        "required></label> "
    )


def _ack_fields(labeler: str = "", note: str = "", ack_date: str = "") -> str:
    return (
        f'<label>Labeler <input name="labeler_name" value="{esc(labeler)}" '
        "required></label> "
        '<label>State <select name="state" required>'
        '<option value="">choose pending or acknowledged</option>'
        '<option value="pending">pending</option>'
        '<option value="acknowledged">acknowledged</option></select></label> '
        "<label>Acknowledged date (acknowledged only) "
        f'<input name="ack_date" value="{esc(ack_date)}"></label> '
        f'<label>Note <input name="note" value="{esc(note)}"></label> '
    )


def _reason_actor(verb: str) -> str:
    return (
        f'<label>Why {verb} <input name="reason" required></label> '
        '<label>Recorded by <input name="actor" required></label>'
    )


class GuidelineVersionPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> GuidelineStore: ...

    def _ack_actions(self, batch_id: int, ack: AckRow) -> str:
        base = f"/batch/{batch_id}/guideline-version/ack/{ack['id']}"
        if ack["withdrawn"]:
            return self.form(f"{base}/restore", _reason_actor("restore"), "Restore")
        return self.form(
            f"{base}/correct",
            _ack_fields(ack["labeler_name"], ack["note"] or "", ack["ack_date"] or "")
            + _reason_actor("correct"),
            "Correct",
        ) + self.form(f"{base}/withdraw", _reason_actor("withdraw"), "Withdraw")

    def _version_block(self, batch_id: int, version: VersionRow, current: bool) -> str:
        base = f"/batch/{batch_id}/guideline-version/{version['id']}"
        standing = "withdrawn" if version["withdrawn"] else "standing"
        if current:
            standing += ", current"
        ack_rows = ""
        for ack in version["acks"]:
            ack_rows += (
                f"<tr><td>{esc(ack['labeler_name'])}</td>"
                f"<td>{esc(ack['state'])}</td>"
                f"<td>{esc(ack['ack_date'] or '')}</td>"
                f"<td>{esc(ack['note'] or '')}</td>"
                f"<td>{'withdrawn' if ack['withdrawn'] else 'standing'}</td>"
                f"<td>{self._ack_actions(batch_id, ack)}</td></tr>"
            )
        if not ack_rows:
            ack_rows = (
                '<tr><td colspan="6">No acknowledgements recorded '
                "for this version yet.</td></tr>"
            )
        if version["withdrawn"]:
            actions = self.form(
                f"{base}/restore", _reason_actor("restore"), "Restore version"
            )
        else:
            actions = (
                self.form(
                    f"{base}/ack",
                    _ack_fields()
                    + '<label>Recorded by <input name="actor" required></label>',
                    "Record acknowledgement",
                )
                + self.form(
                    f"{base}/correct",
                    _version_fields(
                        version["version"],
                        version["effective_date"],
                        version["summary"],
                    )
                    + _reason_actor("correct"),
                    "Correct version",
                )
                + self.form(
                    f"{base}/withdraw",
                    _reason_actor("withdraw"),
                    "Withdraw version",
                )
            )
        return f"""
        <h2>Version {esc(version["version"])} ({standing})</h2>
        <p>Effective {esc(version["effective_date"])}.
        What changed: {esc(version["summary"])}.</p>
        <table><tr><th>Labeler</th><th>State</th>
        <th>Acknowledged date</th><th>Note</th><th>Standing</th>
        <th>Correct / withdraw / restore</th></tr>{ack_rows}</table>
        {actions}
        """

    def guideline_version_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.guideline_version(batch_id)
        percent = report["percent_acknowledged"]
        percent_text = "undefined" if percent is None else f"{format(percent, 'f')}%"
        median_days = report["median_days_to_acknowledge"]
        median_text = "undefined" if median_days is None else format(median_days, "f")
        current = report["current_version"] or "none recorded"
        pending = ", ".join(report["pending_labelers"]) or "none"
        blocks = "".join(
            self._version_block(
                batch_id, version, version["id"] == report["current_version_id"]
            )
            for version in report["versions"]
        )
        if not blocks:
            blocks = (
                "<p>No guideline version recorded for this batch yet. "
                "Record the version this batch is labeling against.</p>"
            )
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>Record which guideline version this batch is on — the
        version label, the date it takes effect, and what changed —
        and each assigned labeler's acknowledgement, plainly
        pending or acknowledged; nothing is preselected and no
        acknowledgement deadline is invented. Current version:
        {esc(current)}. Assigned labelers {report["assigned"]},
        acknowledged {report["acknowledged"]}, pending
        {report["pending"]} named beside the total; acknowledged
        share {percent_text},
        median days to acknowledge {median_text}
        (acknowledgement date minus effective date over the
        current version's standing acknowledged
        acknowledgements, middle value or mean of the two middle
        values, NIST/SEMATECH e-Handbook 1.3.5.1; undefined when
        nobody has acknowledged it yet). Pending now:
        {esc(pending)}.
        Standing versions {report["standing_versions"]}, withdrawn
        {report["withdrawn_versions"]}.</p>
        <p><a href="/batch/{batch_id}/guideline-version.csv">Download
        versions and acknowledgements as CSV</a>
        <a href="/batch/{batch_id}/guideline-version/print">Printable
        guideline version</a>
        <a href="/guideline/decisions/print">Printable guideline
        decisions</a>
        <a href="/guideline/decisions.csv">guideline decisions
        as CSV</a>.</p>
        {blocks}
        <h2>Record a guideline version</h2>
        {
            self.form(
                f"/batch/{batch_id}/guideline-version",
                _version_fields()
                + '<label>Recorded by <input name="actor" required></label>',
                "Record version",
            )
        }
        """
        return self.page(f"Guideline version — {batch['name']}", body, message, error)

    def guideline_version_print_page(self, batch_id: int) -> bytes | None:
        """The guideline version report as a clean printed sheet:
        same report as the screen and CSV, no form or navigation."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.guideline_version(batch_id)
        percent = report["percent_acknowledged"]
        percent_text = "undefined" if percent is None else f"{format(percent, 'f')}%"
        median_days = report["median_days_to_acknowledge"]
        median_text = "undefined" if median_days is None else format(median_days, "f")
        current = report["current_version"] or "none recorded"
        pending = ", ".join(report["pending_labelers"]) or "none"
        archived = (
            " This batch is archived; the sheet prints its standing record as filed."
            if batch["archived_at"]
            else ""
        )
        blocks = ""
        for version in report["versions"]:
            standing = "withdrawn" if version["withdrawn"] else "standing"
            if version["id"] == report["current_version_id"]:
                standing += ", current"
            ack_rows = ""
            for ack in version["acks"]:
                ack_rows += (
                    f"<tr><td>{esc(ack['labeler_name'])}</td>"
                    f"<td>{esc(ack['state'])}</td>"
                    f"<td>{esc(ack['ack_date'] or '')}</td>"
                    f"<td>{esc(ack['note'] or '')}</td>"
                    f"<td>{'withdrawn' if ack['withdrawn'] else 'standing'}</td></tr>"
                )
            if not ack_rows:
                ack_rows = (
                    '<tr><td colspan="5">No acknowledgements recorded '
                    "for this version yet.</td></tr>"
                )
            blocks += f"""
        <h2>Version {esc(version["version"])} ({standing})</h2>
        <p>Effective {esc(version["effective_date"])}.
        What changed: {esc(version["summary"])}.</p>
        <table><tr><th>Labeler</th><th>State</th>
        <th>Acknowledged date</th><th>Note</th><th>Standing</th>
        </tr>{ack_rows}</table>
        """
        if not blocks:
            blocks = "<p>No guideline version recorded for this batch yet.</p>"
        body = (
            print_head(f"Guideline version — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/guideline-version">
Back to guideline version</a>
<a href="/batch/{batch_id}/guideline-version.csv">
Download versions and acknowledgements as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable guideline version — {esc(batch["name"])}</h1>
<p>Batch {esc(batch["name"])}.{archived} Which guideline version
this batch is on — the version label, the date it takes effect,
and what changed — and each assigned labeler's acknowledgement,
plainly pending or acknowledged; nothing is preselected and no
acknowledgement deadline is invented. The current version is the
standing one with the latest effective date. Pending labelers are
named — an explicit pending and no acknowledgement at all both
count — and the acknowledged share is undefined, never 0, when
no version is recorded or nobody is assigned. Withdrawn versions
and acknowledgements are named and stay outside the counts.</p>
<p>Current version: {esc(current)}. Assigned labelers
{report["assigned"]}, acknowledged {report["acknowledged"]},
pending {report["pending"]}; acknowledged share {percent_text},
median days to acknowledge {median_text}
(acknowledgement date minus effective date over the current version's standing
acknowledged acknowledgements, middle value or mean of the two
middle values, NIST/SEMATECH e-Handbook 1.3.5.1; undefined when
nobody has acknowledged it yet).
Pending now: {esc(pending)}. Standing versions
{report["standing_versions"]}, withdrawn
{report["withdrawn_versions"]}.</p>
{blocks}
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
