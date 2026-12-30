"""Duplicate-task screens for a batch."""

from ..duplicates import median_similarity_text
from ..store_common import (
    StoreError,
)
from .batches_quality_common import (
    BatchesQualityBaseMixin,
)
from .common import esc
from .print_style import PRINT_SIGN_FOOTER, print_head
from .register_common import archived_print_note


class BatchesQualityDuplicatesPagesMixin(BatchesQualityBaseMixin):
    def duplicates_page(
        self,
        batch_id: int,
        threshold_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        form = f"""
        <p><a href="/batch/{batch_id}">Back to batch</a></p>
        <p>Two tasks are listed when their text similarity (Jaccard
        over normalized word sets: words in both / words in either;
        case and punctuation ignored) is at least a threshold
        <strong>you</strong> choose; there is no default and no
        sourced value. Exact copies score 1. Tasks with no words
        (image-only or punctuation-only) are named as not compared
        and never form a pair. Gold tasks never enter.</p>
        <form method="get" action="/batch/{batch_id}/duplicates">
        <label>Similarity threshold (above 0, at most 1)
        <input name="similarity" value="{esc(threshold_text or "")}"></label>
        <button type="submit">Find duplicates</button></form>
        """
        if threshold_text is None or not threshold_text.strip():
            return self.page(f"Duplicate tasks — {batch['name']}", form, message, error)
        try:
            report = self.store.duplicate_tasks(batch_id, float(threshold_text))
        except (ValueError, StoreError) as exc:
            return self.page(
                f"Duplicate tasks — {batch['name']}",
                form + f"<p>Refused: {esc(str(exc))}</p>",
                message,
                error,
            )
        rows = (
            "".join(
                f"<tr><td>{pair['similarity']:.4f}</td>"
                f'<td><a href="/item/{pair["item_id_a"]}">'
                f"{esc(pair['external_id_a'])}</a></td>"
                f'<td dir="auto">{esc(pair["text_a"][:90])}</td>'
                f'<td><a href="/item/{pair["item_id_b"]}">'
                f"{esc(pair['external_id_b'])}</a></td>"
                f'<td dir="auto">{esc(pair["text_b"][:90])}</td>'
                f"<td>{pair['shared_words']} of {pair['union_words']} words</td></tr>"
                for pair in report["pairs"]
            )
            or '<tr><td colspan="6">No pairs at or above your threshold.</td></tr>'
        )
        not_compared = (
            f"<p>Not compared (no words): {esc(', '.join(report['not_compared']))}.</p>"
            if report["not_compared"]
            else ""
        )
        body = (
            form
            + f"""
        <p>{len(report["pairs"])} pair(s) at or above
        {report["threshold"]:g}, involving {report["tasks_involved"]}
        of {report["tasks_compared"]} compared tasks;
        {median_similarity_text(report)}.
        <a href="/batch/{batch_id}/duplicates.csv?similarity={report["threshold"]:g}">
        Download CSV</a> (threshold on every row).
        <a href="/batch/{batch_id}/duplicates/print?similarity={report["threshold"]:g}">
        Printable sheet</a>.</p>
        {not_compared}
        <table><tr><th>Similarity</th><th>Task A</th><th>Text A</th>
        <th>Task B</th><th>Text B</th><th>Shared</th></tr>{rows}</table>
        """
        )
        return self.page(f"Duplicate tasks — {batch['name']}", body, message, error)

    def duplicates_print_page(
        self, batch_id: int, threshold_text: str | None = None
    ) -> bytes | None:
        """The duplicate pairs as a clean printed sheet: the same
        report as the screen and CSV, no form or navigation.
        Without the lead's chosen threshold it refuses by name,
        like the CSV; there is no default."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        if threshold_text is None or not threshold_text.strip():
            raise StoreError(
                "choose a similarity threshold (?similarity=...) "
                "first; there is no default and no sourced value, "
                "nothing was listed or printed"
            )
        try:
            threshold = float(threshold_text)
        except ValueError:
            raise StoreError(
                f"similarity threshold {threshold_text!r} is not a "
                "number; choose one above 0 and at most 1, nothing "
                "was listed or printed"
            ) from None
        report = self.store.duplicate_tasks(batch_id, threshold)
        rows = (
            "".join(
                f"<tr><td>{pair['similarity']:.4f}</td>"
                f"<td>{esc(pair['external_id_a'])}</td>"
                f'<td dir="auto">{esc(pair["text_a"][:90])}</td>'
                f"<td>{esc(pair['external_id_b'])}</td>"
                f'<td dir="auto">{esc(pair["text_b"][:90])}</td>'
                f"<td>{pair['shared_words']} of {pair['union_words']} "
                "words</td></tr>"
                for pair in report["pairs"]
            )
            or '<tr><td colspan="6">No pairs at or above your threshold.</td></tr>'
        )
        not_compared = (
            f"<p>Not compared (no words): {esc(', '.join(report['not_compared']))}.</p>"
            if report["not_compared"]
            else ""
        )
        archived = archived_print_note(batch["archived_at"])
        chosen = f"{report['threshold']:g}"
        body = (
            print_head(f"""Duplicate tasks: {esc(batch["name"])}""")
            + """<p class="no-print">"""
            + f"""<a href="/batch/{batch_id}/duplicates?similarity={chosen}">
Back to Duplicate tasks</a>
<a href="/batch/{batch_id}/duplicates.csv?similarity={chosen}">
Download these pairs as CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable duplicate tasks</h1>
<p>Batch {esc(batch["name"])}.{archived}
{len(report["pairs"])} pair(s) at or above {chosen}, involving
{report["tasks_involved"]} of {report["tasks_compared"]} compared
tasks; {median_similarity_text(report)}. Similarity is the Jaccard
index over normalized word sets
(words in both / words in either; case and punctuation ignored, so
exact copies score 1). The threshold is the one you chose; there is
no default and no sourced value. Tasks with no words (image-only or
punctuation-only) are named as not compared and never form a pair,
and gold tasks never enter.</p>
{not_compared}
<table><tr><th>Similarity</th><th>Task A</th><th>Text A</th>
<th>Task B</th><th>Text B</th><th>Shared</th></tr>{rows}</table>
"""
            + PRINT_SIGN_FOOTER
        )
        return body.encode()
