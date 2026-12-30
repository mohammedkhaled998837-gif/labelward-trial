"""Labeler pair-matrix and confusion-matrix screens for a batch."""

from ..store_common import (
    StoreError,
)
from .batches_quality_common import (
    _batches_quality_rate_text,
)
from .batches_quality_matrices_summary import confusion_summary
from .batches_quality_pairs import BatchesQualityPairsPagesMixin
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_print_note


class BatchesQualityMatricesPagesMixin(BatchesQualityPairsPagesMixin):
    def confusion_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        intro = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>Each labeler's current answers against the final label:
        rows are the final label, columns what the labeler predicted.
        Precision for a label is correct predictions of it over
        everything predicted as it; recall is correct predictions
        over everything whose final label it is; F1 is their harmonic
        mean 2PR/(P+R) (scikit-learn f1_score), computed as
        2TP/(2TP+FP+FN), and macro F1 is the mean of the defined
        per-label F1 values. Median F1 beside it is their middle
        value (the mean of the two middle values for an even count;
        NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
        Measures of Location), with the label count beside both.
        A one-sided label scores F1 0.0000 and stays in both; F1 is
        <strong>undefined</strong>, never 0, only when the label was
        neither predicted nor in any final, and median F1 is
        undefined when no per-label F1 is defined. Matthews
        correlation coefficient (MCC, multiclass
        form, Gorodkin 2004; scikit-learn matthews_corrcoef) beside
        accuracy uses every cell; it is <strong>undefined</strong>,
        never 0 or 1, when nothing is compared or a single label
        appears on either side. Weighted F1 weights each label's F1
        by its support (scikit-learn f1_score average='weighted')
        beside macro F1; a label with no support carries weight 0,
        and it is <strong>undefined</strong>, never 0, when nothing
        is compared. F0.5 and F2 per label are the F-beta scores
        at beta 0.5 and 2 (scikit-learn fbeta_score), count form
        (1+beta^2)TP/((1+beta^2)TP+FP+beta^2 FN), beside F1:
        beta below 1 weights precision more, beta above 1 weights
        recall more, and macro F0.5 and macro F2 are the means of
        the defined per-label values with the label count; a
        one-sided label scores 0.0000 and stays in the mean, and
        they are <strong>undefined</strong>, never 0, only when
        the label was neither predicted nor in any final.
        Jaccard per label is the plain overlap
        TP/(TP+FP+FN) (scikit-learn jaccard_score) beside F1, and
        macro Jaccard is the mean of the defined per-label values
        with the label count; a one-sided label scores 0.0000 and
        stays in the mean, and it is <strong>undefined</strong>,
        never 0, only when the label was neither predicted nor in
        any final. Fowlkes-Mallows per label is the geometric mean
        of precision and recall, TP/sqrt((TP+FP)(TP+FN)) (Fowlkes
        &amp; Mallows 1983; scikit-learn fowlkes_mallows_score)
        beside Jaccard, and macro Fowlkes-Mallows is the mean of
        the defined per-label values with the label count; a
        one-sided label scores 0.0000 and stays in the mean, and
        it is <strong>undefined</strong>, never 0, only when the
        label was neither predicted nor in any final. Specificity
        per label is TN/(TN+FP), true negatives over
        every task whose final label is not that label (Altman
        &amp; Bland, BMJ 1994, doi:10.1136/bmj.308.6943.1552),
        beside recall, and macro specificity is the mean of the
        defined per-label values with the label count; it is
        <strong>undefined</strong>, never 0, when the label was
        neither predicted nor in any final or has no final
        negatives. Negative predictive value per label is
        TN/(TN+FN), true negatives over every task not predicted
        as that label (Altman &amp; Bland, BMJ 1994,
        doi:10.1136/bmj.309.6947.102), beside specificity, and
        macro negative predictive value is the mean of the
        defined per-label values with the label count; it is
        <strong>undefined</strong>, never 0, when the label was
        neither predicted nor in any final or nothing was
        predicted away from it.
        Youden's J per label is recall + specificity
        - 1 (Youden 1950,
        doi:10.1002/1097-0142(1950)3:1&lt;32::AID-CNCR2820030106&gt;3.0.CO;2-3),
        beside specificity, and macro Youden's J is the mean of
        the defined per-label values with the label count; it is
        <strong>undefined</strong>, never 0, when recall or
        specificity is undefined. Markedness per label is
        precision + negative predictive value - 1 (Powers 2011,
        Journal of Machine Learning Technologies 2(1), 37-63),
        beside Youden's J, its dual, and macro markedness is the
        mean of the defined per-label values with the label
        count; it is <strong>undefined</strong>, never 0, when
        precision or negative predictive value is undefined.
        Prevalence per label is support/compared and label bias
        per label is predicted/compared (Powers 2011, Journal
        of Machine Learning Technologies 2(1), 37-63), beside
        markedness, with bias minus prevalence beside them:
        positive when the labeler uses the label more often
        than finals carry it. A label in neither marginal is a
        real 0; undefined, never 0, only when nothing is
        compared. There is no macro value, since the shares
        sum to 1. Positive likelihood ratio per
        label is recall/(1-specificity) and negative likelihood
        ratio is (1-recall)/specificity (Deeks &amp; Altman, BMJ
        2004, doi:10.1136/bmj.329.7458.168), beside Youden's J,
        and macro values are the mean of the defined per-label
        values with the label count; they are
        <strong>undefined</strong>, never an invented infinity
        or 0, when recall or specificity is undefined or the
        denominator is 0. Diagnostic odds ratio per label is
        (TP*TN)/(FP*FN), the ratio of the positive to the
        negative likelihood ratio (Glas et al. 2003,
        doi:10.1016/S0895-4356(03)00177-X), beside the likelihood
        ratios, and macro diagnostic odds ratio is the mean of
        the defined per-label values with the label count; it is
        <strong>undefined</strong>, never an invented infinity
        or continuity correction, when the label was neither
        predicted nor in any final or FP or FN is 0. Balanced
        accuracy is macro recall, and macro precision beside it is
        the mean of the defined per-label precision values
        (scikit-learn precision_score average='macro'), with the
        label count; a label never predicted is excluded, never
        scored 0, and it is undefined, never 0, when no label was
        predicted. Weighted precision beside it weights each
        per-label precision by its support (scikit-learn
        precision_score average='weighted'), with the supported
        label count; a supported label never predicted makes it
        undefined, never a silent 0 for that label. Weighted specificity
        beside macro specificity weights each supported label's specificity
        by its support, with the supported label count; undefined
        specificity makes it undefined, never a silent 0. Balanced
        accuracy is macro recall
        over labels with support (scikit-learn
        balanced_accuracy_score), with the averaged label count
        beside it; undefined, never 0, when no label has support.
        G-mean beside balanced accuracy is the geometric mean of
        per-label recall over labels with support, the k-th root
        of the product of the k recalls (Kubat &amp; Matwin 1997),
        with the label count beside it; a supported label never
        found gives a real 0, and it is undefined, never 0, when
        no label has support. No pass/fail band is applied.
        Excluded and gold
        tasks never enter; tasks with no final yet are not compared.</p>
        """
        try:
            report = self.store.confusion_matrices(batch_id)
        except StoreError as exc:
            return self.page(
                f"Confusion matrices — {batch['name']}",
                intro + f"<p>Refused: {esc(str(exc))}</p>",
                message,
                error,
            )
        labels = report["labels"]
        sections = ""
        for row in report["labelers"]:
            accuracy = (
                f"{row['accuracy']:.4f}"
                if row["accuracy"] is not None
                else "undefined (nothing compared yet)"
            )
            header = "".join(f"<th>{esc(label)}</th>" for label in labels)
            matrix_rows = "".join(
                f"<tr><th>{esc(final)}</th>"
                + "".join(
                    f"<td>{row['matrix'][final][predicted]}</td>"
                    for predicted in labels
                )
                + "</tr>"
                for final in labels
            )
            metric_rows = "".join(
                f"<tr><td>{esc(per['label'])}</td><td>{per['support']}</td>"
                f"<td>{per['predicted']}</td>"
                f"<td>{per['true_positive']}</td>"
                f"<td>{per['false_positive']}</td>"
                f"<td>{per['false_negative']}</td>"
                f"<td>{_batches_quality_rate_text(per['precision'])}</td>"
                f"<td>{_batches_quality_rate_text(per['recall'])}</td>"
                f"<td>{_batches_quality_rate_text(per['f1'])}</td>"
                f"<td>{_batches_quality_rate_text(per['f0_5'])}</td>"
                f"<td>{_batches_quality_rate_text(per['f2'])}</td>"
                f"<td>{_batches_quality_rate_text(per['jaccard'])}</td>"
                f"<td>{_batches_quality_rate_text(per['fowlkes_mallows'])}</td>"
                f"<td>{per['true_negative']}</td>"
                f"<td>{_batches_quality_rate_text(per['specificity'])}</td>"
                f"<td>{_batches_quality_rate_text(per['negative_predictive_value'])}</td>"
                f"<td>{_batches_quality_rate_text(per['youden_j'])}</td>"
                f"<td>{_batches_quality_rate_text(per['markedness'])}</td>"
                f"<td>{_batches_quality_rate_text(per['positive_likelihood_ratio'])}</td>"
                f"<td>{_batches_quality_rate_text(per['negative_likelihood_ratio'])}</td>"
                f"<td>{_batches_quality_rate_text(per['diagnostic_odds_ratio'])}</td>"
                f"<td>{_batches_quality_rate_text(per['prevalence'])}</td>"
                f"<td>{_batches_quality_rate_text(per['label_bias'])}</td>"
                f"<td>{_batches_quality_rate_text(per['bias_minus_prevalence'])}</td></tr>"
                for per in row["per_label"]
            )
            sections += f"""
            <h2>{esc(row["labeler_name"])}</h2>
            {confusion_summary(row, accuracy)}
            <table><tr><th>Final / predicted</th>{header}</tr>
            {matrix_rows}</table>
            <table><tr><th>Label</th><th>Final (support)</th>
            <th>Predicted</th><th>True positive</th>
            <th>False positive</th><th>False negative</th>
            <th>Precision</th><th>Recall</th><th>F1</th><th>F0.5</th>
            <th>F2</th><th>Jaccard</th>
            <th>Fowlkes-Mallows</th><th>True negative</th>
            <th>Specificity</th>
            <th>Negative predictive value</th>
            <th>Youden's J</th><th>Markedness</th>
            <th>Positive likelihood ratio</th>
            <th>Negative likelihood ratio</th>
            <th>Diagnostic odds ratio</th><th>Prevalence</th>
            <th>Label bias</th>
            <th>Bias minus prevalence</th></tr>{metric_rows}</table>
            """
        if not sections:
            sections = "<p>No labeler is assigned to this batch yet.</p>"
        body = (
            intro + f'<p><a href="/batch/{batch_id}/confusion.csv">'
            "Download CSV</a> (one row per labeler and label, matrix "
            "counts included), or open the "
            f'<a href="/batch/{batch_id}/confusion/print">'
            "Printable confusion matrices</a> sheet.</p>" + sections
        )
        return self.page(f"Confusion matrices — {batch['name']}", body, message, error)

    def confusion_print_page(self, batch_id: int) -> bytes | None:
        """The matrices as a clean printed sheet: the same report
        as the screen and CSV, no form or navigation. A detection
        batch raises StoreError, refused by name like the CSV."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        report = self.store.confusion_matrices(batch_id)
        labels = report["labels"]
        sections = ""
        for row in report["labelers"]:
            accuracy = (
                f"{row['accuracy']:.4f}"
                if row["accuracy"] is not None
                else "undefined (nothing compared yet)"
            )
            header = "".join(f"<th>{esc(label)}</th>" for label in labels)
            matrix_rows = "".join(
                f"<tr><th>{esc(final)}</th>"
                + "".join(
                    f"<td>{row['matrix'][final][predicted]}</td>"
                    for predicted in labels
                )
                + "</tr>"
                for final in labels
            )
            metric_rows = "".join(
                f"<tr><td>{esc(per['label'])}</td><td>{per['support']}</td>"
                f"<td>{per['predicted']}</td>"
                f"<td>{per['true_positive']}</td>"
                f"<td>{per['false_positive']}</td>"
                f"<td>{per['false_negative']}</td>"
                f"<td>{_batches_quality_rate_text(per['precision'])}</td>"
                f"<td>{_batches_quality_rate_text(per['recall'])}</td>"
                f"<td>{_batches_quality_rate_text(per['f1'])}</td>"
                f"<td>{_batches_quality_rate_text(per['f0_5'])}</td>"
                f"<td>{_batches_quality_rate_text(per['f2'])}</td>"
                f"<td>{_batches_quality_rate_text(per['jaccard'])}</td>"
                f"<td>{_batches_quality_rate_text(per['fowlkes_mallows'])}</td>"
                f"<td>{per['true_negative']}</td>"
                f"<td>{_batches_quality_rate_text(per['specificity'])}</td>"
                f"<td>{_batches_quality_rate_text(per['negative_predictive_value'])}</td>"
                f"<td>{_batches_quality_rate_text(per['youden_j'])}</td>"
                f"<td>{_batches_quality_rate_text(per['markedness'])}</td>"
                f"<td>{_batches_quality_rate_text(per['positive_likelihood_ratio'])}</td>"
                f"<td>{_batches_quality_rate_text(per['negative_likelihood_ratio'])}</td>"
                f"<td>{_batches_quality_rate_text(per['diagnostic_odds_ratio'])}</td>"
                f"<td>{_batches_quality_rate_text(per['prevalence'])}</td>"
                f"<td>{_batches_quality_rate_text(per['label_bias'])}</td>"
                f"<td>{_batches_quality_rate_text(per['bias_minus_prevalence'])}</td></tr>"
                for per in row["per_label"]
            )
            sections += f"""
            <h2>{esc(row["labeler_name"])}</h2>
            {confusion_summary(row, accuracy)}
            <table><tr><th>Final / predicted</th>{header}</tr>
            {matrix_rows}</table>
            <table><tr><th>Label</th><th>Final (support)</th>
            <th>Predicted</th><th>True positive</th>
            <th>False positive</th><th>False negative</th>
            <th>Precision</th><th>Recall</th><th>F1</th><th>F0.5</th>
            <th>F2</th><th>Jaccard</th>
            <th>Fowlkes-Mallows</th><th>True negative</th>
            <th>Specificity</th>
            <th>Negative predictive value</th>
            <th>Youden's J</th><th>Markedness</th>
            <th>Positive likelihood ratio</th>
            <th>Negative likelihood ratio</th>
            <th>Diagnostic odds ratio</th><th>Prevalence</th>
            <th>Label bias</th>
            <th>Bias minus prevalence</th></tr>{metric_rows}</table>
            """
        if not sections:
            sections = "<p>No labeler is assigned to this batch yet.</p>"
        archived = archived_print_note(batch["archived_at"])
        body = (
            print_head(f"""Confusion matrices: {esc(batch["name"])}""")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/confusion">
Back to Confusion matrices</a>
<a href="/batch/{batch_id}/confusion.csv">
Download this report as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable confusion matrices</h1>
<p>Batch {esc(batch["name"])}.{archived} Each labeler's current
answers against the final label: rows are the final label, columns
what the labeler predicted. Precision for a label is correct
predictions of it over everything predicted as it; recall is correct
predictions over everything whose final label it is; F1 is their
harmonic mean 2PR/(P+R) (scikit-learn f1_score), computed as
2TP/(2TP+FP+FN), and macro F1 is the mean of the defined
per-label F1 values. Median F1 beside it is their middle value
(the mean of the two middle values for an even count;
NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1 Measures
of Location), with the label count beside both. A one-sided label
scores F1 0.0000 and stays in both; F1 is undefined, never 0,
only when the label was neither predicted nor in any final, and
median F1 is undefined when no per-label F1 is defined. Matthews
correlation coefficient (MCC, multiclass form, Gorodkin 2004;
scikit-learn matthews_corrcoef) beside accuracy uses every cell;
it is
undefined, never 0 or 1, when nothing is compared or a single
label appears on either side. Weighted F1 weights each label's F1
by its support (scikit-learn f1_score average='weighted') beside
macro F1; a label with no support carries weight 0, and it is
undefined, never 0, when nothing is compared. F0.5 and F2 per
label are the F-beta scores at beta 0.5 and 2 (scikit-learn
fbeta_score), count form (1+beta^2)TP/((1+beta^2)TP+FP+beta^2
FN), beside F1: beta below 1 weights precision more, beta above
1 weights recall more, and macro F0.5 and macro F2 are the means
of the defined per-label values with the label count; a
one-sided label scores 0.0000 and stays in the mean, and they
are undefined, never 0, only when the label was neither
predicted nor in any final. Jaccard per label
is the plain overlap TP/(TP+FP+FN) (scikit-learn jaccard_score)
beside F1, and macro Jaccard is the mean of the defined per-label
values with the label count; a one-sided label scores 0.0000 and
stays in the mean, and it is undefined, never 0, only when the
label was neither predicted nor in any final. Fowlkes-Mallows
per label is the geometric mean of precision and recall,
TP/sqrt((TP+FP)(TP+FN)) (Fowlkes &amp; Mallows 1983;
scikit-learn fowlkes_mallows_score) beside Jaccard, and macro
Fowlkes-Mallows is the mean of the defined per-label values
with the label count; a one-sided label scores 0.0000 and stays
in the mean, and it is undefined, never 0, only when the label
was neither predicted nor in any final. Specificity per
label is TN/(TN+FP), true negatives over every task whose final
label is not that label (Altman &amp; Bland, BMJ 1994,
doi:10.1136/bmj.308.6943.1552), beside recall, and macro
specificity is the mean of the defined per-label values with the
label count; it is undefined, never 0, when the label was
neither predicted nor in any final or has no final negatives.
Negative predictive value per label is TN/(TN+FN), true
negatives over every task not
predicted as that label (Altman &amp; Bland, BMJ 1994,
doi:10.1136/bmj.309.6947.102), beside specificity, and macro
negative predictive value is the mean of the defined per-label
values with the label count; it is undefined, never 0, when the
label was neither predicted nor in any final or nothing was
predicted away from it.
Youden's J per label is recall + specificity - 1 (Youden 1950,
doi:10.1002/1097-0142(1950)3:1&lt;32::AID-CNCR2820030106&gt;3.0.CO;2-3),
beside specificity, and macro Youden's J is the mean of the
defined per-label values with the label count; it is undefined,
never 0, when recall or specificity is undefined. Markedness
per label is precision + negative predictive value - 1 (Powers
2011, Journal of Machine Learning Technologies 2(1), 37-63),
beside Youden's J, its dual, and macro markedness is the mean
of the defined per-label values with the label count; it is
undefined, never 0, when precision or negative predictive
value is undefined. Prevalence per label is support/compared
and label bias per label is predicted/compared (Powers 2011,
Journal of Machine Learning Technologies 2(1), 37-63), beside
markedness, with bias minus prevalence beside them: positive
when the labeler uses the label more often than finals carry
it. A label in neither marginal is a real 0; undefined, never
0, only when nothing is compared. There is no macro value,
since the shares sum to 1.
Diagnostic odds ratio per label is (TP*TN)/(FP*FN), the ratio
of the positive to the negative likelihood ratio (Glas et al.
2003, doi:10.1016/S0895-4356(03)00177-X), beside the likelihood
ratios, and macro diagnostic odds ratio is the mean of the
defined per-label values with the label count; it is undefined,
never an invented infinity or continuity correction, when the
label was neither predicted nor in any final or FP or FN is 0.
Macro precision beside balanced accuracy is the mean of the
defined per-label precision values (scikit-learn precision_score
average='macro'), with the label count; a label never predicted
is excluded, never scored 0, and it is undefined, never 0, when
no label was predicted. Balanced accuracy
is macro recall
over labels with support (scikit-learn balanced_accuracy_score),
with the averaged label count beside it; undefined, never 0, when
no label has support. G-mean beside balanced accuracy is the
geometric mean of per-label recall over labels with support, the
k-th root of the product of the k recalls (Kubat &amp; Matwin
1997), with the label count beside it; a supported label never
found gives a real 0, and it is undefined, never 0, when no label
has support. No pass/fail band is applied.
Excluded and gold tasks never
enter; tasks with no final yet are not compared.</p>
{sections}
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
