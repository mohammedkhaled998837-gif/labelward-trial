"""Labeler pair-matrix screens for a batch."""

from ..pair_matrix import PairMatrixReport
from ..store_common import StoreError
from .batches_quality_common import BatchesQualityBaseMixin
from .common import esc, measure
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_print_note


def _median_text(report: PairMatrixReport) -> str:
    value = report["median_raw_agreement"]
    return "undefined" if value is None else f"{value:.4f}"


class BatchesQualityPairsPagesMixin(BatchesQualityBaseMixin):
    def pairs_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        try:
            report = self.store.pair_matrix(batch_id)
            median_text = (
                "undefined"
                if report["median_kappa"] is None
                else f"{report['median_kappa']:.4f}"
            )
        except StoreError as exc:
            body = f"""
        <p><a href="/batch/{batch_id}/disagreements">Back to agreement</a></p>
        <p>Refused: {esc(str(exc))}</p>
        """
            return self.page(
                f"Labeler pair matrix — {batch['name']}", body, message, error
            )
        by_pair = {
            frozenset((row["labeler_a"], row["labeler_b"])): row
            for row in report["pairs"]
        }
        header = "".join(f"<th>{esc(name)}</th>" for name in report["labelers"])
        grid_rows = ""
        for name_a in report["labelers"]:
            cells = ""
            for name_b in report["labelers"]:
                if name_a == name_b:
                    cells += "<td>—</td>"
                    continue
                row = by_pair[frozenset((name_a, name_b))]
                kappa = "undefined" if row["kappa"] is None else f"{row['kappa']:.4f}"
                cells += f"<td>{kappa} ({row['compared']} compared)</td>"
            grid_rows += f"<tr><th>{esc(name_a)}</th>{cells}</tr>"
        rows = (
            "".join(
                f"<tr><td>{esc(row['labeler_a'])}</td>"
                f"<td>{esc(row['labeler_b'])}</td>"
                f"<td>{row['agreed']}/{row['compared']}</td>"
                f"<td>{measure(row['raw_agreement'], row['compared'])}</td>"
                f"<td>{measure(row['kappa'], row['compared'])}</td>"
                f"<td>{measure(row['scotts_pi'], row['compared'])}</td>"
                f"<td>{measure(row['brennan_prediger'], row['compared'])}</td>"
                f"<td>{measure(row['gwet_ac1'], row['compared'])}"
                "</td></tr>"
                for row in report["pairs"]
            )
            or '<tr><td colspan="8">Fewer than two labelers in '
            "this batch, so there is no pair to compare.</td></tr>"
        )
        body = f"""
        <p><a href="/batch/{batch_id}/disagreements">Back to agreement</a></p>
        <p>Every pair of labelers in this batch, current answers:
        agreed/compared, raw agreement, Cohen's kappa
        (Cohen 1960, https://doi.org/10.1177/001316446002000104)
        and Scott's pi (Scott 1955, pooled marginals,
        https://doi.org/10.1086/266577), and the Brennan-Prediger
        coefficient (Brennan &amp; Prediger 1981,
        https://doi.org/10.1177/001316448104100307; chance agreement
        fixed at 1/q for the q categories in this batch's label set,
        including labels nobody used yet, where kappa estimates it
        from the marginals), and Gwet's AC1 (Gwet 2008,
        https://doi.org/10.1348/000711006X126600; chance agreement
        sum pi_k(1-pi_k)/(q-1) from the pooled category shares, so
        it shrinks when one label dominates instead of inflating
        kappa's chance term).
        The median raw agreement is the middle agreed/compared
        value of the pairs that compared at least one task (mean
        of the two middle values for an even count), each pair
        weighted equally however many tasks it compared
        (NIST/SEMATECH e-Handbook 1.3.5.1); pairs that never
        compared stay out, and with no compared pair it is
        undefined, never zero. Median raw agreement:
        {_median_text(report)}.
        A pair that never shared a finished task shows compared 0
        and undefined measures, never 0 or 1; kappa is also
        undefined when there is no variation to correct for.
        Median kappa across the pairs with a defined kappa is
        {median_text}:
        the middle defined pair kappa (the mean of the two middle
        values for an even count), after the NIST/SEMATECH
        e-Handbook of Statistical Methods, 1.3.5.1 Measures of
        Location; pairs with undefined kappa stay out of it, and
        with none defined it is undefined, never 0. No
        pass/fail band is applied; that judgment is yours, with
        the counts in front of you.
        <a href="/batch/{batch_id}/pairs.csv">Download as CSV</a>
        (one row per pair), or open the
        <a href="/batch/{batch_id}/pairs/print"
        >Printable Cohen's kappa</a> sheet.</p>
        <table><tr><th>Kappa</th>{header}</tr>{grid_rows}</table>
        <table><tr><th>Labeler A</th><th>Labeler B</th><th>Agreed</th>
        <th>Raw agreement</th><th>Cohen's kappa</th>
        <th>Scott's pi</th><th>Brennan-Prediger</th><th>Gwet AC1</th></tr>{rows}</table>
        """
        return self.page(f"Labeler pair matrix — {batch['name']}", body, message, error)

    def pairs_print_page(self, batch_id: int) -> bytes | None:
        """The pair matrix as a clean printed sheet: the same
        report as the screen and CSV, no form or navigation. A
        detection batch raises StoreError, refused by name."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.pair_matrix(batch_id)
        median_text = (
            "undefined"
            if report["median_kappa"] is None
            else f"{report['median_kappa']:.4f}"
        )
        by_pair = {
            frozenset((row["labeler_a"], row["labeler_b"])): row
            for row in report["pairs"]
        }
        header = "".join(f"<th>{esc(name)}</th>" for name in report["labelers"])
        grid_rows = ""
        for name_a in report["labelers"]:
            cells = ""
            for name_b in report["labelers"]:
                if name_a == name_b:
                    cells += "<td>—</td>"
                    continue
                row = by_pair[frozenset((name_a, name_b))]
                kappa = "undefined" if row["kappa"] is None else f"{row['kappa']:.4f}"
                cells += f"<td>{kappa} ({row['compared']} compared)</td>"
            grid_rows += f"<tr><th>{esc(name_a)}</th>{cells}</tr>"
        rows = (
            "".join(
                f"<tr><td>{esc(row['labeler_a'])}</td>"
                f"<td>{esc(row['labeler_b'])}</td>"
                f"<td>{row['agreed']}/{row['compared']}</td>"
                f"<td>{measure(row['raw_agreement'], row['compared'])}</td>"
                f"<td>{measure(row['kappa'], row['compared'])}</td>"
                f"<td>{measure(row['scotts_pi'], row['compared'])}</td>"
                f"<td>{measure(row['brennan_prediger'], row['compared'])}</td>"
                f"<td>{measure(row['gwet_ac1'], row['compared'])}"
                "</td></tr>"
                for row in report["pairs"]
            )
            or '<tr><td colspan="8">Fewer than two labelers in '
            "this batch, so there is no pair to compare.</td></tr>"
        )
        archived = archived_print_note(batch["archived_at"])
        body = (
            print_head(f"""Cohen's kappa pair matrix: {esc(batch["name"])}""")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/pairs">
