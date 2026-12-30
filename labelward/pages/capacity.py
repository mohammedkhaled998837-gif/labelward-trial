"""Batch completion forecast screen: remaining work per labeler
against daily rates the QA lead declares. Nothing is assumed."""

from typing import TYPE_CHECKING, Protocol
from urllib.parse import urlencode

from ..store_batches_types import BatchRow
from ..store_capacity import CapacityForecast, CapacityRemaining
from ..store_common import StoreError
from .all_remaining_work_print import (
    median_all_remaining_per_labeler_text,
    median_remaining_per_batch_text,
)
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_print_note


class CapacityStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def list_batches(self) -> list[BatchRow]: ...

    def capacity_remaining(self, batch_id: int) -> CapacityRemaining: ...

    def capacity_forecast(
        self, batch_id: int, start_text: str, rates: dict[int, str]
    ) -> CapacityForecast: ...


class CapacityPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> CapacityStore: ...

    def capacity_page(
        self,
        batch_id: int,
        start_text: str | None = None,
        rates: dict[int, str] | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        remaining = self.store.capacity_remaining(batch_id)
        batch_remaining: list[int] = []
        labeler_totals: dict[int, int] = {}
        for other in self.store.list_batches():
            report = self.store.capacity_remaining(other["id"])
            batch_remaining.append(report["total_remaining"])
            for row in report["rows"]:
                labeler_totals[row["labeler_id"]] = (
                    labeler_totals.get(row["labeler_id"], 0) + row["remaining"]
                )
        median_batch_text = median_remaining_per_batch_text(batch_remaining)
        median_labeler_text = median_all_remaining_per_labeler_text(labeler_totals)
        rates = rates or {}
        rate_inputs = "".join(
            f"<p>{esc(r['labeler_name'])} left the team with "
            f"{r['remaining']} remaining task(s) ({r['pending']} pending, "
            f"{r['rework']} rework); reassign that work or record the "
            "labeler active again before forecasting.</p>"
            if r["labeler_status"] == "left"
            else f"<p><label>Daily rate for {esc(r['labeler_name'])} "
            f"({r['remaining']} remaining: {r['pending']} pending, "
            f"{r['rework']} rework) "
            f'<input name="rate_{r["labeler_id"]}" '
            f'value="{esc(rates.get(r["labeler_id"], ""))}" '
            "required></label> tasks/day</p>"
            for r in remaining["rows"]
        )
        forecast_html = ""
        if start_text is not None:
            try:
                forecast = self.store.capacity_forecast(batch_id, start_text, rates)
            except StoreError as exc:
                error = str(exc)
            else:
                rows = "".join(
                    f"<tr><td>{esc(r['labeler_name'])}</td>"
                    f"<td>{r['pending']}</td><td>{r['rework']}</td>"
                    f"<td>{r['remaining']}</td><td>{esc(r['rate'])}</td>"
                    f"<td>{r['days']}</td><td>{esc(r['finish'])}</td></tr>"
                    for r in forecast["rows"]
                )
                query = urlencode(
                    {"start": forecast["start"]}
                    | {f"rate_{r['labeler_id']}": r["rate"] for r in forecast["rows"]}
                )
                finish = forecast["finish"]
                bottleneck = esc(", ".join(forecast["bottleneck"]))
                median_days = forecast["median_days"]
                median_text = (
                    "undefined" if median_days is None else format(median_days, "f")
                )
                median_remaining = forecast["median_remaining"]
                median_remaining_text = (
                    "undefined"
                    if median_remaining is None
                    else format(median_remaining, "f")
                )
                forecast_html = f"""
                <h2>Forecast</h2>
                <p>Total remaining assigned tasks:
                {forecast["total_remaining"]}.
                Median remaining per labeler: {median_remaining_text}
                (the middle remaining-task count over the labelers
                with remaining work, or the mean of the two middle
                counts, with every such labeler weighted equally;
                undefined when no assigned work remains, and no
                typical remaining count is set).
                Median labeler days: {median_text} (the middle
                forecast days value, or the mean of the two middle
                values, with every labeler weighted equally;
                undefined when no assigned work remains). {
                    f"Finish determined by: {bottleneck}. " if bottleneck else ""
                }{
                    f"Batch finish: <strong>{esc(finish)}</strong> "
                    f"({forecast['days']} calendar day(s) from "
                    f"{esc(forecast['start'])})."
                    if finish
                    else "No assigned work remains, so there is "
                    "no finish date to forecast."
                }</p>
                <table><tr><th>Labeler</th><th>Pending</th>
                <th>Rework</th><th>Remaining</th><th>Daily rate</th>
                <th>Days</th><th>Finish</th></tr>{rows}</table>
                <p><a href="/batch/{batch_id}/capacity.csv?{esc(query)}">
                Export forecast CSV</a>, or open the
                <a href="/batch/{batch_id}/capacity/print?{esc(query)}">
                Printable completion forecast sheet</a>.</p>
                """
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch
        {esc(batch["name"])}</a></p>
        <p>When will this batch finish? Enter a start date and a
        daily rate (tasks per day) for every labeler with remaining
        work. The program assumes no rate and no start date, and
        counts calendar days: weekends and holidays are yours to
        allow for in the rates you declare. Gold and excluded tasks
        are not remaining work.</p>
        <p><a href="/remaining-work/print">Printable remaining work
        across batches</a> ·
        <a href="/remaining-work.csv">Remaining work (CSV)</a></p>
        <p>Median remaining per batch: {median_batch_text}
        (the middle assigned pending + rework count per batch
        across all batches, each batch weighted equally and counted
        once; unassigned tasks and open disagreements stay
        separate; NIST/SEMATECH e-Handbook 1.3.5.1, no typical
        remaining count imposed).
        Median remaining across batches per labeler: {median_labeler_text}
        (the middle
        total assigned pending + rework count per labeler with
        remaining work in any batch, each such labeler weighted
        equally; a labeler with no remaining work anywhere is
        not invented as a zero, and with no such labeler it is
        undefined).</p>
        <p>Not covered by labeler rates:
        {remaining["unassigned"]} unassigned task(s) and
        {remaining["open_disagreements"]} open disagreement(s)
        awaiting adjudication.</p>
        <form method="get" action="/batch/{batch_id}/capacity">
          <p><label>Start date
          <input name="start" type="date"
          value="{esc(start_text or "")}" required></label></p>
          {rate_inputs or "<p>No assigned work remains.</p>"}
          <p><button type="submit">Forecast</button></p>
        </form>
        {forecast_html}
        """
        return self.page(f"Completion forecast — {batch['name']}", body, message, error)

    def capacity_print_page(
        self,
        batch_id: int,
        start_text: str | None = None,
        rates: dict[int, str] | None = None,
    ) -> bytes | None:
        """The completion forecast as a clean printed sheet: the same
        forecast as the screen and CSV, no form or navigation. No
        start date or rate is invented: without them it refuses by
        name, like the CSV. An archived batch prints named archived,
        and no finish date is invented when no work remains."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        if start_text is None or not start_text.strip():
            raise StoreError(
                "choose a start date (?start=...) and a daily rate "
                "per labeler first; there is no default"
            )
        forecast = self.store.capacity_forecast(batch_id, start_text, rates or {})
        entry_rows = "".join(
            f"<tr><td>{esc(r['labeler_name'])}</td>"
            f"<td>{r['pending']}</td><td>{r['rework']}</td>"
            f"<td>{r['remaining']}</td><td>{esc(r['rate'])}</td>"
            f"<td>{r['days']}</td><td>{esc(r['finish'])}</td></tr>"
            for r in forecast["rows"]
        )
        if not entry_rows:
            entry_rows = '<tr><td colspan="7">No assigned work remains.</td></tr>'
        archived = archived_print_note(batch["archived_at"])
        finish = forecast["finish"]
        bottleneck = esc(", ".join(forecast["bottleneck"]))
        median_days = forecast["median_days"]
        median_text = "undefined" if median_days is None else format(median_days, "f")
        median_remaining = forecast["median_remaining"]
        median_remaining_text = (
            "undefined" if median_remaining is None else format(median_remaining, "f")
        )
        finish_text = (
            f"Batch finish: <strong>{esc(finish)}</strong> "
            f"({forecast['days']} calendar day(s) from "
            f"{esc(forecast['start'])}). "
            f"Finish determined by: {bottleneck}."
            if finish
            else "No assigned work remains, so there is no finish date to forecast."
        )
        query = urlencode(
            {"start": forecast["start"]}
            | {f"rate_{r['labeler_id']}": r["rate"] for r in forecast["rows"]}
        )
        body = (
            print_head(f"Completion forecast sheet: {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/capacity?{esc(query)}">
Back to completion forecast</a>
<a href="/batch/{batch_id}/capacity.csv?{esc(query)}">
Export forecast CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Completion forecast sheet</h1>
<p>Batch {esc(batch["name"])}.{archived} Start date
{esc(forecast["start"])}.
Total remaining assigned tasks: {forecast["total_remaining"]}.
Median remaining per labeler: {median_remaining_text} (the middle
remaining-task count over the labelers with remaining work, or
the mean of the two middle counts, with every such labeler
weighted equally; undefined when no assigned work remains, and
no typical remaining count is set).
Median labeler days: {median_text} (the middle forecast days
value, or the mean of the two middle values, with every labeler
weighted equally; undefined when no assigned work remains).
{finish_text} Days are calendar
days, ceil(remaining / rate) per labeler from the daily rates the
leader declared; the program assumes no rate and no start date,
and weekends and holidays are the leader's to allow for in the
declared rates. Gold and excluded tasks are not remaining work.
Not covered by labeler rates:
{forecast["unassigned"]} unassigned task(s) and
{forecast["open_disagreements"]} open disagreement(s) awaiting
adjudication.</p>
<table><tr><th>Labeler</th><th>Pending</th><th>Rework</th>
<th>Remaining</th><th>Daily rate</th><th>Days</th>
<th>Finish</th></tr>{entry_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
