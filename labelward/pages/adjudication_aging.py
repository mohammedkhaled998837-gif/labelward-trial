"""Disagreement aging screen: oldest unadjudicated first."""

from typing import TYPE_CHECKING, Protocol

from ..adjudication_aging import AgingReport
from ..store_batches_types import BatchRow
from ..store_common import StoreError
from .common import PagesShellContract, esc


class AgingStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def adjudication_aging(
        self,
        batch_id: int,
        as_of_text: str | None = None,
        max_wait_text: str | None = None,
    ) -> AgingReport: ...


def _fmt(value: float | int | None) -> str:
    return "undefined" if value is None else f"{value:g}"


class AdjudicationAgingPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> AgingStore: ...

    def adjudication_aging_page(
        self,
        batch_id: int,
        as_of_text: str | None = None,
        max_wait_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        intro = f"""
        <p><a href="/batch/{batch_id}/disagreements">Back to agreement</a></p>
        <p>Disagreement aging: how long each disagreement blocking
        delivery has waited unadjudicated, oldest first. A
        disagreement is known from the latest current answer that
        made the answers differ; its age is whole days from that
        date to the as-of date you enter. There is no default
        as-of and no sourced deadline band, so no age is called
        late here — you read the ages and judge. If you enter
        your own maximum wait in whole days (nothing is
        preselected), each row is named within or over that
        maximum, with its days over and the share within;
        future-dated rows stay out of that share. A disagreement
        dated after your as-of is future-dated and named, never
        clamped to zero.</p>
        <form method="get" action="/batch/{batch_id}/adjudication-aging">
        <label>As-of date (YYYY-MM-DD)
        <input name="as_of" value="{esc(as_of_text or "")}"></label>
        <label>Your maximum wait (whole days, optional)
        <input name="max_wait_days" value="{esc(max_wait_text or "")}"></label>
        <button type="submit">Age the queue</button></form>
        """
        try:
            report = self.store.adjudication_aging(batch_id, as_of_text, max_wait_text)
        except StoreError as exc:
            return self.page(
                f"Disagreement aging — {batch['name']}",
                intro + f"<p>Refused: {esc(str(exc))}</p>",
                message,
                error,
            )
        summary = (
            f"<p>{report['blocking_count']} disagreement(s) blocking delivery.</p>"
        )
        if report["as_of"] is None:
            body = (
                intro + summary + "<p>Enter an as-of date to age them; there is no "
                "default, and nothing is aged or exported until "
                "you do.</p>"
            )
            return self.page(
                f"Disagreement aging — {batch['name']}", body, message, error
            )
        csv_href = (
            f"/batch/{batch_id}/adjudication-aging.csv?as_of={esc(report['as_of'])}"
        )
        print_href = (
            f"/batch/{batch_id}/adjudication-aging/print?as_of={esc(report['as_of'])}"
        )
        all_csv_href = f"/all-adjudication-aging.csv?as_of={esc(report['as_of'])}"
        all_print_href = f"/all-adjudication-aging/print?as_of={esc(report['as_of'])}"
        if report["max_wait_days"] is not None:
            csv_href += f"&max_wait_days={report['max_wait_days']}"
            print_href += f"&max_wait_days={report['max_wait_days']}"
            all_csv_href += f"&max_wait_days={report['max_wait_days']}"
            all_print_href += f"&max_wait_days={report['max_wait_days']}"
        percent = report["percent_within"]
        percent_text = "undefined" if percent is None else f"{percent:.2f}%"
        maximum_text = (
            "no maximum entered, so no row is called within or over"
            if report["max_wait_days"] is None
            else f"your maximum wait {report['max_wait_days']} day(s): "
            f"{report['within_count']} within, {report['over_count']} over, "
            f"share within {percent_text}"
        )
        rows = "".join(
            f"<tr><td>{row['rank']}</td>"
            f'<td><a href="/item/{row["item_id"]}">'
            f"{esc(row['external_id'])}</a></td>"
            f"<td>{esc(row['disagreement_since'])}</td>"
            f"<td>{row['age_days']}</td>"
            f"<td>{esc(row['verdict'])}</td>"
            f"<td>{row['days_over']}</td>"
            f"<td>{esc(row['label_pair'])}</td>"
            f"<td>{esc(row['answers'])}</td>"
            f"<td>{esc(row['content'])}</td></tr>"
            for row in report["rows"]
        )
        body = (
            intro
            + summary
            + f"""
        <p>Aged at as-of {esc(report["as_of"])}: oldest age
        {_fmt(report["oldest_age_days"])} day(s), median age
        {_fmt(report["median_age_days"])} day(s), mean age
        {_fmt(report["mean_age_days"])} day(s), first quartile age
        {_fmt(report["age_q1_days"])} day(s), third quartile age
        {_fmt(report["age_q3_days"])} day(s), interquartile range
        {_fmt(report["age_iqr_days"])} day(s) (inclusive type-7
        quartiles, Hyndman &amp; Fan 1996), median absolute
        deviation {_fmt(report["age_mad_days"])} day(s)
        (Rousseeuw &amp; Croux 1993), age range
        {_fmt(report["age_range_days"])} day(s) (oldest minus
        youngest signed age);
        {report["future_dated"]} future-dated (known after the
        as-of); {maximum_text}. <a href="{csv_href}">Download
        as CSV</a> (one row per blocking disagreement, oldest
        first, as-of on every row). <a href="{print_href}">Printable
        adjudication queue</a> (the same aged queue on a clean
        sheet for paper or PDF). <a href="{all_print_href}">Printable
        adjudication aging across batches</a> · <a
        href="{all_csv_href}">Adjudication aging across batches
        (CSV)</a> (every batch's aged queue on one sheet at the
        same as-of and maximum).</p>
        <table><tr><th>Rank</th><th>Task</th><th>Known since</th>
        <th>Age (days)</th><th>Against your maximum</th>
        <th>Days over</th><th>Labels</th><th>Answers</th>
        <th>Content</th></tr>{rows}</table>
        """
        )
        return self.page(f"Disagreement aging — {batch['name']}", body, message, error)

    def adjudication_aging_print_page(
        self,
        batch_id: int,
        as_of_text: str | None = None,
        max_wait_text: str | None = None,
    ) -> bytes | None:
        """The aged queue as a clean sheet; same report as screen/CSV.

        Refuses without an as-of date, like the CSV export: there
        is no default as-of, so nothing is aged or printed until
        the lead enters one.
        """
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.adjudication_aging(batch_id, as_of_text, max_wait_text)
        if report["as_of"] is None:
            raise StoreError(
                "enter an as-of date first (?as_of=YYYY-MM-DD); "
                "nothing was aged or printed"
            )
        percent = report["percent_within"]
        percent_text = "undefined" if percent is None else f"{percent:.2f}%"
        maximum_text = (
            "no maximum entered, so no row is called within or over; "
            f"share within {percent_text}"
            if report["max_wait_days"] is None
            else f"your maximum wait {report['max_wait_days']} day(s): "
            f"{report['within_count']} within, {report['over_count']} over, "
            f"share within {percent_text}"
        )
        rows = "".join(
            f"<tr><td>{row['rank']}</td>"
            f"<td>{esc(row['external_id'])}</td>"
            f"<td>{esc(row['disagreement_since'])}</td>"
            f"<td>{row['age_days']}</td>"
            f"<td>{esc(row['verdict'])}</td>"
            f"<td>{row['days_over']}</td>"
            f"<td>{esc(row['label_pair'])}</td>"
            f"<td>{esc(row['answers'])}</td>"
            f"<td>{esc(row['content'])}</td></tr>"
            for row in report["rows"]
        )
        if not rows:
            rows = (
                '<tr><td colspan="9">No disagreement is blocking '
                "delivery in this batch.</td></tr>"
            )
        csv_href = (
            f"/batch/{batch_id}/adjudication-aging.csv?as_of={esc(report['as_of'])}"
        )
        if report["max_wait_days"] is not None:
            csv_href += f"&max_wait_days={report['max_wait_days']}"
        body = f"""
        <style>@media print{{nav,.noprint{{display:none}}}}</style>
        <p class="noprint"><a href="/batch/{batch_id}/adjudication-aging">
        Back to disagreement aging</a> ·
        <a href="{csv_href}">Download as CSV</a></p>
        <p>Printable adjudication queue for batch
        {esc(batch["name"])}, aged at as-of {esc(report["as_of"])}:
        {report["blocking_count"]} disagreement(s) blocking
        delivery, oldest first. Oldest age
        {_fmt(report["oldest_age_days"])} day(s), median age
        {_fmt(report["median_age_days"])} day(s), mean age
        {_fmt(report["mean_age_days"])} day(s), first quartile age
        {_fmt(report["age_q1_days"])} day(s), third quartile age
        {_fmt(report["age_q3_days"])} day(s), interquartile range
        {_fmt(report["age_iqr_days"])} day(s) (inclusive type-7
        quartiles, Hyndman &amp; Fan 1996), median absolute
        deviation {_fmt(report["age_mad_days"])} day(s)
        (Rousseeuw &amp; Croux 1993), age range
        {_fmt(report["age_range_days"])} day(s) (oldest minus
        youngest signed age);
        {report["future_dated"]} future-dated (known after the
        as-of, named and out of the share); {maximum_text}.
        Ages are whole days from when the disagreement became
        known; no age is called late here.</p>
        <table><tr><th>Rank</th><th>Task</th><th>Known since</th>
        <th>Age (days)</th><th>Against your maximum</th>
        <th>Days over</th><th>Labels</th><th>Answers</th>
        <th>Content</th></tr>{rows}</table>
        <p>Prepared by: ______________________ Date: ____________</p>
        <p>Reviewed by: ______________________ Date: ____________</p>
        """
        return self.page(f"Printable adjudication queue — {batch['name']}", body)
