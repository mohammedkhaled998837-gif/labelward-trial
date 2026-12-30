"""Triage, aging, balance, drift, uncertainty, and duplicate reports."""

from decimal import Decimal

from .adjudication_aging import (
    AgingReport,
    aging_csv,
    aging_report,
    checked_as_of,
    checked_max_wait,
)
from .balance import BalanceReport, balance_csv, balance_report, parse_targets
from .drift import DriftReport, drift_csv, drift_report
from .duplicates import DuplicateReport, duplicate_report, duplicates_csv
from .store_common import StoreError, typed_id
from .store_quality_base import StoreQualityBaseMixin
from .triage import TriageReport, checked_criterion, triage_csv, triage_report
from .uncertainty import (
    TaskPrediction,
    UncertaintyReport,
    parse_threshold,
    uncertainty_csv,
    uncertainty_report,
)


class StoreQualityQueuesMixin(StoreQualityBaseMixin):
    def disagreement_triage(
        self, batch_id: int, criterion: str | None = None
    ) -> TriageReport:
        """Blocking disagreements, ordered only by the lead's choice."""
        return triage_report(self.quality(batch_id), checked_criterion(criterion))

    def disagreement_triage_csv(
        self, batch_id: int, criterion: str | None = None
    ) -> str:
        """The triage queue as CSV; refuses without a chosen order."""
        return triage_csv(self.disagreement_triage(batch_id, criterion))

    def adjudication_aging(
        self,
        batch_id: int,
        as_of_text: str | None = None,
        max_wait_text: str | None = None,
    ) -> AgingReport:
        """Blocking disagreements aged at the lead's as-of date,
        judged only against a maximum wait she enters."""
        return aging_report(
            self.quality(batch_id),
            checked_as_of(as_of_text),
            checked_max_wait(max_wait_text),
        )

    def adjudication_aging_csv(
        self,
        batch_id: int,
        as_of_text: str | None = None,
        max_wait_text: str | None = None,
    ) -> str:
        """The aged queue as CSV; refuses without an as-of date."""
        return aging_csv(self.adjudication_aging(batch_id, as_of_text, max_wait_text))

    def label_balance(
        self, batch_id: int, targets_text: str | None = None
    ) -> BalanceReport:
        """Final distribution, compared only to entered targets."""
        return balance_report(self.quality(batch_id), parse_targets(targets_text))

    def label_balance_csv(self, batch_id: int, targets_text: str | None = None) -> str:
        """The balance comparison as CSV; refuses without targets."""
        return balance_csv(self.label_balance(batch_id, targets_text))

    def label_drift(self, batch_id: int, other_text: str | None = None) -> DriftReport:
        """Final distribution drift vs another batch the lead chooses.

        No default pairing: a missing, non-numeric, unknown, or
        same-batch choice is refused by name and nothing is
        compared or exported.
        """
        batch = self.get_batch(batch_id)
        if batch is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        if other_text is None or not other_text.strip():
            raise StoreError(
                "choose the other batch first; there is no default "
                "pairing and nothing was compared or exported"
            )
        try:
            other_id = typed_id(other_text, "other batch")
        except StoreError as refused:
            message = str(refused).removesuffix("; nothing was saved")
            raise StoreError(f"{message}; nothing was compared or exported") from None
        if other_id == batch_id:
            raise StoreError(
                f"other batch {other_id} is this batch itself; choose "
                "a different batch, nothing was compared or exported"
            )
        other = self.get_batch(other_id)
        if other is None:
            raise StoreError(
                f"other batch {other_id} not found; nothing was compared or exported"
            )
        return drift_report(
            batch["name"],
            balance_report(self.quality(batch_id), None),
            other["name"],
            balance_report(self.quality(other_id), None),
        )

    def label_drift_csv(self, batch_id: int, other_text: str | None = None) -> str:
        """The drift comparison as CSV; refuses without a choice."""
        return drift_csv(self.label_drift(batch_id, other_text))

    def uncertainty_queue(
        self, batch_id: int, threshold_text: str | None = None
    ) -> UncertaintyReport:
        """Least-confident predicted tasks, at the lead's threshold.

        Predictions are stored apart from labeler work and never
        enter agreement or finals. Per task the lowest scored
        prediction decides. Gold never enters list_items.
        """
        if self.get_batch(batch_id) is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        threshold = parse_threshold(threshold_text)
        best: dict[int, TaskPrediction] = {}
        for item in self.list_items(batch_id):
            best[item["id"]] = {
                "item_id": item["id"],
                "external_id": item["external_id"],
                "text": item["text"] or "",
                "predicted_label": "",
                "model_version": "",
                "confidence": None,
                "has_prediction": False,
            }
        for row in self.db.execute(
            "SELECT item_id, model_version, predicted_label, confidence "
            "FROM predictions WHERE batch_id = ? ORDER BY id",
            (batch_id,),
        ):
            task = best.get(int(row["item_id"]))
            if task is None:
                continue
            task["has_prediction"] = True
            if row["confidence"] is None:
                continue
            confidence = Decimal(str(row["confidence"]))
            if task["confidence"] is None or confidence < task["confidence"]:
                task["confidence"] = confidence
                task["predicted_label"] = str(row["predicted_label"])
                task["model_version"] = str(row["model_version"])
        return uncertainty_report(list(best.values()), threshold)

    def uncertainty_queue_csv(
        self, batch_id: int, threshold_text: str | None = None
    ) -> str:
        """The uncertainty queue as CSV; refuses without a threshold."""
        return uncertainty_csv(self.uncertainty_queue(batch_id, threshold_text))

    def duplicate_tasks(self, batch_id: int, threshold: float | str) -> DuplicateReport:
        """Duplicate/near-duplicate pairs at the lead's threshold.

        Real tasks only (gold never enters list_items); the
        threshold has no default.
        """
        if self.get_batch(batch_id) is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        return duplicate_report(self.list_items(batch_id), threshold)

    def duplicate_tasks_csv(self, batch_id: int, threshold: float | str) -> str:
        return duplicates_csv(self.duplicate_tasks(batch_id, threshold))
