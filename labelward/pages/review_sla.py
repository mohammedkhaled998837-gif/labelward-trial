"""Review turnaround screen: leader target, packets, verdicts."""

from typing import TYPE_CHECKING, Protocol

from ..review_sla import EntryRow, ReviewSlaReport, TargetRow
from ..store_batches_types import BatchRow
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head


class ReviewSlaStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def review_sla(self, batch_id: int) -> ReviewSlaReport: ...


def _target_fields(
    days: str = "", basis: str = "", decided: str = "", effective: str = ""
) -> str:
    return (
        '<label>Target days <input name="target_days" '
        f'value="{esc(days)}" required></label> '
        f'<label>Basis <input name="basis" value="{esc(basis)}" required></label> '
        '<label>Decided by <input name="decided_by" '
        f'value="{esc(decided)}" required></label> '
        "<label>Effective date (YYYY-MM-DD) "
        f'<input name="effective_date" value="{esc(effective)}" required></label> '
    )


def _entry_fields(
    reference: str = "",
    ready: str = "",
    reviewer: str = "",
    note: str = "",
    reviewed: str = "",
) -> str:
    return (
        f'<label>Packet reference <input name="reference" '
        f'value="{esc(reference)}" required></label> '
        "<label>Ready date (YYYY-MM-DD) "
        f'<input name="ready_date" value="{esc(ready)}" required></label> '
        '<label>State <select name="state" required>'
        '<option value="">choose pending or reviewed</option>'
        '<option value="pending">pending</option>'
        '<option value="reviewed">reviewed</option></select></label> '
        "<label>Reviewed date (reviewed only) "
        f'<input name="reviewed_date" value="{esc(reviewed)}"></label> '
        f'<label>Reviewer <input name="reviewer" value="{esc(reviewer)}" '
        "required></label> "
        f'<label>Note <input name="note" value="{esc(note)}"></label> '
    )


def _reason_actor(verb: str) -> str:
    return (
        f'<label>Why {verb} <input name="reason" required></label> '
        '<label>Recorded by <input name="actor" required></label>'
    )


class ReviewSlaPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> ReviewSlaStore: ...

    def _target_block(self, batch_id: int, target: TargetRow, current: bool) -> str:
        base = f"/batch/{batch_id}/review-sla/target/{target['id']}"
        standing = "withdrawn" if target["withdrawn"] else "standing"
        if current:
            standing += ", current"
        if target["withdrawn"]:
            actions = self.form(
                f"{base}/restore", _reason_actor("restore"), "Restore target"
            )
        else:
            actions = self.form(
                f"{base}/correct",
                _target_fields(
                    str(target["target_days"]),
                    target["basis"],
                    target["decided_by"],
                    target["effective_date"],
                )
                + _reason_actor("correct"),
                "Correct target",
            ) + self.form(f"{base}/withdraw", _reason_actor("withdraw"), "Withdraw")
        return (
            f"<h3>Target {target['target_days']} days ({standing})</h3>"
            f"<p>Basis: {esc(target['basis'])}. Decided by "
            f"{esc(target['decided_by'])}, effective "
            f"{esc(target['effective_date'])}.</p>{actions}"
        )

    def _entry_actions(self, batch_id: int, entry: EntryRow) -> str:
        base = f"/batch/{batch_id}/review-sla/entry/{entry['id']}"
        if entry["withdrawn"]:
            return self.form(f"{base}/restore", _reason_actor("restore"), "Restore")
        return self.form(
            f"{base}/correct",
            _entry_fields(
                entry["reference"],
                entry["ready_date"],
                entry["reviewer"],
                entry["note"] or "",
                entry["reviewed_date"] or "",
            )
            + _reason_actor("correct"),
            "Correct",
        ) + self.form(f"{base}/withdraw", _reason_actor("withdraw"), "Withdraw")

    def review_sla_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.review_sla(batch_id)
        percent = report["percent_within"]
        percent_text = "undefined" if percent is None else f"{format(percent, 'f')}%"
        average = report["average_days"]
        average_text = "undefined" if average is None else format(average, "f")
        median = report["median_days"]
        median_text = "undefined" if median is None else format(median, "f")
        longest = report["longest_days"]
        longest_text = "undefined" if longest is None else str(longest)
        target_text = (
            "none recorded"
            if report["target_days"] is None
            else f"{report['target_days']} days"
        )
        pending = ", ".join(report["pending_references"]) or "none"
        over = ", ".join(report["over_references"]) or "none"
        rows = ""
        for entry in report["entries"]:
            days = entry["turnaround_days"]
            rows += (
                f"<tr><td>{esc(entry['reference'])}</td>"
                f"<td>{esc(entry['ready_date'])}</td>"
                f"<td>{esc(entry['state'])}</td>"
                f"<td>{esc(entry['reviewed_date'] or '')}</td>"
                f"<td>{esc(entry['reviewer'])}</td>"
                f"<td>{'' if days is None else days}</td>"
                f"<td>{esc(entry['verdict'])}</td>"
                f"<td>{'withdrawn' if entry['withdrawn'] else 'standing'}</td>"
                f"<td>{self._entry_actions(batch_id, entry)}</td></tr>"
            )
        if not rows:
            rows = (
                '<tr><td colspan="9">No review packets recorded '
                "for this batch yet.</td></tr>"
            )
        targets = "".join(
            self._target_block(
                batch_id, target, target["id"] == report["current_target_id"]
            )
            for target in report["targets"]
        )
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>Declare how many days a review packet may take — the
        target, its basis, who decided it, and the date it takes
        effect; nothing is preselected and no target is invented.
        Record each packet plainly pending or reviewed; turnaround
        is reviewed date minus ready date. Current target:
        {esc(target_text)}. Reviewed {report["reviewed"]}, pending
        {report["pending"]} named beside the total; within target
        {report["within"]}, over target {report["over"]}; share
        within target {percent_text}, average turnaround
        {average_text} days, median turnaround {median_text} days,
        longest {longest_text} days. Pending
        now: {esc(pending)}. Over target: {esc(over)}. Standing
        packets {report["standing_entries"]}, withdrawn
        {report["withdrawn_entries"]}.</p>
        <p><a href="/batch/{batch_id}/review-sla.csv">Download
        packets and verdicts as CSV</a> ·
        <a href="/batch/{batch_id}/review-sla/print">Printable
        review turnaround sheet</a>, or the
        <a href="/review-sla/decisions/print">Printable review
        turnaround decisions</a> register
        (<a href="/review-sla/decisions.csv">review turnaround
        decisions as CSV</a>) across all batches.</p>
        <table><tr><th>Packet</th><th>Ready</th><th>State</th>
        <th>Reviewed</th><th>Reviewer</th><th>Days</th><th>Verdict</th>
        <th>Standing</th><th>Correct / withdraw / restore</th></tr>
        {rows}</table>
        <h2>Record a review packet</h2>
        {
            self.form(
                f"/batch/{batch_id}/review-sla/entry",
                _entry_fields()
                + '<label>Recorded by <input name="actor" required></label>',
                "Record packet",
            )
        }
        <h2>Review targets</h2>
        {targets}
        <h3>Declare a review target</h3>
        {
            self.form(
                f"/batch/{batch_id}/review-sla/target",
                _target_fields()
                + '<label>Recorded by <input name="actor" required></label>',
                "Declare target",
            )
        }
        """
        return self.page(f"Review turnaround — {batch['name']}", body, message, error)

    def review_sla_print_page(self, batch_id: int) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.review_sla(batch_id)
        percent = report["percent_within"]
        percent_text = "undefined" if percent is None else f"{format(percent, 'f')}%"
        average = report["average_days"]
        average_text = "undefined" if average is None else format(average, "f")
        median = report["median_days"]
        median_text = "undefined" if median is None else format(median, "f")
        longest = report["longest_days"]
        longest_text = "undefined" if longest is None else str(longest)
        target_text = (
            "none recorded"
            if report["target_days"] is None
            else f"{report['target_days']} days"
        )
        pending = ", ".join(report["pending_references"]) or "none"
        over = ", ".join(report["over_references"]) or "none"
        rows = ""
        for entry in report["entries"]:
            days = entry["turnaround_days"]
            rows += (
                f"<tr><td>{esc(entry['reference'])}</td>"
                f"<td>{esc(entry['ready_date'])}</td>"
                f"<td>{esc(entry['state'])}</td>"
                f"<td>{esc(entry['reviewed_date'] or '')}</td>"
                f"<td>{esc(entry['reviewer'])}</td>"
                f"<td>{'' if days is None else days}</td>"
                f"<td>{esc(entry['verdict'])}</td>"
                f"<td>{'withdrawn' if entry['withdrawn'] else 'standing'}</td></tr>"
            )
        if not rows:
            rows = (
                '<tr><td colspan="8">No review packets recorded '
                "for this batch yet.</td></tr>"
            )
        targets = ""
        for target in report["targets"]:
            standing = "withdrawn" if target["withdrawn"] else "standing"
            if target["id"] == report["current_target_id"]:
                standing += ", current"
            targets += (
                f"<tr><td>{target['target_days']} days</td>"
                f"<td>{esc(target['basis'])}</td>"
                f"<td>{esc(target['decided_by'])}</td>"
                f"<td>{esc(target['effective_date'])}</td>"
                f"<td>{standing}</td></tr>"
            )
        if not targets:
            targets = (
                '<tr><td colspan="5">No review target recorded '
                "for this batch yet.</td></tr>"
            )
        body = (
            print_head(
                f"Review turnaround sheet: {esc(batch['name'])}",
                "56rem",
                cell_vertical_top=True,
            )
            + f"""<p class="no-print"><a href="/batch/{batch_id}/review-sla">Back to
