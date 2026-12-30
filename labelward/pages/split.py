"""Train/validation/test split screen: shares, seed, and
stratification are declared by the QA lead; nothing is assumed."""

from typing import TYPE_CHECKING, Protocol
from urllib.parse import urlencode

from ..store_batches_types import BatchRow
from ..store_common import StoreError
from ..store_split import SplitReport
from .common import PagesShellContract, esc
from .print_style import print_head
from .register_common import archived_print_note


def _actual_text(report: SplitReport, name: str) -> str:
    """Actual share and its signed difference from the declared
    share in percentage points; undefined on an empty population."""
    actual = report["actual"][name]
    if actual is None:
        return "undefined"
    return f"{actual}%, {report['difference'][name]} points from declared"


def _median_difference_text(report: SplitReport) -> str:
    """Median absolute actual-minus-declared difference.

    The middle of the three splits' absolute differences in
    percentage points, after the NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location. No tolerance
    band is applied; an empty population is undefined, never zero.
    """
    median = report["median_absolute_difference"]
    value = "undefined" if median is None else f"{median} points"
    return (
        f"Median absolute difference from declared: {value} "
        "(the middle of the three splits' absolute differences, "
        "NIST/SEMATECH e-Handbook 1.3.5.1; no tolerance band is "
        "applied)."
    )


def _median_text(report: SplitReport) -> str:
    """Median final tasks per label over the labels present in the
    split population, each label weighted equally (the middle
    per-label count, or the mean of the two middle counts for an
    even number of labels), after the NIST/SEMATECH e-Handbook of
    Statistical Methods, 1.3.5.1 Measures of Location; undefined
    on an empty population, never zero, and no typical per-label
    count is assumed."""
    median = report["median_final_tasks_per_label"]
    return "undefined" if median is None else median


class SplitStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def dataset_split(
        self,
        batch_id: int,
        train_text: str,
        validation_text: str,
        test_text: str,
        seed_text: str,
        stratified_text: str,
    ) -> SplitReport: ...


