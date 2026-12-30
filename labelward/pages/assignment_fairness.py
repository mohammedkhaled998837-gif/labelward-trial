"""Assignment fairness screen: load per labeler vs entered targets."""

from decimal import Decimal
from typing import TYPE_CHECKING, Protocol
from urllib.parse import urlencode

from ..assignment_fairness import FairnessReport
from ..store_batches_types import BatchRow
from ..store_common import StoreError
from .common import PagesShellContract, esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_print_note


class FairnessStore(Protocol):
    """The store surface the fairness page uses."""

    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def assignment_fairness(
        self, batch_id: int, targets_text: str | None = None
    ) -> FairnessReport: ...


class AssignmentFairnessPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> FairnessStore: ...

    def assignment_fairness_page(
        self,
        batch_id: int,
        targets_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report: FairnessReport | None = None
        refusal = ""
        try:
            report = self.store.assignment_fairness(batch_id, targets_text)
        except StoreError as exc:
            refusal = f"<p>Refused: {esc(str(exc))}</p>"
            report = self.store.assignment_fairness(batch_id)

        def cell(value: Decimal | None, spec: str) -> str:
            return "" if value is None else format(value, spec)

        rows = (
            "".join(
                f"<tr><td>{esc(row['labeler'])}</td>"
                f"<td>{row['assigned']}</td>"
                f"<td>{cell(row['actual_share_percent'], '.4f')}"
                f"{'%' if row['actual_share_percent'] is not None else 'undefined'}"
                "</td>"
                f"<td>{cell(row['target_percent'], 'f')}"
                f"{'%' if row['target_percent'] is not None else ''}</td>"
                f"<td>{cell(row['expected_count'], '.4f')}</td>"
                f"<td>{cell(row['delta_count'], '+.4f')}</td>"
                f"<td>{cell(row['delta_percent_points'], '+.4f')}</td></tr>"
                for row in report["rows"]
            )
            or '<tr><td colspan="7">No standing assignments yet.</td></tr>'
        )
        download = ""
        if report["targets_entered"]:
            query = urlencode({"targets": targets_text or ""})
            download = (
                f'<p><a href="/batch/{batch_id}/assignment-fairness.csv?{query}">'
                "Download this comparison as CSV</a>, or open the "
                f'<a href="/batch/{batch_id}/assignment-fairness/print?{query}">'
                "Printable assignment fairness sheet</a>.</p>"
            )
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>Standing assignments in this batch: {report["standing_total"]}
        (pending, submitted, and rework; {report["cancelled_assignments"]}
        cancelled assignment(s) named beside the total, never counted
        as load; gold and excluded tasks never enter). Each labeler's
        actual share is compared only with target shares
        <strong>you</strong> enter, one <code>labeler=percent</code>
        line per labeler, summing to 100. There is no default target
        and no sourced fair share, so nothing is compared or exported
        before you enter yours. A labeler with assignments but no
        target line and a targeted labeler with no assignments both
        stay in the table.</p>
        <form method="get" action="/batch/{batch_id}/assignment-fairness">
        <label>Target shares (percent)
        <textarea name="targets" rows="4" cols="30">
        {esc(targets_text or "")}</textarea></label>
        <button type="submit">Compare</button></form>
        {refusal}
        {download}
        <p>Herfindahl concentration: {
            cell(report["herfindahl"], ".4f")
            if report["herfindahl"] is not None
            else "undefined"
        }
        (sum of squared actual shares as fractions, 0 to 1, as in the
        Herfindahl-Hirschman index,
        https://www.justice.gov/atr/herfindahl-hirschman-index;
        effective labelers {
            format(Decimal(1) / report["herfindahl"], ".4f")
            if report["herfindahl"]
            else "undefined"
        };
        undefined, never 0, without standing assignments; no
        concentration band is imposed).</p>
        <p>Gini coefficient: {
            cell(report["gini"], ".4f") if report["gini"] is not None else "undefined"
        }
        (average pairwise absolute difference of the standing counts
        over the rows shown, normalized by twice the mean, as the
        World Bank defines the Gini index,
        https://databank.worldbank.org/metadataglossary/world-development-indicators/series/SI.POV.GINI;
        0 is perfect equality; undefined, never 0, without standing
        assignments; no fair/unfair band is imposed).</p>
        <p>Theil T: {
            cell(report["theil_t"], ".4f")
            if report["theil_t"] is not None
            else "undefined"
        }
        (sum over the rows shown of share times ln(rows times share),
        shares as fractions, after Theil (1967), Economics and
        Information Theory, https://en.wikipedia.org/wiki/Theil_index;
        0 is perfect equality and one labeler carrying all gives
        ln(rows); undefined, never 0, without standing assignments;
        no fair/unfair band is imposed).</p>
        <p>Theil L (mean log deviation): {
            cell(report["theil_l"], ".4f")
            if report["theil_l"] is not None
            else "undefined"
        }
        (mean over the rows shown of ln(mean count divided by
        count), the second Theil measure beside Theil T, after
        Theil (1967), Economics and Information Theory,
        https://en.wikipedia.org/wiki/Theil_index; 0 is perfect
        equality; a zero-count row makes it undefined, never a
        large invented number; undefined, never 0, without
        standing assignments; no fair/unfair band is imposed).</p>
        <p>Hoover index: {
            cell(report["hoover_index"], ".4f")
            if report["hoover_index"] is not None
            else "undefined"
        }
        (half the sum over the rows shown of the absolute gap
        between the actual share and the equal share 1/rows, so the
        share of assignments that would have to move for equal
        load, after Hoover (1936), The measurement of industrial
        localization, https://en.wikipedia.org/wiki/Hoover_index;
        0 is perfect equality; undefined, never 0, without standing
        assignments; no fair/unfair band is imposed).</p>
        <p>Coefficient of variation: {
            cell(report["coefficient_of_variation"], ".4f")
            if report["coefficient_of_variation"] is not None
            else "undefined"
        }
        (population standard deviation of the standing counts over
        the rows shown divided by their mean, the relative spread
        of Pearson (1896), Philosophical Transactions of the Royal
        Society A 187, 253-318,
        https://en.wikipedia.org/wiki/Coefficient_of_variation;
        0 is perfect equality; undefined, never 0, without standing
        assignments; no fair/unfair band is imposed).</p>
        <p>Atkinson index (epsilon = 1): {
            cell(report["atkinson_index"], ".4f")
            if report["atkinson_index"] is not None
            else "undefined"
        }
        (1 minus the geometric mean of the standing counts over
        the rows shown divided by their arithmetic mean, the
        equally distributed equivalent at inequality aversion
        epsilon = 1, after Atkinson (1970), On the measurement
        of inequality, Journal of Economic Theory 2, 244-263,
        https://en.wikipedia.org/wiki/Atkinson_index; 0 is
        perfect equality and a zero-count row makes it exactly
        1; undefined, never 0, without standing assignments; no
        fair/unfair band is imposed).</p>
        <p>Jain's fairness index: {
            cell(report["jain_fairness_index"], ".4f")
            if report["jain_fairness_index"] is not None
            else "undefined"
        }
        ((sum of the standing counts over the rows shown) squared
        divided by rows times the sum of squared counts, after
        Jain, Chiu &amp; Hawe (1984), A Quantitative Measure of
        Fairness and Discrimination for Resource Allocation in
        Shared Computer Systems, DEC-TR-301,
        https://en.wikipedia.org/wiki/Fairness_measure; 1 is
        perfect equality and one labeler carrying all gives
        1/rows; undefined, never 0, without standing assignments;
        no fair/unfair band is imposed).</p>
        <p>Busiest-to-least load ratio: {
            cell(report["busiest_to_least_ratio"], ".4f")
            if report["busiest_to_least_ratio"] is not None
            else "undefined"
        }
        (the largest standing count over the rows shown divided
        by the smallest, so how many times the least loaded
        labeler's load the busiest carries, beside Jain's index;
        1 is perfect equality; a zero-count row makes it
        undefined, never a large invented number; undefined,
        never 0, without standing assignments; no fair/unfair
        band is imposed).</p>
        <p>Median assigned: {
            cell(report["median_assigned"], ".2f")
            if report["median_assigned"] is not None
            else "undefined"
        }
        (the middle standing count over the rows shown, or the
        mean of the two middle counts for an even number of
        rows, after NIST/SEMATECH e-Handbook 1.3.5.1,
        https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm;
        a zero-count row still counts as a row; undefined,
        never 0, without standing assignments; no typical-load
        target is imposed).</p>
        <p>Total variation distance: {
            cell(report["total_variation_percent_points"], ".4f")
            if report["total_variation_percent_points"] is not None
            else "undefined"
        }
        percentage points (half the sum of absolute
        actual-minus-target percentage-point differences over every row;
        undefined, never 0, without standing assignments or when any row
        has no entered target, because an omitted target is not treated
        as 0; no fair/unfair band is imposed).</p>
        <table><tr><th>Labeler</th><th>Assigned</th><th>Actual share</th>
        <th>Target</th><th>Expected</th><th>Delta count</th>
        <th>Delta percentage points</th></tr>{rows}</table>
        """
        return self.page(f"Assignment fairness — {batch['name']}", body, message, error)

    def assignment_fairness_print_page(
        self, batch_id: int, targets_text: str | None = None
    ) -> bytes | None:
        """The fairness comparison as a clean printed sheet: the same
        report as the screen and CSV, no form or navigation. No
        target is invented: without entered targets it refuses by
        name, like the CSV. An archived batch prints named archived."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.assignment_fairness(batch_id, targets_text)
        if not report["targets_entered"]:
            raise StoreError(
                "no target shares entered; enter labeler=percent lines "
                "summing to 100 before printing the comparison"
            )

        def cell(value: Decimal | None, spec: str) -> str:
            return "" if value is None else format(value, spec)

        entry_rows = "".join(
            f"<tr><td>{esc(row['labeler'])}</td>"
            f"<td>{row['assigned']}</td>"
            f"<td>{cell(row['actual_share_percent'], '.4f')}"
            f"{'%' if row['actual_share_percent'] is not None else 'undefined'}"
            "</td>"
            f"<td>{cell(row['target_percent'], 'f')}"
            f"{'%' if row['target_percent'] is not None else ''}</td>"
            f"<td>{cell(row['expected_count'], '.4f')}</td>"
            f"<td>{cell(row['delta_count'], '+.4f')}</td>"
            f"<td>{cell(row['delta_percent_points'], '+.4f')}</td></tr>"
            for row in report["rows"]
        )
        if not entry_rows:
            entry_rows = '<tr><td colspan="7">No standing assignments yet.</td></tr>'
        archived = archived_print_note(batch["archived_at"])
        query = urlencode({"targets": targets_text or ""})
        body = (
            print_head(f"Assignment fairness sheet: {esc(batch['name'])}", "56rem")
            + f"""\
<p class="no-print"><a href="/batch/{batch_id}/assignment-fairness?{query}">
Back to assignment fairness</a>
<a href="/batch/{batch_id}/assignment-fairness.csv?{query}">
Download this comparison as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Assignment fairness sheet</h1>
<p>Batch {esc(batch["name"])}.{archived} Standing assignments:
{report["standing_total"]}
(pending, submitted, and rework; {report["cancelled_assignments"]}
cancelled assignment(s) named beside the total, never counted as
load; gold and excluded tasks never enter). Actual shares are
compared only with the target shares entered by the leader; there
is no default target and no sourced fair share. A labeler with
assignments but no target line and a targeted labeler with no
assignments both stay in the table, and the actual share is
undefined, never 0, when there are no standing assignments.</p>
<p>Herfindahl concentration: {
                cell(report["herfindahl"], ".4f")
                if report["herfindahl"] is not None
                else "undefined"
            }
(sum of squared actual shares as fractions, 0 to 1, as in the
Herfindahl-Hirschman index,
https://www.justice.gov/atr/herfindahl-hirschman-index;
effective labelers {
                format(Decimal(1) / report["herfindahl"], ".4f")
                if report["herfindahl"]
                else "undefined"
            };
undefined, never 0, without standing assignments; no
concentration band is imposed).</p>
<p>Gini coefficient: {
                cell(report["gini"], ".4f")
                if report["gini"] is not None
                else "undefined"
            }
(average pairwise absolute difference of the standing counts over
the rows shown, normalized by twice the mean, as the World Bank
defines the Gini index,
https://databank.worldbank.org/metadataglossary/world-development-indicators/series/SI.POV.GINI;
0 is perfect equality; undefined, never 0, without standing
assignments; no fair/unfair band is imposed).</p>
<p>Theil T: {
                cell(report["theil_t"], ".4f")
                if report["theil_t"] is not None
                else "undefined"
            }
(sum over the rows shown of share times ln(rows times share),
shares as fractions, after Theil (1967), Economics and
Information Theory, https://en.wikipedia.org/wiki/Theil_index;
0 is perfect equality and one labeler carrying all gives
ln(rows); undefined, never 0, without standing assignments;
no fair/unfair band is imposed).</p>
<p>Theil L (mean log deviation): {
                cell(report["theil_l"], ".4f")
                if report["theil_l"] is not None
                else "undefined"
            }
(mean over the rows shown of ln(mean count divided by count),
the second Theil measure beside Theil T, after Theil (1967),
Economics and Information Theory,
https://en.wikipedia.org/wiki/Theil_index; 0 is perfect
equality; a zero-count row makes it undefined, never a large
invented number; undefined, never 0, without standing
assignments; no fair/unfair band is imposed).</p>
<p>Hoover index: {
                cell(report["hoover_index"], ".4f")
                if report["hoover_index"] is not None
                else "undefined"
            }
(half the sum over the rows shown of the absolute gap between
the actual share and the equal share 1/rows, so the share of
assignments that would have to move for equal load, after
Hoover (1936), The measurement of industrial localization,
https://en.wikipedia.org/wiki/Hoover_index; 0 is perfect
equality; undefined, never 0, without standing assignments;
no fair/unfair band is imposed).</p>
<p>Coefficient of variation: {
                cell(report["coefficient_of_variation"], ".4f")
                if report["coefficient_of_variation"] is not None
                else "undefined"
            }
(population standard deviation of the standing counts over
the rows shown divided by their mean, the relative spread
of Pearson (1896), Philosophical Transactions of the Royal
Society A 187, 253-318,
https://en.wikipedia.org/wiki/Coefficient_of_variation;
0 is perfect equality; undefined, never 0, without standing
assignments; no fair/unfair band is imposed).</p>
<p>Atkinson index (epsilon = 1): {
                cell(report["atkinson_index"], ".4f")
                if report["atkinson_index"] is not None
                else "undefined"
            }
(1 minus the geometric mean of the standing counts over the
rows shown divided by their arithmetic mean, the equally
distributed equivalent at inequality aversion epsilon = 1,
after Atkinson (1970), On the measurement of inequality,
Journal of Economic Theory 2, 244-263,
https://en.wikipedia.org/wiki/Atkinson_index; 0 is perfect
equality and a zero-count row makes it exactly 1; undefined,
never 0, without standing assignments; no fair/unfair band is
imposed).</p>
<p>Jain's fairness index: {
                cell(report["jain_fairness_index"], ".4f")
                if report["jain_fairness_index"] is not None
                else "undefined"
            }
((sum of the standing counts over the rows shown) squared
divided by rows times the sum of squared counts, after Jain,
Chiu &amp; Hawe (1984), A Quantitative Measure of Fairness and
Discrimination for Resource Allocation in Shared Computer
Systems, DEC-TR-301,
https://en.wikipedia.org/wiki/Fairness_measure; 1 is perfect
equality and one labeler carrying all gives 1/rows; undefined,
never 0, without standing assignments; no fair/unfair band is
imposed).</p>
<p>Busiest-to-least load ratio: {
                cell(report["busiest_to_least_ratio"], ".4f")
                if report["busiest_to_least_ratio"] is not None
                else "undefined"
            }
(the largest standing count over the rows shown divided by
the smallest, so how many times the least loaded labeler's
load the busiest carries, beside Jain's index; 1 is perfect
equality; a zero-count row makes it undefined, never a large
invented number; undefined, never 0, without standing
assignments; no fair/unfair band is imposed).</p>
<p>Median assigned: {
                cell(report["median_assigned"], ".2f")
                if report["median_assigned"] is not None
                else "undefined"
            }
(the middle standing count over the rows shown, or the mean
of the two middle counts for an even number of rows, after
NIST/SEMATECH e-Handbook 1.3.5.1,
https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm;
a zero-count row still counts as a row; undefined, never 0,
without standing assignments; no typical-load target is
imposed).</p>
<p>Total variation distance: {
                cell(report["total_variation_percent_points"], ".4f")
                if report["total_variation_percent_points"] is not None
                else "undefined"
            }
percentage points (half the sum of absolute
actual-minus-target percentage-point differences over every row;
undefined, never 0, without standing assignments or when any row
has no entered target, because an omitted target is not treated
as 0; no fair/unfair band is imposed).</p>
<table><tr><th>Labeler</th><th>Assigned</th><th>Actual share</th>
<th>Target</th><th>Expected</th><th>Delta count</th>
<th>Delta percentage points</th></tr>{entry_rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