Back to labeler pair matrix</a>
<a href="/batch/{batch_id}/pairs.csv">
Download this report as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Cohen's kappa pair matrix</h1>
<p>Batch {esc(batch["name"])}.{archived} Every pair of labelers in
this batch, current answers: agreed/compared, raw agreement, and
Cohen's kappa (Cohen 1960,
https://doi.org/10.1177/001316446002000104), Scott's pi
(Scott 1955, pooled marginals, https://doi.org/10.1086/266577), and
the Brennan-Prediger coefficient (Brennan &amp; Prediger 1981,
https://doi.org/10.1177/001316448104100307; chance fixed at 1/q for
the q categories in this batch's label set), and Gwet's AC1
(Gwet 2008, https://doi.org/10.1348/000711006X126600; chance
sum pi_k(1-pi_k)/(q-1) from the pooled category shares). The
median raw agreement is the middle agreed/compared value of the
pairs that compared at least one task (mean of the two middle
values for an even count), each pair weighted equally however
many tasks it compared (NIST/SEMATECH e-Handbook 1.3.5.1); pairs
that never compared stay out, and with no compared pair it is
undefined, never zero. Median raw agreement:
{_median_text(report)}. A pair that never
shared a finished task shows compared 0 and undefined measures,
never 0 or 1; kappa is also undefined when there is no variation
to correct for. Median kappa across the pairs with a defined
kappa is {median_text}:
the middle defined pair kappa (the mean of the two middle values
for an even count), after the NIST/SEMATECH e-Handbook of
Statistical Methods, 1.3.5.1 Measures of Location; pairs with
undefined kappa stay out of it, and with none defined it is
undefined, never 0. No pass/fail band is applied.</p>
<table><tr><th>Kappa</th>{header}</tr>{grid_rows}</table>
<table><tr><th>Labeler A</th><th>Labeler B</th><th>Agreed</th>
<th>Raw agreement</th><th>Cohen's kappa</th>
        <th>Scott's pi</th><th>Brennan-Prediger</th><th>Gwet AC1</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
