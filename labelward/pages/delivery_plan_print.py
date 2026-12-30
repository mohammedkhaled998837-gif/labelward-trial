"""Printable delivery plan sheet and CSV (Deliver screen plan).

Both read the same exporters.delivery_plan rows as the Deliver
screen, so the paper plan cannot disagree with the screen; the
printed delivery note covers frozen delivery versions, not this
plan before a delivery is created.
"""

import csv
import io
from collections import Counter
from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol

from .. import exporters
from ..store_batches_types import BatchRow
from ..store_common import _csv_cell
from ..store_quality_types import QualityReportRow
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head


def _share_percent(part: int, imported: int) -> Decimal | None:
    """A part of the imported tasks as a percent, two decimals
    half-up; undefined when nothing was imported, never 0."""
    if imported == 0:
        return None
    return (Decimal(part) * 100 / Decimal(imported)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def deliverable_percent(deliverable: int, imported: int) -> Decimal | None:
    """Deliverable tasks as a percent of imported tasks, two
    decimals half-up; undefined when nothing was imported,
    never 0. No deliverable-share target is invented: delivery
    still needs every blocked task finished or explicitly
    excluded."""
    return _share_percent(deliverable, imported)


def deliverable_share_text(deliverable: int, imported: int) -> str:
    """The share as printed beside the plan counts."""
    share = deliverable_percent(deliverable, imported)
    return "undefined" if share is None else f"{share}%"


def blocked_percent(blocked: int, imported: int) -> Decimal | None:
    """Blocked tasks as a percent of imported tasks, two
    decimals half-up; undefined when nothing was imported,
    never 0. Excluded tasks are not blocked: they were set
    aside explicitly, so they stay outside the numerator. No
    blocked-share target is invented."""
    return _share_percent(blocked, imported)


def blocked_share_text(blocked: int, imported: int) -> str:
    """The blocked share as printed beside the plan counts."""
    share = blocked_percent(blocked, imported)
    return "undefined" if share is None else f"{share}%"


def median_blocked_per_reason(reasons: Iterable[str]) -> Fraction | None:
    """Median blocked task count per recorded blocked reason in
    the plan: each recorded reason weighted equally; the middle
    count, or the mean of the two middle counts for an even
    reason count (NIST/SEMATECH e-Handbook of Statistical
    Methods, 1.3.5.1 Measures of Location). Deliverable and
    excluded tasks carry no blocked reason and stay outside; a
    reason with no blocked task is not invented as a zero; with
    no blocked task at all the median is undefined, never 0. No
    typical blocked count is invented."""
    counts = sorted(
        Counter(reason.strip() for reason in reasons if reason.strip()).values()
    )
    if not counts:
        return None
    middle = len(counts) // 2
    if len(counts) % 2:
        return Fraction(counts[middle])
    return Fraction(counts[middle - 1] + counts[middle], 2)


def median_blocked_per_reason_text(reasons: Iterable[str]) -> str:
    """The median as the screen, sheet and CSV show it."""
    median = median_blocked_per_reason(reasons)
    return "undefined" if median is None else f"{float(median):.2f}"


class DeliveryPlanPrintStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def quality(self, batch_id: int) -> QualityReportRow: ...


class DeliveryPlanPrintPagesMixin:
    if TYPE_CHECKING:

        @property
        def store(self) -> DeliveryPlanPrintStore: ...

    def _delivery_plan_rows(
        self, batch_id: int
    ) -> tuple[BatchRow, QualityReportRow, list[tuple[str, str, str]]] | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        quality, deliverable, blocked = exporters.delivery_plan(self.store, batch_id)
        rows: list[tuple[int, str, str, str]] = []
        for state in deliverable:
            final = state["final"]
            assert final is not None
            label = final["label"] or "box set"
            rows.append(
                (
                    state["item"]["id"],
                    state["item"]["external_id"],
                    "deliverable",
                    f"final {label} ({final['provenance']})",
                )
            )
        for state, reason in blocked:
            rows.append(
                (
                    state["item"]["id"],
                    state["item"]["external_id"],
                    "excluded" if reason.startswith("excluded:") else "blocked",
                    reason,
                )
            )
        rows.sort(key=lambda row: row[0])
        return (
            batch,
            quality,
            [(task, state, detail) for _, task, state, detail in rows],
        )

    def delivery_plan_print_page(self, batch_id: int) -> bytes | None:
        """The Deliver screen's plan as a clean printed sheet:
        counts, one row per task, no form."""
        plan = self._delivery_plan_rows(batch_id)
        if plan is None:
            return None
        batch, quality, rows = plan
        counts = {"deliverable": 0, "blocked": 0, "excluded": 0}
        for _, state, _ in rows:
            counts[state] += 1
        detection = batch["task_type"] == "detection"
        final_counts = (
            (quality.get("final_box_provenance") or {})
            if detection
            else quality["final_counts"]
        )
        median_text = median_blocked_per_reason_text(
            detail for _, state, detail in rows if state == "blocked"
        )
        counts_text = (
            f"Imported {quality['items_total']} = deliverable "
            f"{counts['deliverable']} + blocked {counts['blocked']} "
            f"+ excluded {counts['excluded']}. "
            f"Deliverable share: "
            f"{deliverable_share_text(counts['deliverable'], quality['items_total'])} "
            f"(deliverable over imported, two decimals half-up; "
            f"with nothing imported it is undefined, never 0, and "
            f"no deliverable-share target is set). "
            f"Blocked share: "
            f"{blocked_share_text(counts['blocked'], quality['items_total'])} "
            f"(blocked over imported, excluded tasks outside the "
            f"numerator, two decimals half-up; with nothing "
            f"imported it is undefined, never 0, and no "
            f"blocked-share target is set). "
            f"Median blocked tasks per reason: {median_text} "
            f"(the middle blocked count per recorded reason, or the "
            f"mean of the two middle counts; each recorded reason "
            f"weighted equally, deliverable and excluded tasks "
            f"outside, and with no blocked task it is undefined, "
            f"never 0; median definition: NIST/SEMATECH e-Handbook "
            f"1.3.5.1). No typical blocked count is set."
        )
        table_rows = (
            "".join(
                f"<tr><td>{esc(task)}</td><td>{esc(state)}</td>"
                f'<td dir="auto">{esc(detail)}</td></tr>'
                for task, state, detail in rows
            )
            or '<tr><td colspan="3">No tasks yet.</td></tr>'
        )
        body = (
            print_head(f"Printable delivery plan — {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{
                batch_id
            }/deliver">Back to Deliver</a>
<a href="/batch/{batch_id}/deliver.csv">Download delivery plan as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable delivery plan — {esc(batch["name"])}</h1>
<p>{counts_text}
{"Final box sets" if detection else "Final labels"}: agreed {
                final_counts.get("agreed", 0)
            }, adjudicated {final_counts.get("adjudicated", 0)},
single-labeled {final_counts.get("single-labeled", 0)}.
Open rework {len(quality["open_rework"])}. The same plan as the
Deliver screen, read now; printing it creates no delivery.</p>
<table><tr><th>Task</th><th>State</th><th>Detail</th></tr>{table_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()

    def delivery_plan_csv(self, batch_id: int) -> str | None:
        """One row per task, same rows as the sheet."""
        plan = self._delivery_plan_rows(batch_id)
        if plan is None:
            return None
        batch, quality, rows = plan
        deliverable = sum(1 for _, state, _ in rows if state == "deliverable")
        blocked = sum(1 for _, state, _ in rows if state == "blocked")
        share = deliverable_percent(deliverable, quality["items_total"])
        blocked_share = blocked_percent(blocked, quality["items_total"])
        median_text = median_blocked_per_reason_text(
            detail for _, state, detail in rows if state == "blocked"
        )
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "batch",
                "task",
                "state",
                "detail",
                "deliverable_percent",
                "blocked_percent",
                "median_blocked_per_reason",
            ]
        )
        for task, state, detail in rows:
            writer.writerow(
                [
                    _csv_cell(batch["name"]),
                    _csv_cell(task),
                    _csv_cell(state),
                    _csv_cell(detail),
                    "" if share is None else format(share, ".2f"),
                    "" if blocked_share is None else format(blocked_share, ".2f"),
                    median_text,
                ]
            )
        return out.getvalue()
