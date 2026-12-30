"""Printable delivery register across batches and CSV.

Both read the same delivery_versions / deliveries rows across
batches, newest first, so the paper register cannot disagree with
each batch's Deliver screen; the per-batch delivery history sheet
covers one batch each, and no all-batch paper trace otherwise
exists for every frozen version and file handed out. Counts belong
to each file and are never added across formats, because the same
tasks repeat in every format. A superseded or withdrawn version
stays named as recorded.
"""

from collections import Counter
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_delivery_types import (
    AllDeliveryRow4046,
    AllDeliveryVersionRow4046,
)
from .common import csv_text, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import DELIVERY_CSV_HEADER, delivery_csv_row


def median_delivery_versions_per_batch(
    batch_counts: Sequence[tuple[str, int]],
) -> Fraction | None:
    """Median frozen delivery-version count per batch named in
    the register: each such batch weighted equally; the middle
    count, or the mean of the two middle counts for an even
    batch count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). A batch never
    delivered is not in the register and is not invented as a
    zero; with no delivery version at all the median is
    undefined, never 0. No typical version count is imposed."""
    counts = sorted(count for _, count in batch_counts)
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def _median_delivery_versions_per_batch_text(
    versions: Sequence[AllDeliveryVersionRow4046],
) -> str:
    median = median_delivery_versions_per_batch(
        list(Counter(v["batch_name"] for v in versions).items())
    )
    return "undefined" if median is None else f"{float(median):.2f}"


def median_all_delivery_versions_per_creator(
    creators: Sequence[str | None],
) -> Fraction | None:
    """Median frozen delivery-version count per named creator
    across batches in the register: each such creator weighted
    equally; the middle count, or the mean of the two middle
    counts for an even creator count (NIST/SEMATECH e-Handbook
    of Statistical Methods, 1.3.5.1 Measures of Location). A
    version with no recorded creator, or a blank one, stays
    outside the median with no creator invented for it; a
    creator with no version in the register is not invented as
    a zero; with no named creator at all the median is
    undefined, never 0. No typical version count is imposed."""
    counts = sorted(Counter(c.strip() for c in creators if c and c.strip()).values())
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_all_delivery_versions_per_creator_text(
    versions: Sequence[AllDeliveryVersionRow4046],
) -> str:
    median = median_all_delivery_versions_per_creator(
        [v["created_by"] for v in versions]
    )
    return "undefined" if median is None else f"{float(median):.2f}"


def _version_text4046(delivery: AllDeliveryRow4046) -> str:
    if delivery["version_no"] is None:
        return ""
    return f"v{delivery['version_no']}"


def _supersedes_text4046(delivery: AllDeliveryRow4046) -> str:
    if delivery["supersedes_id"] is None:
        return ""
    return f"#{delivery['supersedes_id']}"


class AllDeliveriesPrintStore4046(Protocol):
    def list_all_delivery_versions4046(
        self,
    ) -> list[AllDeliveryVersionRow4046]: ...

    def list_all_deliveries4046(self) -> list[AllDeliveryRow4046]: ...