review turnaround</a> <a href="/batch/{batch_id}/review-sla.csv">Review
turnaround (CSV)</a> Use your browser's print command for a paper
or PDF copy; this line does not print.</p>
<h1>Review turnaround sheet: {esc(batch["name"])}</h1>
<p>Turnaround is reviewed date minus ready date in days. The target
is the QA lead's own decision with its basis named below; nothing
is preselected and no target is invented. Withdrawn packets and
targets stay named below and stay out of every count.</p>
<table><tr><th>Measure</th><th>Value</th></tr>
<tr><td>Current target</td><td>{esc(target_text)}</td></tr>
<tr><td>Standing packets</td><td>{report["standing_entries"]}</td></tr>
<tr><td>Withdrawn packets</td><td>{report["withdrawn_entries"]}</td></tr>
<tr><td>Reviewed</td><td>{report["reviewed"]}</td></tr>
<tr><td>Pending</td><td>{report["pending"]}</td></tr>
<tr><td>Within target</td><td>{report["within"]}</td></tr>
<tr><td>Over target</td><td>{report["over"]}</td></tr>
<tr><td>Share within target</td><td>{percent_text}</td></tr>
<tr><td>Average turnaround (days)</td><td>{average_text}</td></tr>
<tr><td>Median turnaround (days)</td><td>{median_text}</td></tr>
<tr><td>Longest turnaround (days)</td><td>{longest_text}</td></tr>
<tr><td>Pending now</td><td>{esc(pending)}</td></tr>
<tr><td>Over target packets</td><td>{esc(over)}</td></tr>
</table>
<h2>Review packets</h2>
<table><tr><th>Packet</th><th>Ready</th><th>State</th>
<th>Reviewed</th><th>Reviewer</th><th>Days</th><th>Verdict</th>
<th>Standing</th></tr>
{rows}</table>
<h2>Review targets</h2>
<table><tr><th>Target</th><th>Basis</th><th>Decided by</th>
<th>Effective</th><th>Standing</th></tr>
{targets}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
