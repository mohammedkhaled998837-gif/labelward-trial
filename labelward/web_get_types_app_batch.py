"""Batch quality and record app surface for GET routing."""

from typing import Protocol


class _GetAppBatch(Protocol):
    """Batch quality and record app surface for GET routing."""

    def disagreements_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def disagreements_print_page(self, batch_id: int) -> bytes | None: ...

    def quality_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def quality_print_page(self, batch_id: int) -> bytes | None: ...

    def triage_page(
        self,
        batch_id: int,
        order_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def triage_print_page(
        self, batch_id: int, order_text: str | None = None
    ) -> bytes | None: ...

    def duplicates_page(
        self,
        batch_id: int,
        threshold_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def duplicates_print_page(
        self, batch_id: int, threshold_text: str | None = None
    ) -> bytes | None: ...

    def confusion_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def confusion_print_page(self, batch_id: int) -> bytes | None: ...

    def throughput_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def throughput_print_page(self, batch_id: int) -> bytes | None: ...

    def error_trend_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def error_trend_print_page(self, batch_id: int) -> bytes | None: ...

    def boxes_page(
        self,
        batch_id: int,
        threshold_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def boxes_print_page(self, batch_id: int, threshold: float) -> bytes | None: ...

    def iou_review_page(
        self,
        batch_id: int,
        threshold_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def iou_review_print_page(
        self, batch_id: int, threshold: float
    ) -> bytes | None: ...

    def balance_page(
        self,
        batch_id: int,
        targets_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def balance_print_page(
        self, batch_id: int, targets_text: str | None = None
    ) -> bytes | None: ...

    def assignment_fairness_page(
        self,
        batch_id: int,
        targets_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def assignment_fairness_print_page(
        self, batch_id: int, targets_text: str | None = None
    ) -> bytes | None: ...

    def client_feedback_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def client_feedback_print_page(self, batch_id: int) -> bytes | None: ...

    def rework_queue_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def rework_queue_print_page(self, batch_id: int) -> bytes | None: ...

    def calibration_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def calibration_print_page(self, batch_id: int) -> bytes | None: ...

    def quality_gate_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def quality_gate_print_page(self, batch_id: int) -> bytes | None: ...

    def delivery_checklist_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def delivery_print_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def guideline_version_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def guideline_version_print_page(self, batch_id: int) -> bytes | None: ...

    def batch_archive_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def batch_archive_print_page(self, batch_id: int) -> bytes | None: ...

    def pairs_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def pairs_print_page(self, batch_id: int) -> bytes | None: ...

    def fleiss_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def fleiss_print_page(self, batch_id: int) -> bytes | None: ...

    def label_agreement_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def label_agreement_print_page(self, batch_id: int) -> bytes | None: ...

    def adjudication_aging_page(
        self,
        batch_id: int,
        as_of_text: str | None = None,
        max_wait_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def adjudication_aging_print_page(
        self,
        batch_id: int,
        as_of_text: str | None = None,
        max_wait_text: str | None = None,
    ) -> bytes | None: ...

    def drift_page(
        self,
        batch_id: int,
        other_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def drift_print_page(
        self, batch_id: int, other_text: str | None = None
    ) -> bytes | None: ...

    def revisions_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def revisions_print_page(self, batch_id: int) -> bytes | None: ...

    def cost_per_task_page(
        self,
        batch_id: int,
        statement_ids: list[int] | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def cost_per_task_print_page(
        self, batch_id: int, statement_ids: list[int]
    ) -> bytes | None: ...

    def uncertainty_page(
        self,
        batch_id: int,
        threshold_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def uncertainty_print_page(
        self, batch_id: int, threshold_text: str | None = None
    ) -> bytes | None: ...

    def time_outliers_page(
        self,
        batch_id: int,
        factor_text: str | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def deliver_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def gold_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def gold_difficulty_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def gold_difficulty_print_page(self, batch_id: int) -> bytes | None: ...

    def gold_coverage_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def gold_coverage_print_page(self, batch_id: int) -> bytes | None: ...

    def gold_print_page(self, batch_id: int) -> bytes | None: ...

    def labeler_print_page(self, labeler_id: int) -> bytes | None: ...

    def labeler_print_csv(self, labeler_id: int) -> bytes | None: ...

    def labeler_queue_print_page(self, labeler_id: int) -> bytes | None: ...

    def labeler_queue_csv(self, labeler_id: int) -> str | None: ...

    def batch_summary_print_page(self, batch_id: int) -> bytes | None: ...

    def batch_summary_csv(self, batch_id: int) -> bytes | None: ...

    def item_page(
        self,
        item_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def item_print_page(self, item_id: int) -> bytes | None: ...

    def item_csv(self, item_id: int) -> str | None: ...

    def item_history_print_page(self, item_id: int) -> bytes | None: ...

    def item_history_csv(self, item_id: int) -> str | None: ...

    def capacity_page(
        self,
        batch_id: int,
        start_text: str | None = None,
        rates: dict[int, str] | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def capacity_print_page(
        self,
        batch_id: int,
        start_text: str | None = None,
        rates: dict[int, str] | None = None,
    ) -> bytes | None: ...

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
    ) -> bytes | None: ...

    def split_print_page(
        self,
        batch_id: int,
        train_text: str | None = None,
        validation_text: str | None = None,
        test_text: str | None = None,
        seed_text: str | None = None,
        stratified_text: str | None = None,
    ) -> bytes | None: ...

    def review_sample_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def review_sample_print_page(
        self, batch_id: int, sample_id: int
    ) -> bytes | None: ...

    def assignment_page(
        self,
        assignment_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def assignment_print_page(self, assignment_id: int) -> bytes | None: ...

    def assignment_csv(self, assignment_id: int) -> str | None: ...

    def time_outliers_print_page(
        self, batch_id: int, factor_text: str | None = None
    ) -> bytes | None: ...

    def delivery_checklist_print_page(self, batch_id: int) -> bytes | None: ...

    def review_sla_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def review_sla_print_page(self, batch_id: int) -> bytes | None: ...

    def span_review_page(
        self,
        batch_id: int,
        message: str | None = None,
        error: str | None = None,
    ) -> bytes | None: ...

    def span_review_print_page(self, batch_id: int) -> bytes | None: ...

    def batch_assignments_print_page(self, batch_id: int) -> bytes | None: ...

    def batch_assignments_csv(self, batch_id: int) -> str | None: ...

    def delivery_plan_print_page(self, batch_id: int) -> bytes | None: ...

    def delivery_plan_csv(self, batch_id: int) -> str | None: ...

    def review_samples_print_page(self, batch_id: int) -> bytes | None: ...

    def review_samples_csv(self, batch_id: int) -> str | None: ...