class SplitPagesMixin(PagesShellContract):
    if TYPE_CHECKING:

        @property
        def store(self) -> SplitStore: ...

    def split_page(
        self,
        batch_id: int,
        train_text: str | None = None,
        validation_text: str | None = None,
        test_text: str | None = None,
        seed_text: str | None = None,
        stratified_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None:
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        result_html = ""
        declared = None not in (
            train_text,
            validation_text,
            test_text,
            seed_text,
            stratified_text,
        )
        if declared:
            try:
                report = self.store.dataset_split(
                    batch_id,
                    train_text or "",
                    validation_text or "",
                    test_text or "",
                    seed_text or "",
                    stratified_text or "",
                )
            except StoreError as exc:
                error = str(exc)
            else:
                per_label: dict[str, dict[str, int]] = {}
                for row in report["rows"]:
                    bucket = per_label.setdefault(row["final_label"], {})
                    bucket[row["split"]] = bucket.get(row["split"], 0) + 1
                label_rows = "".join(
                    f"<tr><td>{esc(label)}</td>"
                    f"<td>{counts.get('train', 0)}</td>"
                    f"<td>{counts.get('validation', 0)}</td>"
                    f"<td>{counts.get('test', 0)}</td></tr>"
                    for label, counts in sorted(per_label.items())
                )
                query = urlencode(
                    {
                        "train": report["train"],
                        "validation": report["validation"],
                        "test": report["test"],
                        "seed": report["seed"],
                        "stratified": report["stratified"],
                    }
                )
                counts = report["counts"]
                train_text_out = f"train {counts['train']}"
                validation_text_out = f"validation {counts['validation']}"
                test_text_out = f"test {counts['test']}"
                result_html = f"""
                <h2>Split</h2>
                <p>{report["population"]} final task(s) split:
                {train_text_out} ({_actual_text(report, "train")}),
                {validation_text_out} ({_actual_text(report, "validation")}),
                {test_text_out} ({_actual_text(report, "test")}).
                {report["unfinished"]} unfinished and
                {report["excluded"]} excluded task(s) are not split.
                Stratified totals may differ slightly from the
                declared shares because each label is allocated
                separately; the actual share of each split and its
                signed difference from the declared share, in
                percentage points, are shown beside each count.
                Median final tasks per label: {_median_text(report)}
                (the middle per-label final count over the labels
                present, each label weighted equally, after the
                NIST/SEMATECH e-Handbook of Statistical Methods,
                1.3.5.1 Measures of Location; undefined when no
                final tasks are split, and no typical per-label
                count is assumed).
                {_median_difference_text(report)}</p>
                <table><tr><th>Final label</th><th>Train</th>
                <th>Validation</th><th>Test</th></tr>
                {label_rows}</table>
                <p><a href="/batch/{batch_id}/split.csv?{esc(query)}">
                Export split CSV</a>
                · <a href="/batch/{batch_id}/split/print?{esc(query)}">
                Printable dataset split</a> sheet.</p>
                """
        yes_checked = " checked" if stratified_text == "yes" else ""
        no_checked = " checked" if stratified_text == "no" else ""
        body = f"""
        <p><a href="/batch/{batch_id}">Back to batch
        {esc(batch["name"])}</a></p>
        <p>Split this batch's final tasks into train, validation,
        and test. Declare the three shares (percents adding up to
        100), a seed, and whether the split is stratified by final
        label. The program assumes none of these. Counts use the
        largest-remainder method; which tasks land where follows
        SHA-256 of seed:batch:task id, so the same declared inputs
        on the same finals reproduce the same split.</p>
        <form method="get" action="/batch/{batch_id}/split">
          <p><label>Train percent
          <input name="train" value="{esc(train_text or "")}"
          required></label>
          <label>Validation percent
          <input name="validation"
          value="{esc(validation_text or "")}" required></label>
          <label>Test percent
          <input name="test" value="{esc(test_text or "")}"
          required></label></p>
          <p><label>Seed
          <input name="seed" value="{esc(seed_text or "")}"
          required></label></p>
          <p>Stratified by final label?
          <label><input type="radio" name="stratified" value="yes"
          {yes_checked}> Yes</label>
          <label><input type="radio" name="stratified" value="no"
          {no_checked}> No</label></p>
          <p><button type="submit">Split</button></p>
        </form>
        {result_html}
        """
        return self.page(f"Dataset split — {batch['name']}", body, message, error)

    def split_print_page(
        self,
        batch_id: int,
        train_text: str | None = None,
        validation_text: str | None = None,
        test_text: str | None = None,
        seed_text: str | None = None,
        stratified_text: str | None = None,
    ) -> bytes | None:
        """The dataset split as a clean printed sheet: the same
        split as the screen and CSV, no form or navigation. No
        share, seed, or stratification is invented: without them
        it refuses by name, like the CSV. An archived batch
        prints named archived, and shares of an empty population
        are undefined, never zero."""
        batch = self.store.get_batch(batch_id)
        if not batch:
            return None
        declared = (train_text, validation_text, test_text, seed_text, stratified_text)
        if any(value is None for value in declared):
            raise StoreError(
                "declare train, validation, and test percents, a "
                "seed, and stratified yes/no first; there is no default"
            )
        report = self.store.dataset_split(
            batch_id,
            train_text or "",
            validation_text or "",
            test_text or "",
            seed_text or "",
            stratified_text or "",
        )
        population = report["population"]

        def share(name: str) -> str:
            return _actual_text(report, name)

        per_label: dict[str, dict[str, int]] = {}
        for row in report["rows"]:
            bucket = per_label.setdefault(row["final_label"], {})
            bucket[row["split"]] = bucket.get(row["split"], 0) + 1
        label_rows = "".join(
            f"<tr><td>{esc(label)}</td>"
            f"<td>{counts.get('train', 0)}</td>"
            f"<td>{counts.get('validation', 0)}</td>"
            f"<td>{counts.get('test', 0)}</td></tr>"
            for label, counts in sorted(per_label.items())
        )
        if not label_rows:
            label_rows = '<tr><td colspan="4">No final tasks to split.</td></tr>'
        archived = archived_print_note(batch["archived_at"])
        stratified = (
            "stratified by final label"
            if report["stratified"] == "yes"
            else "not stratified"
        )
        query = urlencode(
            {
                "train": report["train"],
                "validation": report["validation"],
                "test": report["test"],
                "seed": report["seed"],
                "stratified": report["stratified"],
            }
        )
        body = (
            print_head(f"Dataset split sheet: {esc(batch['name'])}", "56rem")
            + f"""<p class="no-print"><a href="/batch/{batch_id}/split?{esc(query)}">
Back to dataset split</a>
<a href="/batch/{batch_id}/split.csv?{esc(query)}">
Export split CSV</a>
Use your browser's print command for a paper or PDF copy; this line
does not print.</p>
<h1>Printable dataset split</h1>
<p>Batch {esc(batch["name"])}.{archived}
{population} final task(s) split at the declared shares
train {esc(report["train"])}%, validation
{esc(report["validation"])}%, test {esc(report["test"])}%,
seed {esc(report["seed"])}, {stratified}:
train {report["counts"]["train"]} ({share("train")}),
validation {report["counts"]["validation"]} ({share("validation")}),
test {report["counts"]["test"]} ({share("test")}).
{report["unfinished"]} unfinished and {report["excluded"]}
excluded task(s) are not split, and gold tasks never enter.
Median final tasks per label: {_median_text(report)} (the middle
per-label final count over the labels present, each label
weighted equally, after the NIST/SEMATECH e-Handbook of
Statistical Methods, 1.3.5.1 Measures of Location; undefined
when no final tasks are split, and no typical per-label count
is assumed).
Counts use the largest-remainder method; which tasks land where
follows SHA-256 of seed:batch:task id, so the same declared
inputs on the same finals reproduce the same split. The program
assumes no share, seed, or stratification.
{_median_difference_text(report)}</p>
<table><tr><th>Final label</th><th>Train</th>
<th>Validation</th><th>Test</th></tr>
{label_rows}</table>
<div class="sign"><div>prepared</div><div>reviewed</div></div>
</body></html>"""
        )
        return body.encode()
