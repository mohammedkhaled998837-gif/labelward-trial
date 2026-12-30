"""Printable delivery history register and CSV for one batch.

Both read the same store.list_delivery_versions /
store.list_deliveries rows as the Deliver screen's Delivery
versions and Deliveries tables, so the paper register cannot
disagree with the screen. The delivery plan sheet prints the plan
before a delivery is created and the delivery note prints one
version; this sheet is the whole frozen register. Counts belong
to each file and are never added across formats, because the same
tasks repeat in every format. A superseded or withdrawn version
stays named as recorded.
"""

from collections.abc import Iterable, Mapping
from decimal import Decimal
from typing import TYPE_CHECKING, Protocol

from ..median_common import median_decimal_counts
from ..store_batches_types import BatchRow
from ..store_delivery_types import DeliveryRow, DeliveryVersionRow
from .common import csv_text, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import DELIVERY_CSV_HEADER, delivery_csv_row


class DeliveryHistoryPrintStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def list_deliveries(self, batch_id: int) -> list[DeliveryRow]: ...

    def list_delivery_versions(self, batch_id: int) -> list[DeliveryVersionRow]: ...


def delivery_status_text(statuses: Iterable[str]) -> str:
    """Version counts by status, sorted by status name, as both
    delivery print sheets show them beside the version count."""
    counts: dict[str, int] = {}
    for status in statuses:
        counts[status] = counts.get(status, 0) + 1
    return " · ".join(
        f"{esc(status)} {count}" for status, count in sorted(counts.items())
    )


def delivery_version_cells(version: Mapping[str, object]) -> str:
    """The version cells both delivery print sheets share, in
    table order; a caller with a batch column puts it before."""
    return (
        f"<td>{version['version_no']}</td>"
        f"<td>{esc(version['kind'])}</td>"
        f"<td>{esc(version['status'])}</td>"
        f'<td dir="auto">{esc(version["reason"])}</td>'
        f'<td dir="auto">{esc(version["created_by"])}</td>'
        f"<td>{esc(version['created_at'])}</td>"
    )


def delivery_file_cells(delivery: Mapping[str, object]) -> str:
    """The delivered-file cells both delivery print sheets share,
    in table order; a caller with a batch column puts it before.
    A file with no version number and one superseding nothing
    leave those cells empty, as recorded."""
    version_no = delivery["version_no"]
    supersedes_id = delivery["supersedes_id"]
    version_text = "" if version_no is None else f"v{version_no}"
    supersedes_text = "" if supersedes_id is None else f"#{supersedes_id}"
    return (
        f"<td>#{delivery['id']}</td>"
        f"<td>{version_text}</td>"
        f"<td>{esc(delivery['format'])}</td>"
        f'<td dir="auto">{esc(delivery["filename"])}</td>'
        f"<td>{delivery['delivered_count']}</td>"
        f"<td>{delivery['excluded_count']}</td>"
        f'<td dir="auto">{esc(delivery["note"])}</td>'
        f'<td dir="auto">{esc(delivery["created_by"])}</td>'
        f"<td>{esc(delivery['created_at'])}</td>"
        f"<td>{supersedes_text}</td>"
        f"<td><code>{esc(delivery['sha256'])}</code></td>"
    )


def median_files_per_version(
    version_nos: Iterable[int],
    delivery_version_nos: Iterable[int | None],
) -> Decimal | None:
    """Median files per delivery version: the middle per-version
    file count, or the mean of the two middle counts for an even
    number of versions (NIST/SEMATECH e-Handbook 1.3.5.1). Every
    recorded version counts once, including a version with a real
    0 files; files with no version number stay out. With no
    delivery version the median is undefined, never 0."""
    counts = dict.fromkeys(version_nos, 0)
    for version_no in delivery_version_nos:
        if version_no in counts:
            counts[version_no] += 1
    return median_decimal_counts(counts.values())


def median_files_per_version_text(
    version_nos: Iterable[int],
    delivery_version_nos: Iterable[int | None],
) -> str:
    median = median_files_per_version(version_nos, delivery_version_nos)
    return "undefined" if median is None else format(median, ".2f")


class DeliveryHistoryPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> DeliveryHistoryPrintStore: ...

    def delivery_history_print_page(self, batch_id: int) -> bytes | None:
        """Every frozen delivery version and file on one clean
        sheet: version, kind, status, reason, who and when, then
        each file with its counts and full SHA-256, no form."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        versions = self.store.list_delivery_versions(batch_id)
        deliveries = self.store.list_deliveries(batch_id)
        status_text = delivery_status_text(v["status"] for v in versions)
        version_rows = (
            "".join(
                "<tr>" + delivery_version_cells(version) + "</tr>"
                for version in versions
            )
            or '<tr><td colspan="6">No delivery versions yet.</td></tr>'
        )
        delivery_rows = (
            "".join(
                "<tr>" + delivery_file_cells(delivery) + "</tr>"
                for delivery in deliveries
            )
            or '<tr><td colspan="11">No deliveries yet.</td></tr>'
        )
        counts = f"Versions {len(versions)}"
        if status_text:
            counts += f" · {status_text}"
        body = (
            print_head(f"Printable delivery history — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/deliver">Back to
deliver</a>
<a href="/batch/{batch_id}/deliveries.csv">Download delivery
history as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable delivery history — {esc(batch["name"])}</h1>
<p>{counts}. Deliveries {len(deliveries)}. The same frozen register
as the Deliver screen, read now; printing it creates no delivery
and rewrites no file. Counts belong to each file and are
never added across formats, because the same tasks repeat in
every format. A superseded or withdrawn version stays named below as
recorded, beside the current one.</p>
<p>Median files per delivery version {
                median_files_per_version_text(
                    [v["version_no"] for v in versions],
                    [d["version_no"] for d in deliveries],
                )
            }
(the middle per-version file count, or the mean of the two
middle counts; every recorded version counts once, files with no
version number stay out, and with no delivery version it is
undefined, never 0; median definition: NIST/SEMATECH e-Handbook
1.3.5.1). No typical files per version is set.</p>
<h2>Delivery versions</h2>
<table><tr><th>Version</th><th>Kind</th><th>Status</th>
<th>Reason</th><th>By</th><th>When</th></tr>{version_rows}</table>
<h2>Deliveries</h2>
<table><tr><th>#</th><th>Version</th><th>Format</th><th>File</th>
<th>Delivered</th><th>Excluded</th><th>Note</th><th>By</th>
<th>When</th><th>Supersedes</th><th>SHA-256</th></tr>
{delivery_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def delivery_history_csv(self, batch_id: int) -> str | None:
        """One row per delivered file, with its version's kind and
        status, same rows as the sheet."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        versions = {
            version["version_no"]: version
            for version in self.store.list_delivery_versions(batch_id)
        }
        deliveries = self.store.list_deliveries(batch_id)
        median = median_files_per_version(
            versions, [d["version_no"] for d in deliveries]
        )
        median_cell = "" if median is None else format(median, ".2f")
        rows = []
        for delivery in deliveries:
            version = (
                versions.get(delivery["version_no"])
                if delivery["version_no"] is not None
                else None
            )
            rows.append(
                delivery_csv_row(
                    batch["name"],
                    delivery,
                    version["kind"] if version else "",
                    version["status"] if version else "",
                    version["reason"] if version else None,
                )
                + [median_cell]
            )
        return csv_text([*DELIVERY_CSV_HEADER, "median_files_per_version"], rows)
