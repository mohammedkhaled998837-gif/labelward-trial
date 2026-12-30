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

from ..median_common import median_count_text, median_of_counts
from ..store_delivery_types import (
    AllDeliveryRow4046,
    AllDeliveryVersionRow4046,
)
from .common import csv_text, esc
from .delivery_history_print import (
    delivery_file_cells,
    delivery_status_text,
    delivery_version_cells,
)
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
    return median_of_counts((count for _, count in batch_counts))


def _median_delivery_versions_per_batch_text(
    versions: Sequence[AllDeliveryVersionRow4046],
) -> str:
    median = median_delivery_versions_per_batch(
        list(Counter(v["batch_name"] for v in versions).items())
    )
    return median_count_text(median)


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
    return median_of_counts(
        Counter(c.strip() for c in creators if c and c.strip()).values()
    )


def median_all_delivery_versions_per_creator_text(
    versions: Sequence[AllDeliveryVersionRow4046],
) -> str:
    median = median_all_delivery_versions_per_creator(
        [v["created_by"] for v in versions]
    )
    return median_count_text(median)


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
        status_text = delivery_status_text(v["status"] for v in versions)
        version_rows = (
            "".join(
                f'<tr><td dir="auto">{esc(version["batch_name"])}</td>'
                + delivery_version_cells(version)
                + "</tr>"
                for version in versions
            )
            or '<tr><td colspan="7">No delivery versions yet.</td></tr>'
        )
        delivery_rows = (
            "".join(
                f'<tr><td dir="auto">{esc(delivery["batch_name"])}</td>'
                + delivery_file_cells(delivery)
                + "</tr>"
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
