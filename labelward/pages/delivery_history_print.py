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

from collections.abc import Iterable
from decimal import Decimal
from typing import TYPE_CHECKING, Protocol

from ..store_batches_types import BatchRow
from ..store_delivery_types import DeliveryRow, DeliveryVersionRow
from .common import csv_text, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import DELIVERY_CSV_HEADER, delivery_csv_row


class DeliveryHistoryPrintStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def list_deliveries(self, batch_id: int) -> list[DeliveryRow]: ...

    def list_delivery_versions(self, batch_id: int) -> list[DeliveryVersionRow]: ...


def _version_text(delivery: DeliveryRow) -> str:
    if delivery["version_no"] is None:
        return ""
    return f"v{delivery['version_no']}"


def _supersedes_text(delivery: DeliveryRow) -> str:
    if delivery["supersedes_id"] is None:
        return ""
    return f"#{delivery['supersedes_id']}"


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
    ordered = sorted(counts.values())
    if not ordered:
        return None
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return Decimal(ordered[middle])
    return (Decimal(ordered[middle - 1]) + Decimal(ordered[middle])) / 2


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
        statuses: dict[str, int] = {}
        for version in versions:
            statuses[version["status"]] = statuses.get(version["status"], 0) + 1
        status_text = " · ".join(
            f"{esc(status)} {count}" for status, count in sorted(statuses.items())
        )
        version_rows = (
            "".join(
                f"<tr><td>{version['version_no']}</td>"
                f"<td>{esc(version['kind'])}</td>"
                f"<td>{esc(version['status'])}</td>"
                f'<td dir="auto">{esc(version["reason"] or "")}</td>'
                f'<td dir="auto">{esc(version["created_by"] or "")}</td>'
                f"<td>{esc(version['created_at'])}</td></tr>"
                for version in versions
            )
            or '<tr><td colspan="6">No delivery versions yet.</td></tr>'
        )
        delivery_rows = (
            "".join(
                f"<tr><td>#{delivery['id']}</td>"
                f"<td>{_version_text(delivery)}</td>"
                f"<td>{esc(delivery['format'])}</td>"
                f'<td dir="auto">{esc(delivery["filename"])}</td>'
                f"<td>{delivery['delivered_count']}</td>"
                f"<td>{delivery['excluded_count']}</td>"
                f'<td dir="auto">{esc(delivery["note"] or "")}</td>'
                f'<td dir="auto">{esc(delivery["created_by"] or "")}</td>'
                f"<td>{esc(delivery['created_at'])}</td>"
                f"<td>{_supersedes_text(delivery)}</td>"
                f"<td><code>{esc(delivery['sha256'])}</code></td></tr>"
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
