"""Label drift screens for a batch, composed with the duplicate-task
screens in batches_quality_duplicates under the original mixin name."""

from decimal import Decimal

from ..store_common import (
    StoreError,
)
from .batches_quality_duplicates import BatchesQualityDuplicatesPagesMixin
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_print_note


class BatchesQualityDriftDuplicatesPagesMixin(BatchesQualityDuplicatesPagesMixin):
    def drift_page(
        self,
        batch_id: int,
        other_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        chosen = (other_text or "").strip()
        options = "".join(
            f'<option value="{other["id"]}"'
            f"{' selected' if chosen == str(other['id']) else ''}>"
            f"{esc(other['name'])}</option>"
            for other in self.store.list_batches()
            if other["id"] != batch_id
        )
        form = f"""
        <p><a href="/batch/{batch_id}/disagreements">Back to agreement</a></p>
        <p>Final label distribution of this batch against another
        batch <strong>you</strong> choose: per label, the final count
        and share in each batch and the share change in percentage
        points (other minus this), plus the total variation distance
        (half the sum of the absolute share changes) and the
        Jensen-Shannon divergence in bits (log base 2, 0 to 1;
        Lin 1991, https://doi.org/10.1109/18.61115) and the
        Hellinger distance (0 to 1; Hellinger 1909,
        https://doi.org/10.1515/crll.1909.136.210) and the
        cosine similarity of the two share distributions (0 to 1;
        Salton &amp; McGill 1983) and the directed
        Kullback-Leibler divergence D(this batch || other batch)
        in bits (Kullback &amp; Leibler 1951,
        https://doi.org/10.1214/aoms/1177729694) and the symmetric
        Jeffreys divergence in bits, sum (p_i - q_i) log2(p_i / q_i)
        (Jeffreys 1946), and the
        Morisita-Horn similarity of the two share distributions
        (0 to 1; Morisita 1959, Horn 1966), and the
        Canberra distance over the shares,
        sum |p_i - q_i| / (p_i + q_i) (Lance &amp; Williams 1967,
        Australian Computer Journal 1(1), 15-20), and the
        Bray-Curtis dissimilarity over the counts,
        sum |a_i - b_i| / (total A + total B), so a difference in
        batch size counts too (Bray &amp; Curtis 1957, Ecological
        Monographs 27(4), 325-349,
        https://doi.org/10.2307/1942268), and the
        Ruzicka similarity over the shares,
        sum min(p_i, q_i) / sum max(p_i, q_i), 0 to 1
        (Ruzicka 1958, Biologia, Bratislava 13, 647-661), and the
        median absolute share change in percentage points (the
        middle absolute share change over the labels present in
        either batch, the mean of the two middle values for an
        even count; NIST/SEMATECH e-Handbook 1.3.5.1); there is
        no default pairing and no sourced drift threshold, so nothing
        is compared or exported before you choose, and no verdict is
        computed. A label present in only one batch stays in the
        table with a zero count on the other side.</p>
        <form method="get" action="/batch/{batch_id}/drift">
        <label>Other batch
        <select name="other">
        <option value="">Choose the other batch</option>
        {options}</select></label>
        <button type="submit">Compare drift</button></form>
        """
        if not chosen:
            return self.page(f"Label drift — {batch['name']}", form, message, error)
        try:
            report = self.store.label_drift(batch_id, other_text)
        except StoreError as exc:
            return self.page(
                f"Label drift — {batch['name']}",
                form + f"<p>Refused: {esc(str(exc))}</p>",
                message,
                error,
            )

        def share(value: Decimal | None) -> str:
            return "undefined" if value is None else f"{value:.4f}%"

        def delta(value: Decimal | None) -> str:
            return "undefined" if value is None else f"{value:+.4f}"

        rows = (
            "".join(
                f"<tr><td>{esc(row['label'])}</td>"
                f"<td>{row['count_a']}</td>"
                f"<td>{share(row['share_a_percent'])}</td>"
                f"<td>{row['count_b']}</td>"
                f"<td>{share(row['share_b_percent'])}</td>"
                f"<td>{row['delta_count']:+d}</td>"
                f"<td>{delta(row['delta_percent_points'])}</td></tr>"
                for row in report["rows"]
            )
            or '<tr><td colspan="7">No finals in either batch yet.</td></tr>'
        )
        distance = report["total_variation_distance_percent_points"]
        distance_text = (
            "undefined (a batch has no finals yet)"
            if distance is None
            else f"{distance:.4f} percentage points"
        )
        divergence = report["jensen_shannon_divergence_bits"]
        divergence_text = (
            "undefined (a batch has no finals yet)"
            if divergence is None
            else f"{divergence:.4f} bits"
        )
        hellinger = report["hellinger_distance"]
        hellinger_text = (
            "undefined (a batch has no finals yet)"
            if hellinger is None
            else f"{hellinger:.4f}"
        )
        bhattacharyya = report["bhattacharyya_coefficient"]
        bhattacharyya_text = (
            "undefined (a batch has no finals yet)"
            if bhattacharyya is None
            else f"{bhattacharyya:.4f}"
        )
        cosine = report["cosine_similarity"]
        cosine_text = (
            "undefined (a batch has no finals yet)"
            if cosine is None
            else f"{cosine:.4f}"
        )
        kullback = report["kullback_leibler_divergence_bits"]
        kullback_text = (
            "undefined (a batch has no finals yet, or a label "
            "present in this batch is absent from the other)"
            if kullback is None
            else f"{kullback:.4f} bits"
        )
        jeffreys = report["jeffreys_divergence_bits"]
        jeffreys_text = (
            "undefined (a batch has no finals yet, or a label "
            "present in either batch is absent from the other)"
            if jeffreys is None
            else f"{jeffreys:.4f} bits"
        )
        morisita = report["morisita_horn_similarity"]
        morisita_text = (
            "undefined (a batch has no finals yet)"
            if morisita is None
            else f"{morisita:.4f}"
        )
        canberra = report["canberra_distance"]
        canberra_text = (
            "undefined (a batch has no finals yet)"
            if canberra is None
            else f"{canberra:.4f}"
        )
        bray_curtis = report["bray_curtis_dissimilarity"]
        bray_curtis_text = (
            "undefined (a batch has no finals yet)"
            if bray_curtis is None
            else f"{bray_curtis:.4f}"
        )
        chi_square = report["chi_square_distance"]
        chi_square_text = (
            "undefined (a batch has no finals yet)"
            if chi_square is None
            else f"{chi_square:.4f}"
        )
        ruzicka = report["ruzicka_similarity"]
        ruzicka_text = (
            "undefined (a batch has no finals yet)"
            if ruzicka is None
            else f"{ruzicka:.4f}"
        )
        median_absolute = report["median_absolute_change_percent_points"]
        median_absolute_text = (
            "undefined (a batch has no finals yet)"
            if median_absolute is None
            else f"{median_absolute:.4f} percentage points"
        )
        body = (
            form
            + f"""
        <p>{esc(report["batch_a"])} (total {report["total_a"]}) against
        {esc(report["batch_b"])} (total {report["total_b"]}), basis
        {esc(report["basis"])}. Total variation distance:
        {distance_text}. Jensen-Shannon divergence: {divergence_text}.
        Hellinger distance: {hellinger_text}.
        Bhattacharyya coefficient: {bhattacharyya_text}
        (sum sqrt(p_i * q_i), 0 to 1; Bhattacharyya 1943).
        Cosine similarity: {cosine_text}.
        Kullback-Leibler divergence D(this batch || other batch):
        {kullback_text} (directed, sum p_i log2(p_i / q_i);
        Kullback &amp; Leibler 1951).
        Jeffreys divergence: {jeffreys_text}
        (symmetric, sum (p_i - q_i) log2(p_i / q_i), so swapping
        the batches does not change it; Jeffreys 1946).
        Morisita-Horn similarity: {morisita_text}
        (2 * sum(p_i * q_i) / (sum p_i^2 + sum q_i^2), 0 to 1;
        Morisita 1959, Horn 1966).
        Canberra distance: {canberra_text}
        (sum |p_i - q_i| / (p_i + q_i) over the shares, so a label
        present in only one batch contributes 1; Lance &amp;
        Williams 1967).
        Bray-Curtis dissimilarity: {bray_curtis_text}
        (sum |a_i - b_i| / (total A + total B) over the counts,
        0 to 1, so a difference in batch size counts too;
        Bray &amp; Curtis 1957).
        Chi-square distance: {chi_square_text}
        (symmetric, sum (p_i - q_i)^2 / (p_i + q_i) over the
        shares, 0 to 2; Nielsen &amp; Nock 2013).
        Ruzicka similarity: {ruzicka_text}
        (sum min(p_i, q_i) / sum max(p_i, q_i) over the shares,
        0 to 1; Ruzicka 1958).
        Median absolute share change: {median_absolute_text}
        (the middle absolute share change over the labels present
        in either batch, the mean of the two middle values for an
        even count; NIST/SEMATECH e-Handbook 1.3.5.1).
        <a href="/batch/{batch_id}/drift.csv?other={esc(chosen)}">
        Download this comparison as CSV</a>, or open the
        <a href="/batch/{batch_id}/drift/print?other={esc(chosen)}">
        Printable label drift sheet</a>.</p>
        <table><tr><th>Label</th>
        <th>{esc(report["batch_a"])} count</th><th>Share</th>
        <th>{esc(report["batch_b"])} count</th><th>Share</th>
        <th>Delta count</th>
        <th>Delta percentage points</th></tr>{rows}</table>
        """
        )
        return self.page(f"Label drift — {batch['name']}", body, message, error)

    def drift_print_page(
        self, batch_id: int, other_text: str | None = None
    ) -> bytes | None:
        """The drift comparison as a clean printed sheet: the same
        report as the screen and CSV, no form or navigation.
        Without the lead's chosen other batch the store refuses
        by name, like the CSV; there is no default pairing."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.label_drift(batch_id, other_text)
        chosen = (other_text or "").strip()

        def share(value: Decimal | None) -> str:
            return "undefined" if value is None else f"{value:.4f}%"

        def delta(value: Decimal | None) -> str:
            return "undefined" if value is None else f"{value:+.4f}"

        rows = (
            "".join(
                f"<tr><td>{esc(row['label'])}</td>"
                f"<td>{row['count_a']}</td>"
                f"<td>{share(row['share_a_percent'])}</td>"
                f"<td>{row['count_b']}</td>"
                f"<td>{share(row['share_b_percent'])}</td>"
                f"<td>{row['delta_count']:+d}</td>"
                f"<td>{delta(row['delta_percent_points'])}</td></tr>"
                for row in report["rows"]
            )
            or '<tr><td colspan="7">No finals in either batch yet.</td></tr>'
        )
        distance = report["total_variation_distance_percent_points"]
        distance_text = (
            "undefined (a batch has no finals yet)"
            if distance is None
            else f"{distance:.4f} percentage points"
        )
        divergence = report["jensen_shannon_divergence_bits"]
        divergence_text = (
            "undefined (a batch has no finals yet)"
            if divergence is None
            else f"{divergence:.4f} bits"
        )
        hellinger = report["hellinger_distance"]
        hellinger_text = (
            "undefined (a batch has no finals yet)"
            if hellinger is None
            else f"{hellinger:.4f}"
        )
        bhattacharyya = report["bhattacharyya_coefficient"]
        bhattacharyya_text = (
            "undefined (a batch has no finals yet)"
            if bhattacharyya is None
            else f"{bhattacharyya:.4f}"
        )
        cosine = report["cosine_similarity"]
        cosine_text = (
            "undefined (a batch has no finals yet)"
            if cosine is None
            else f"{cosine:.4f}"
        )
        kullback = report["kullback_leibler_divergence_bits"]
        kullback_text = (
            "undefined (a batch has no finals yet, or a label "
            "present in this batch is absent from the other)"
            if kullback is None
            else f"{kullback:.4f} bits"
        )
        jeffreys = report["jeffreys_divergence_bits"]
        jeffreys_text = (
            "undefined (a batch has no finals yet, or a label "
            "present in either batch is absent from the other)"
            if jeffreys is None
            else f"{jeffreys:.4f} bits"
        )
        morisita = report["morisita_horn_similarity"]
        morisita_text = (
            "undefined (a batch has no finals yet)"
            if morisita is None
            else f"{morisita:.4f}"
        )
        canberra = report["canberra_distance"]
        canberra_text = (
            "undefined (a batch has no finals yet)"
            if canberra is None
            else f"{canberra:.4f}"
        )
        bray_curtis = report["bray_curtis_dissimilarity"]
        bray_curtis_text = (
            "undefined (a batch has no finals yet)"
            if bray_curtis is None
            else f"{bray_curtis:.4f}"
        )
        chi_square = report["chi_square_distance"]
        chi_square_text = (
            "undefined (a batch has no finals yet)"
            if chi_square is None
            else f"{chi_square:.4f}"
        )
        ruzicka = report["ruzicka_similarity"]
        ruzicka_text = (
            "undefined (a batch has no finals yet)"
            if ruzicka is None
            else f"{ruzicka:.4f}"
        )
        median_absolute = report["median_absolute_change_percent_points"]
        median_absolute_text = (
            "undefined (a batch has no finals yet)"
            if median_absolute is None
            else f"{median_absolute:.4f} percentage points"
        )
        archived = archived_print_note(batch["archived_at"])
        body = (
            print_head(f"""Label drift: {esc(batch["name"])}""")
            + """<p class="no-print">"""
            + f"""<a href="/batch/{batch_id}/drift?other={esc(chosen)}">
Back to Label drift</a>
<a href="/batch/{batch_id}/drift.csv?other={esc(chosen)}">
Download this comparison as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable label drift</h1>
<p>{esc(report["batch_a"])} (total {report["total_a"]}) against
{esc(report["batch_b"])} (total {report["total_b"]}), basis
{esc(report["basis"])}.{archived} Total variation distance:
{distance_text}. Jensen-Shannon divergence: {divergence_text}
(log base 2, 0 to 1; Lin 1991, https://doi.org/10.1109/18.61115).
Hellinger distance: {hellinger_text} (0 to 1, sqrt(1 - sum
sqrt(p_i * q_i)); Hellinger 1909,
https://doi.org/10.1515/crll.1909.136.210).
Bhattacharyya coefficient: {bhattacharyya_text}
(0 to 1, sum sqrt(p_i * q_i), the overlap
the Hellinger distance is sqrt(1 - BC) of; Bhattacharyya 1943,
Bulletin of the Calcutta Mathematical Society 35, 99-109).
Cosine similarity: {cosine_text} (0 to 1, sum(p_i * q_i) over
sqrt(sum p_i^2 * sum q_i^2); Salton &amp; McGill 1983,
Introduction to Modern Information Retrieval).
Kullback-Leibler divergence D(this batch || other batch):
{kullback_text} (directed, in bits, sum p_i log2(p_i / q_i)
over labels present in this batch, so swapping the batches
changes the value; Kullback &amp; Leibler 1951, On information
and sufficiency, Annals of Mathematical Statistics 22(1),
79-86, https://doi.org/10.1214/aoms/1177729694). A label
present in this batch but absent from the other leaves it
undefined, never an invented infinity or a smoothed value.
Jeffreys divergence: {jeffreys_text}
(symmetric, in bits, sum (p_i - q_i) log2(p_i / q_i),
equivalently D(this batch || other batch) +
D(other batch || this batch), so swapping the batches does
not change it; Jeffreys, H. (1946), An invariant form for the
prior probability in estimation problems, Proceedings of the
Royal Society A 186, 453-461). Identical distributions give
0; a label present in either batch but absent from the other
leaves it undefined, never an invented infinity or a smoothed
value.
Morisita-Horn similarity: {morisita_text} (0 to 1,
2 * sum(p_i * q_i) / (sum p_i^2 + sum q_i^2); Morisita, M.
(1959), Measuring of interspecific association and similarity
between communities, Memoirs of the Faculty of Science, Kyushu
University, Series E (Biology) 3, 65-80; Horn, H. S. (1966),
Measurement of "overlap" in comparative ecological studies,
American Naturalist 100(914), 419-424); identical
distributions give 1 and disjoint labels give 0.
Canberra distance: {canberra_text}
(sum |p_i - q_i| / (p_i + q_i) over the shares, so each label's
share change is weighed against how common the label is in the
two batches together and a label present in only one batch
contributes 1; Lance &amp; Williams 1967, Mixed-data
classificatory programs. I. Agglomerative systems, Australian
Computer Journal 1(1), 15-20). Identical distributions give 0
and disjoint labels give one per label present.
Bray-Curtis dissimilarity: {bray_curtis_text}
(sum |a_i - b_i| / (total A + total B) over the counts, 0 to 1,
so unlike the share measures a difference in batch size counts
too; Bray &amp; Curtis 1957, An ordination of the upland forest
communities of southern Wisconsin, Ecological Monographs
27(4), 325-349, https://doi.org/10.2307/1942268). Identical
counts give 0, identical shares at different totals give a
positive value, and disjoint labels give 1.
Chi-square distance: {chi_square_text}
(symmetric, sum (p_i - q_i)^2 / (p_i + q_i) over the shares,
0 to 2; Nielsen, F. &amp; Nock, R. (2013), On the chi square
and higher-order chi distances for approximating f-divergences,
IEEE Signal Processing Letters 21(1), 10-13,
https://doi.org/10.1109/LSP.2013.2288355). Identical
distributions give 0 and disjoint labels give 2.
Ruzicka similarity: {ruzicka_text}
(sum min(p_i, q_i) / sum max(p_i, q_i) over the shares, 0 to 1;
Ruzicka, M. (1958), Anwendung mathematisch-statisticher
Methoden in der Geobotanik (synthetische Bearbeitung von
Aufnahmen), Biologia, Bratislava 13, 647-661). Identical
distributions give 1 and disjoint labels give 0.
Median absolute share change: {median_absolute_text}
(the middle absolute share change over the labels present in
either batch, the mean of the two middle values for an even
count, after the NIST/SEMATECH e-Handbook of Statistical
Methods, 1.3.5.1 Measures of Location). Identical distributions
give 0, and a batch with no finals leaves it undefined.
Per label, the final count and share in each
batch and the share change in percentage points (other minus
this); the distance is half the sum of the absolute share
changes, and the divergence, the Hellinger distance, the
Bhattacharyya coefficient, the cosine similarity, the
Morisita-Horn similarity, the Canberra distance, and the
Bray-Curtis dissimilarity, the chi-square distance, and the
Ruzicka similarity stay finite
when a label is absent from one
batch. There is no
default pairing and no sourced drift threshold, so no verdict
is computed. A label present in only
one batch stays in the table with a zero count on the other
side, and a batch with no finals yet leaves its shares and the
distance undefined, never zero.</p>
<table><tr><th>Label</th>
<th>{esc(report["batch_a"])} count</th><th>Share</th>
<th>{esc(report["batch_b"])} count</th><th>Share</th>
<th>Delta count</th>
<th>Delta percentage points</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
