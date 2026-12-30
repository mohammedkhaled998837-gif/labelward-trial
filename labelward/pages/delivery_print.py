"""Delivery note print screen: one printable note per version.

Beside the version and file counts, the median delivered tasks
per delivered file (the middle recorded delivered count among
the note's files, each weighted equally; NIST/SEMATECH
e-Handbook 1.3.5.1) stands on screen and on the printed note;
with no delivered file it is undefined, never 0.
"""

from typing import TYPE_CHECKING, Protocol

from ..delivery_print import DeliveryPrintReport, median_delivered_tasks_text
from ..store_batches_types import BatchRow
from .common import PagesShellContract, esc


class DeliveryPrintStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def delivery_print(self, batch_id: int) -> DeliveryPrintReport: ...


class DeliveryPrintPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> DeliveryPrintStore: ...

    def delivery_print_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.delivery_print(batch_id)
        sections = ""
        for row in report["rows"]:
            label = (
                f"Version {row['version_no']}"
                if row["version_no"] is not None
                else "Unversioned delivery"
            )
            file_rows = (
                "".join(
                    f"<tr><td>#{note_file['id']}</td>"
                    f"<td>{esc(note_file['format'])}</td>"
                    f'<td><a href="/delivery/{note_file["id"]}/download">'
                    f"{esc(note_file['filename'])}</a></td>"
                    f"<td>{note_file['delivered_count']}</td>"
                    f"<td>{note_file['excluded_count']}</td>"
                    f"<td>{esc(note_file['note'] or '')}</td>"
                    f"<td>{esc(note_file['created_by'] or '')}</td>"
                    f"<td>{esc(note_file['recorded_date'] or '')}</td>"
                    f"<td><code>{esc(note_file['sha256'])}</code></td></tr>"
                    for note_file in row["files"]
                )
                or '<tr><td colspan="9">No files in this version.</td></tr>'
            )
            reason = f"<p>Reason: {esc(row['reason'])}</p>" if row["reason"] else ""
            sections += f"""
            <section class="delivery-note">
            <h2>Delivery note — {esc(batch["name"])}, {label}</h2>
            <p>Status: <strong>{esc(row["status"])}</strong> ({esc(row["kind"])}).
            Delivered by {esc(row["created_by"] or "not recorded")} at
            {esc(row["created_at"])}{
                f", recorded date {esc(row['recorded_date'])}"
                if row["recorded_date"]
                else ""
            }.
            Files in this version: {len(row["files"])}. Delivered and
            excluded counts belong to each file and are not added
            across formats, because the same tasks repeat in every
            format.</p>
            {reason}
            <table><tr><th>#</th><th>Format</th><th>File</th>
            <th>Delivered</th><th>Excluded</th><th>Note</th>
            <th>By</th><th>Recorded date</th><th>SHA-256</th></tr>
            {file_rows}</table>
            <p>Delivered by: ______________________ &nbsp;
            Received by: ______________________ &nbsp;
            Date: ______________________</p>
            </section>
            """
        if not sections:
            sections = (
                "<p>No delivery yet for this batch, so there is no "
                "delivery note to print. Create a delivery on the "
                "Deliver page first.</p>"
            )
        current = report["current_version_no"]
        median_text = median_delivered_tasks_text(report)
        body = f"""
        <style>
        @media print {{
          nav, .no-print {{ display: none; }}
          .delivery-note {{ break-inside: avoid; }}
        }}
        </style>
        <p class="no-print"><a href="/batch/{batch_id}">Back to batch</a>
        · <a href="/batch/{batch_id}/deliver">Deliver</a>
        · <a href="/batch/{batch_id}/delivery-print.csv">Download
        this delivery note as CSV</a>
        · <button type="button" onclick="window.print()">Print</button></p>
        <p class="no-print">Versions {report["versions"]}, files
        {report["files"]}, current version
        {current if current is not None else "none"}.
        Median delivered tasks per delivered file: {median_text}
        (the middle recorded delivered count among the note's
        files, each weighted equally; with no delivered file it is
        undefined, never 0). Each note below
        is read from the frozen delivery record exactly as delivered;
        printing it changes nothing, and a superseded or withdrawn
        version stays named as such.</p>
        <p>Median delivered tasks per delivered file: {median_text}.</p>
        {sections}
        """
        return self.page(
            f"Delivery note (print) — {batch['name']}", body, message, error
        )
