"""Printable open handover items register and CSV.

Both read the same store.list_handovers rows (items included) as
the Shift handover screen, so the paper register cannot disagree
with the record. Only open standing items of standing handovers
are listed, each with its owner; done and withdrawn items and
withdrawn handovers are counted named outside the register.
"""

import csv
import io
from collections.abc import Sequence
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from ..store_common import _csv_cell
from ..store_handover import HandoverItemRow, HandoverRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


def median_open_items_per_owner(owners: Sequence[str]) -> Fraction | None:
    """Median open handover items per named owner: each named
    owner of a still-open item of a standing handover carries
    their open-item count, weighted equally; the middle count,
    or the mean of the two middle counts for an even owner count
    (NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
    Measures of Location). An item with no named owner stays
    outside rather than being invented as a named owner, and an
    owner with no open item is not invented as a zero. With no
    named owner at all the median is undefined, never 0. No
    typical open-item count is imposed."""
    per_owner: dict[str, int] = {}
    for owner in owners:
        name = owner.strip()
        if name:
            per_owner[name] = per_owner.get(name, 0) + 1
    counts = sorted(per_owner.values())
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_open_items_per_owner_text(owners: Sequence[str]) -> str:
    median = median_open_items_per_owner(owners)
    return "undefined" if median is None else f"{float(median):.2f}"


class HandoverOpenItemsPrintStore(Protocol):
    def list_handovers(self) -> list[HandoverRow]: ...


class HandoverOpenItemsPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> HandoverOpenItemsPrintStore: ...

    def _open_items(
        self,
    ) -> tuple[list[tuple[HandoverRow, HandoverItemRow]], dict[str, int]]:
        handovers = self.store.list_handovers()
        standing = [h for h in handovers if not h["withdrawn_at"]]
        open_rows = [
            (handover, item)
            for handover in standing
            for item in handover["items"]
            if not item["withdrawn_at"] and not item["done_by"]
        ]
        counts = {
            "standing": len(standing),
            "withdrawn_handovers": len(handovers) - len(standing),
            "done": sum(h["done_count"] for h in standing),
            "withdrawn_items": sum(
                1
                for handover in standing
                for item in handover["items"]
                if item["withdrawn_at"]
            ),
            "owners": len({item["owner"] for _, item in open_rows}),
        }
        return open_rows, counts

    def handover_open_items_print_page(self) -> bytes:
        """Every still-open handover item as a clean printed
        register: shift, handover, item and owner, no form."""
        open_rows, counts = self._open_items()
        median_text = median_open_items_per_owner_text(
            [item["owner"] for _, item in open_rows]
        )
        rows = (
            "".join(
                f'<tr><td dir="auto">{esc(handover["shift_label"])}</td>'
                f'<td dir="auto">{esc(handover["from_name"])} to '
                f"{esc(handover['to_name'])}</td>"
                f'<td dir="auto">{esc(item["item_text"])}'
                + (
                    f" (reopened: {esc(item['reopened_reason'])})"
                    if item["reopened_reason"]
                    else ""
                )
                + f'</td><td dir="auto">{esc(item["owner"])}</td>'
                f"<td>{esc(item['created_at'])}</td></tr>"
                for handover, item in open_rows
            )
            or '<tr><td colspan="5">No open handover items.</td></tr>'
        )
        body = (
            print_head("Printable open handover items", "56rem")
            + f"""<p class="no-print"><a href="/handover">Back to shift handover</a>
<a href="/handover/open-items.csv">Download open items as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable open handover items</h1>
<p>Open items {len(open_rows)}. Owners {counts["owners"]}.
Median open items per owner: {median_text}
(the middle open-item count per named owner of a still-open
item, each such owner weighted equally; done and withdrawn
items and withdrawn handovers stay outside, an owner with no
open item is not invented as a zero, and with no named owner
it is undefined; NIST/SEMATECH e-Handbook 1.3.5.1, no typical
open-item count imposed).
Standing handovers {counts["standing"]}. Done items {counts["done"]}.
Withdrawn items {counts["withdrawn_items"]} stay outside the
register. Withdrawn handovers {counts["withdrawn_handovers"]} stay
outside it too, named here, so nothing withdrawn reads as open.</p>
<table><tr><th>Shift</th><th>Handover</th><th>Item</th><th>Owner</th>
<th>Written</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def handover_open_items_csv(self) -> str:
        """The same register as CSV, one row per open item."""
        open_rows, _ = self._open_items()
        median = median_open_items_per_owner([item["owner"] for _, item in open_rows])
        median_text = "" if median is None else f"{float(median):.2f}"
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "shift",
                "from",
                "to",
                "item",
                "owner",
                "written_by",
                "written_at",
                "median_open_items_per_owner",
            ]
        )
        for handover, item in open_rows:
            writer.writerow(
                [
                    _csv_cell(handover["shift_label"]),
                    _csv_cell(handover["from_name"]),
                    _csv_cell(handover["to_name"]),
                    _csv_cell(item["item_text"]),
                    _csv_cell(item["owner"]),
                    _csv_cell(item["created_by"]),
                    item["created_at"],
                    median_text,
                ]
            )
        return out.getvalue()