class AllDeliveriesPrintPagesMixin4046:
    if TYPE_CHECKING:

        @property
        def store(self) -> AllDeliveriesPrintStore4046: ...

    def all_deliveries_print_page4046(self) -> bytes:
        """Every frozen delivery version and file across batches
        on one clean sheet: batch, version, kind, status, reason,
        who and when, then each file with its counts and full
        SHA-256, newest first, no form. Printing it creates no
        delivery and rewrites no file."""
        versions = self.store.list_all_delivery_versions4046()
        deliveries = self.store.list_all_deliveries4046()
        statuses: dict[str, int] = {}
        for version in versions:
            statuses[version["status"]] = statuses.get(version["status"], 0) + 1
        status_text = " · ".join(
            f"{esc(status)} {count}" for status, count in sorted(statuses.items())
        )
        version_rows = (
            "".join(
                f'<tr><td dir="auto">{esc(version["batch_name"])}</td>'
                f"<td>{version['version_no']}</td>"
                f"<td>{esc(version['kind'])}</td>"
                f"<td>{esc(version['status'])}</td>"
                f'<td dir="auto">{esc(version["reason"] or "")}</td>'
                f'<td dir="auto">{esc(version["created_by"] or "")}</td>'
                f"<td>{esc(version['created_at'])}</td></tr>"
                for version in versions
            )
            or '<tr><td colspan="7">No delivery versions yet.</td></tr>'
        )
        delivery_rows = (
            "".join(
                f'<tr><td dir="auto">{esc(delivery["batch_name"])}</td>'
                f"<td>#{delivery['id']}</td>"
                f"<td>{_version_text4046(delivery)}</td>"
                f"<td>{esc(delivery['format'])}</td>"
                f'<td dir="auto">{esc(delivery["filename"])}</td>'
                f"<td>{delivery['delivered_count']}</td>"
                f"<td>{delivery['excluded_count']}</td>"
                f'<td dir="auto">{esc(delivery["note"] or "")}</td>'
                f'<td dir="auto">{esc(delivery["created_by"] or "")}</td>'
                f"<td>{esc(delivery['created_at'])}</td>"
                f"<td>{_supersedes_text4046(delivery)}</td>"
                f"<td><code>{esc(delivery['sha256'])}</code></td></tr>"
                for delivery in deliveries
            )
            or '<tr><td colspan="12">No deliveries yet.</td></tr>'
        )
        counts = f"Versions {len(versions)}"
        if status_text:
            counts += f" · {status_text}"
        median_line = (
            "Median delivery versions per batch: "
            f"{_median_delivery_versions_per_batch_text(versions)}. "
            "Median delivery versions per creator: "
            f"{median_all_delivery_versions_per_creator_text(versions)}."
        )
        body = (
            print_head("Printable deliveries across batches", "64rem")
            + f"""<p class="no-print"><a href="/">Back to batches</a>
<a href="/all-deliveries.csv">Download deliveries across batches
as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable deliveries across batches</h1>
<p>{counts}. Deliveries {len(deliveries)}. {median_line}
The median is the middle frozen delivery-version count per batch
named in this register, each such batch weighted equally
(NIST/SEMATECH e-Handbook 1.3.5.1); a batch never delivered is
not invented as a zero, and no typical version count is imposed.
The creator median is the middle frozen delivery-version count
per named creator across batches, each such creator weighted
equally; a version with no recorded creator stays outside it
with no creator invented, and a creator with no version in this
register is not invented as a zero.
Every frozen delivery version and file handed out, newest first,
read now; printing it creates no delivery and rewrites no file.
Counts belong to each file and are never added across formats,
because the same tasks repeat in every format. A superseded or
withdrawn version stays named below as recorded, beside the
current one.</p>
<h2>Delivery versions</h2>
<table><tr><th>Batch</th><th>Version</th><th>Kind</th><th>Status</th>
<th>Reason</th><th>By</th><th>When</th></tr>{version_rows}</table>
<h2>Deliveries</h2>
<table><tr><th>Batch</th><th>#</th><th>Version</th><th>Format</th>
<th>File</th><th>Delivered</th><th>Excluded</th><th>Note</th>
<th>By</th><th>When</th><th>Supersedes</th><th>SHA-256</th></tr>
{delivery_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def all_deliveries_csv4046(self) -> str:
        """One row per delivered file across batches, with its
        version's kind and status, same rows as the sheet."""
        versions = self.store.list_all_delivery_versions4046()
        median_text = _median_delivery_versions_per_batch_text(versions)
        creator_median_text = median_all_delivery_versions_per_creator_text(versions)
        return csv_text(
            [
                *DELIVERY_CSV_HEADER,
                "median_delivery_versions_per_batch",
                "median_all_delivery_versions_per_creator",
            ],
            (
                delivery_csv_row(
                    delivery["batch_name"],
                    delivery,
                    delivery["version_kind"],
                    delivery["version_status"],
                    delivery["version_reason"],
                )
                + [median_text, creator_median_text]
                for delivery in self.store.list_all_deliveries4046()
            ),
        )
