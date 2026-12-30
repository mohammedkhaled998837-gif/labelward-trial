"""Answer revision timeline screen: per task, original answer,
every revision, and each decision, with who and when."""

from typing import TYPE_CHECKING, Protocol

from ..revisions import RevisionsReport
from ..store_batches_types import BatchRow
from ..store_common import StoreError
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_print_note


class RevisionsStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def answer_revisions(self, batch_id: int) -> RevisionsReport: ...


class RevisionsPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> RevisionsStore: ...

    @staticmethod
    def _median_versions_text(report: RevisionsReport) -> str:
        median = report["median_answer_versions"]
        return "undefined" if median is None else f"{median:.2f}"

    @staticmethod
    def _revised_share_text(report: RevisionsReport) -> str:
        share = report["revised_share_percent"]
        return "undefined" if share is None else f"{share:.2f}%"

    def revisions_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        intro = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>Every task's answer story in recorded-time order: the
        <strong>original</strong> answer, each revision (the standing
        one is <strong>current</strong>, a withdrawn one is named
        withdrawn), rework sent and resolved, the adjudication, an
        accepted single, final corrections, and any exclusion — each
        with who and when. Original answers are never overwritten.
        Gold tasks never enter; excluded tasks stay in with their
        exclusion named. Median answer versions per task is the
        middle per-task answer-version count, or the mean of the
        two middle counts for an even number of tasks
        (NIST/SEMATECH e-Handbook 1.3.5.1); every displayed task
        counts once, including an excluded task and an unanswered
        task at 0. With no tasks it is undefined, and no typical
        revision count is applied. Revised share is the revised
        tasks as a percent of all displayed tasks, beside the
        revised count; with no tasks it is undefined, never 0,
        and no target share is applied.</p>
        """
        try:
            report = self.store.answer_revisions(batch_id)
        except StoreError as exc:
            return self.page(
                f"Answer revisions — {batch['name']}",
                intro + f"<p>Refused: {esc(str(exc))}</p>",
                message,
                error,
            )
        sections = self._revisions_sections(report)
        body = (
            intro
            + f"""
        <p>{report["tasks"]} task(s), {report["answer_versions"]}
        answer version(s),
        median answer versions per task {self._median_versions_text(report)},
        {report["revised_tasks"]} revised task(s),
        revised share {self._revised_share_text(report)},
        {report["adjudicated_tasks"]} adjudicated,
        {report["accepted_singles"]} accepted single(s),
        {report["final_corrections"]} final correction(s),
        {report["excluded_tasks"]} excluded, {report["events"]}
        event(s) in all.
        <a href="/batch/{batch_id}/revisions.csv">Download CSV</a>
        (one row per event, in timeline order), or open the
        <a href="/batch/{batch_id}/revisions/print">Printable answer
        revisions</a> sheet.</p>
        """
            + (sections or "<p>No tasks in this batch yet.</p>")
        )
        return self.page(f"Answer revisions — {batch['name']}", body, message, error)

    @staticmethod
    def _revisions_sections(report: RevisionsReport) -> str:
        sections = ""
        for task in report["rows"]:
            final = (
                f"final {esc(task['final_label'])} ({esc(task['final_provenance'])})"
                if task["final_provenance"]
                else "no final yet"
            )
            rows = "".join(
                f"<tr><td>{esc(event['at'])}</td>"
                f"<td>{esc(event['kind'])}</td>"
                f"<td>{esc(event['actor'])}</td>"
                f"<td>{esc(event['label'])}</td>"
                f"<td>{esc(event['standing'])}</td>"
                f"<td>{esc(event['detail'])}</td></tr>"
                for event in task["events"]
            )
            sections += f"""
            <h2>{esc(task["external_id"])} — {final}</h2>
            <table><tr><th>When</th><th>Event</th><th>Who</th>
            <th>Label</th><th>Standing</th><th>Detail</th></tr>
            {rows or '<tr><td colspan="6">No answers yet.</td></tr>'}
            </table>
            """
        return sections

    def revisions_print_page(self, batch_id: int) -> bytes | None:
        """The revision timeline as a clean printed sheet: the same
        report as the screen and CSV, no form or navigation."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.answer_revisions(batch_id)
        archived = archived_print_note(batch["archived_at"])
        sections = self._revisions_sections(report)
        summary = (
            f"{report['tasks']} task(s), "
            f"{report['answer_versions']} answer version(s), "
            f"median answer versions per task "
            f"{self._median_versions_text(report)}, "
            f"{report['revised_tasks']} revised task(s), "
            f"revised share {self._revised_share_text(report)}, "
            f"{report['adjudicated_tasks']} adjudicated, "
            f"{report['accepted_singles']} accepted single(s), "
            f"{report['final_corrections']} final correction(s), "
            f"{report['excluded_tasks']} excluded, "
            f"{report['events']} event(s) in all."
        )
        body = (
            print_head(f"Answer revisions: {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/revisions">
Back to Answer revisions</a>
<a href="/batch/{batch_id}/revisions.csv">
Download this report as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable answer revisions</h1>
<p>Batch {esc(batch["name"])}.{archived} Every task's answer story
in recorded-time order: the original answer, each revision (the
standing one is current, a withdrawn one is named withdrawn),
rework sent and resolved, the adjudication, an accepted single,
final corrections, and any exclusion — each with who and when.
Original answers are never overwritten. Gold tasks never enter;
excluded tasks stay in with their exclusion named.
Median answer versions per task is the middle per-task
answer-version count, or
the mean of the two middle counts for an even number of tasks
(NIST/SEMATECH e-Handbook 1.3.5.1); every displayed task counts
once, including an excluded task and an unanswered task at 0. With
no tasks it is undefined, and no typical revision count is
applied. Revised share is the revised tasks as a percent of all
displayed tasks, beside the revised count; with no tasks it is
undefined, never 0, and no target share is applied.</p>
<p>{summary}</p>
{sections or "<p>No tasks in this batch yet.</p>"}
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
