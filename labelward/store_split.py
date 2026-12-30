"""Train/validation/test split of a batch's final tasks.

The population is tasks with a final result that are not excluded;
gold tasks never enter it (list_items excludes them centrally, and
the delivery signature is built from that list). Unfinished and
excluded tasks are counted and named, never split. Shares, seed,
and stratification are the QA lead's declared choices.
"""

import io
from decimal import Decimal
from fractions import Fraction
from typing import TYPE_CHECKING, Protocol, TypedDict

from .csv_writer import csv_writer
from .dataset_split import SPLIT_NAMES, assign, parse_shares
from .store_batches_types import BatchRow
from .store_common import StoreError, _csv_cell
from .store_contract import StoreContract
from .store_delivery_types import SignatureEntry


class SplitRow(TypedDict):
    external_id: str
    final_label: str
    split: str


class SplitReport(TypedDict):
    population: int
    unfinished: int
    excluded: int
    counts: dict[str, int]
    median_final_tasks_per_label: str | None
    actual: dict[str, str | None]
    difference: dict[str, str | None]
    median_absolute_difference: str | None
    rows: list[SplitRow]
    train: str
    validation: str
    test: str
    seed: str
    stratified: str


class _SplitStore(Protocol):
    def get_batch(self, batch_id: int) -> BatchRow | None: ...

    def delivery_signature(self, batch_id: int) -> list[SignatureEntry]: ...


class StoreSplitMixin(StoreContract):
    if TYPE_CHECKING:
        store: _SplitStore

        def delivery_signature(self, batch_id: int) -> list[SignatureEntry]: ...

    def dataset_split(
        self,
        batch_id: int,
        train_text: str,
        validation_text: str,
        test_text: str,
        seed_text: str,
        stratified_text: str,
    ) -> SplitReport:
        if self.get_batch(batch_id) is None:
            raise StoreError(f"batch {batch_id} does not exist")
        shares = parse_shares(train_text, validation_text, test_text)
        seed = seed_text.strip()
        if not seed:
            raise StoreError(
                "seed is blank; write the seed you declare so the "
                "split can be reproduced"
            )
        stratified_word = stratified_text.strip().lower()
        if stratified_word not in ("yes", "no"):
            raise StoreError(
                "choose whether the split is stratified by final "
                "label (yes or no); there is no default"
            )
        labelled: list[tuple[str, str]] = []
        unfinished = 0
        excluded = 0
        for entry in self.delivery_signature(batch_id):
            if entry["excluded"]:
                excluded += 1
            elif entry["final_label"] is not None or entry["final_annotations"]:
                labelled.append(
                    (
                        entry["external_id"],
                        entry["final_label"] or "(boxes)",
                    )
                )
            else:
                unfinished += 1
        assignment = assign(seed, batch_id, labelled, shares, stratified_word == "yes")
        rows: list[SplitRow] = [
            {
                "external_id": external_id,
                "final_label": label,
                "split": assignment[external_id],
            }
            for external_id, label in sorted(labelled)
        ]
        counts = {
            name: sum(1 for row in rows if row["split"] == name) for name in SPLIT_NAMES
        }
        # Median final tasks per label over the labels present in
        # the split population, each label weighted equally: the
        # middle per-label count, or the mean of the two middle
        # counts for an even number of labels, after the
        # NIST/SEMATECH e-Handbook of Statistical Methods, 1.3.5.1
        # Measures of Location. An empty population has no median:
        # undefined, never zero. No typical per-label count is
        # sourced, so none is applied.
        per_label: dict[str, int] = {}
        for _external_id, label in labelled:
            per_label[label] = per_label.get(label, 0) + 1
        ordered = sorted(per_label.values())
        if not ordered:
            median_final_tasks_per_label = None
        else:
            middle = len(ordered) // 2
            if len(ordered) % 2:
                median = Fraction(ordered[middle])
            else:
                median = Fraction(ordered[middle - 1] + ordered[middle], 2)
            exact_median = Decimal(median.numerator) / Decimal(median.denominator)
            median_final_tasks_per_label = str(exact_median.quantize(Decimal("0.01")))
        # Actual share of the population beside the declared share, and
        # the difference in percentage points (actual minus declared).
        # Stratified allocation runs per label, so the two can differ;
        # an empty population is undefined, never zero. No tolerance
        # band is invented: the signed difference is shown as it is.
        actual: dict[str, str | None] = {}
        difference: dict[str, str | None] = {}
        absolute_differences: list[Decimal] = []
        for name, declared in zip(SPLIT_NAMES, shares, strict=True):
            if not labelled:
                actual[name] = None
                difference[name] = None
                continue
            exact = Decimal(counts[name]) * 100 / Decimal(len(labelled))
            actual[name] = str(exact.quantize(Decimal("0.01")))
            exact_points = exact - declared
            absolute_differences.append(abs(exact_points))
            points = exact_points.quantize(Decimal("0.01"))
            difference[name] = f"{points:+.2f}" if points else "0.00"
        # The median absolute difference is the middle of the three
        # splits' absolute actual-minus-declared differences, in
        # percentage points (NIST/SEMATECH e-Handbook 1.3.5.1). It
        # summarizes the typical landing distance without applying
        # any tolerance band; an empty population is undefined.
        median_absolute_difference = (
            str(sorted(absolute_differences)[1].quantize(Decimal("0.01")))
            if absolute_differences
            else None
        )
        return {
            "population": len(labelled),
            "unfinished": unfinished,
            "excluded": excluded,
            "counts": counts,
            "median_final_tasks_per_label": median_final_tasks_per_label,
            "actual": actual,
            "difference": difference,
            "median_absolute_difference": median_absolute_difference,
            "rows": rows,
            "train": train_text.strip(),
            "validation": validation_text.strip(),
            "test": test_text.strip(),
            "seed": seed,
            "stratified": stratified_word,
        }

    def dataset_split_csv(
        self,
        batch_id: int,
        train_text: str,
        validation_text: str,
        test_text: str,
        seed_text: str,
        stratified_text: str,
    ) -> str:
        report = self.dataset_split(
            batch_id,
            train_text,
            validation_text,
            test_text,
            seed_text,
            stratified_text,
        )
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "external_id",
                "final_label",
                "split",
                "train_percent",
                "validation_percent",
                "test_percent",
                "seed",
                "stratified",
                "actual_train_percent",
                "actual_validation_percent",
                "actual_test_percent",
                "train_difference_points",
                "validation_difference_points",
                "test_difference_points",
                "median_absolute_difference_points",
                "median_final_tasks_per_label",
            ]
        )
        for row in report["rows"]:
            writer.writerow(
                [
                    _csv_cell(row["external_id"]),
                    _csv_cell(row["final_label"]),
                    row["split"],
                    report["train"],
                    report["validation"],
                    report["test"],
                    _csv_cell(report["seed"]),
                    report["stratified"],
                    report["actual"]["train"] or "",
                    report["actual"]["validation"] or "",
                    report["actual"]["test"] or "",
                    report["difference"]["train"] or "",
                    report["difference"]["validation"] or "",
                    report["difference"]["test"] or "",
                    report["median_absolute_difference"] or "",
                    report["median_final_tasks_per_label"] or "",
                ]
            )
        return out.getvalue()
