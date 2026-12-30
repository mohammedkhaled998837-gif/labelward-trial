"""The App: every page mixin composed, plus its store and lock."""

import secrets
import threading

from .observability import Metrics, ensure_logging
from .pages.acceptance_decisions_print import (
    AcceptanceDecisionsPrintPagesMixin,
)
from .pages.accepted_singles_print import AcceptedSinglesPrintPagesMixin
from .pages.adjudication_aging import AdjudicationAgingPagesMixin
from .pages.adjudications_print import AdjudicationsPrintPagesMixin
from .pages.all_acceptance_decisions_print import (
    AllAcceptanceDecisionsPrintPagesMixin,
)
from .pages.all_accepted_singles_print import (
    AllAcceptedSinglesPrintPagesMixin4063,
)
from .pages.all_adjudication_aging_print import (
    AllAdjudicationAgingPrintPagesMixin4075,
)
from .pages.all_adjudication_decisions_print import (
    AllAdjudicationDecisionsPrintPagesMixin,
)
from .pages.all_assignments_print import AllAssignmentsPrintPagesMixin4054
from .pages.all_batch_archive_decisions_print import (
    AllBatchArchiveDecisionsPrintPagesMixin4044,
)
from .pages.all_batch_identity_decisions_print import (
    AllBatchIdentityDecisionsPrintPagesMixin4040,
)
from .pages.all_deliveries_print import AllDeliveriesPrintPagesMixin4046
from .pages.all_events_print import AllEventsPrintPagesMixin4064
from .pages.all_exclusion_decisions_print import (
    AllExclusionDecisionsPrintPagesMixin4008,
)
from .pages.all_final_corrections_print import (
    AllFinalCorrectionsPrintPagesMixin,
)
from .pages.all_gold_decisions_print import (
    AllGoldDecisionsPrintPagesMixin4025,
)
from .pages.all_gold_tasks_print import AllGoldTasksPrintPagesMixin4068
from .pages.all_instruction_attachment_decisions_print import (
    AllInstructionAttachmentDecisionsPrintPagesMixin4055,
)
from .pages.all_label_change_decisions_print import (
    AllLabelChangeDecisionsPrintPagesMixin4030,
)
from .pages.all_quality_bar_decisions_print import (
    AllQualityBarDecisionsPrintPagesMixin4035,
)
from .pages.all_reassignment_decisions_print import (
    AllReassignmentDecisionsPrintPagesMixin4020,
)
from .pages.all_remaining_work_print import (
    AllRemainingWorkPrintPagesMixin4061,
)
from .pages.all_review_verdict_decisions_print import (
    AllReviewVerdictDecisionsPrintPagesMixin4013,
)
from .pages.all_rework_note_decisions_print import (
    AllReworkNoteDecisionsPrintPagesMixin4038,
)
from .pages.all_sample_decisions_print import (
    AllSampleDecisionsPrintPagesMixin4024,
)
from .pages.all_send_back_decisions_print import (
    AllSendBackDecisionsPrintPagesMixin4000,
)
from .pages.all_withdrawn_label_decisions_print import (
    AllWithdrawnLabelDecisionsPrintPagesMixin4014,
)
from .pages.archive_history_print import ArchiveHistoryPrintPagesMixin
from .pages.archives_print import ArchivesPrintPagesMixin
from .pages.assignment_fairness import AssignmentFairnessPagesMixin
from .pages.backup import BackupPagesMixin
from .pages.backup_decisions_print import BackupDecisionsPrintPagesMixin
from .pages.batch_archive import BatchArchivePagesMixin
from .pages.batch_assignments_print import BatchAssignmentsPrintPagesMixin
from .pages.batch_compare import BatchComparePagesMixin
from .pages.batch_instructions_print import BatchInstructionsPrintPagesMixin
from .pages.batch_name_print import BatchNamePrintPagesMixin
from .pages.batch_project_print import BatchProjectPrintPagesMixin
from .pages.batches import BatchesPagesMixin
from .pages.calibration import CalibrationPagesMixin
from .pages.calibration_decisions_print import (
    CalibrationDecisionsPrintPagesMixin3957,
)
from .pages.cause_categories_print import CauseCategoriesPrintPagesMixin
from .pages.cause_category_changes_print import (
    CauseCategoryChangesPrintPagesMixin,
)
from .pages.cause_decisions_print import CauseDecisionsPrintPagesMixin
from .pages.cleared_verdicts_print import ClearedVerdictsPrintPagesMixin
from .pages.client_feedback import ClientFeedbackPagesMixin
from .pages.client_feedback_decisions_print import (
    ClientFeedbackDecisionsPrintPagesMixin,
)
from .pages.dashboard import DashboardPagesMixin
from .pages.deleted_batches_print import DeletedBatchesPrintPagesMixin
from .pages.delivery_checklist import DeliveryChecklistPagesMixin
from .pages.delivery_checklist_decisions_print import (
    DeliveryChecklistDecisionsPrintPagesMixin,
)
from .pages.delivery_history_print import DeliveryHistoryPrintPagesMixin
from .pages.delivery_plan_print import DeliveryPlanPrintPagesMixin
from .pages.delivery_print import DeliveryPrintPagesMixin
from .pages.events_print import EventsPrintPagesMixin
from .pages.exclusions_print import ExclusionsPrintPagesMixin
from .pages.final_corrections_print import FinalCorrectionsPrintPagesMixin
from .pages.fiscal_print import FiscalPrintPagesMixin
from .pages.fleiss import FleissPagesMixin
from .pages.gold_events_print import GoldEventsPrintPagesMixin
from .pages.gold_tasks_print import GoldTasksPrintPagesMixin
from .pages.guide import GuidePagesMixin
from .pages.guideline_decisions_print import (
    GuidelineDecisionsPrintPagesMixin,
)
from .pages.guideline_version import GuidelineVersionPagesMixin
from .pages.handover import HandoverPagesMixin
from .pages.handover_decisions_print import (
    HandoverDecisionsPrintPagesMixin,
)
from .pages.handover_open_items_print import (
    HandoverOpenItemsPrintPagesMixin,
)
from .pages.instruction_decisions_print import (
    InstructionDecisionsPrintPagesMixin,
)
from .pages.instructions_history_print import (
    InstructionsHistoryPrintPagesMixin,
)
from .pages.issued_reports_print import IssuedReportsPrintPagesMixin
from .pages.item_history_print import ItemHistoryPrintPagesMixin
from .pages.item_note_decisions_print import (
    ItemNoteDecisionsPrintPagesMixin,
)
from .pages.item_notes import ItemNotesPagesMixin
from .pages.label_agreement import LabelAgreementPagesMixin
from .pages.label_set_print import LabelSetPrintPagesMixin
from .pages.labeler_load import LabelerLoadPagesMixin
from .pages.labeler_merge_decisions_print import (
    LabelerMergeDecisionsPrintPagesMixin,
)
from .pages.labeler_merges_print import LabelerMergesPrintPagesMixin
from .pages.labeler_queue_print import LabelerQueuePrintPagesMixin
from .pages.labeler_status_history_print import (
    LabelerStatusHistoryPrintPagesMixin,
)
from .pages.labelers import LabelersPagesMixin
from .pages.month_batches_print import MonthBatchesPrintPagesMixin
from .pages.month_corrections_print import MonthCorrectionsPrintPagesMixin
from .pages.month_labelers_print import MonthLabelersPrintPagesMixin
from .pages.month_pooled_print import MonthPooledPrintPagesMixin
from .pages.month_projects_print import MonthProjectsPrintPagesMixin
from .pages.name_swaps_print import NameSwapsPrintPagesMixin
from .pages.payout import PayoutPagesMixin
from .pages.periods import PeriodsPagesMixin
from .pages.periods_print import PeriodsPrintPagesMixin
from .pages.previous_answers_print import PreviousAnswersPrintPagesMixin
from .pages.project_history_print import ProjectHistoryPrintPagesMixin
from .pages.projects import ProjectsPagesMixin
from .pages.quality_bar_print import QualityBarPrintPagesMixin
from .pages.quality_gate import QualityGatePagesMixin
from .pages.quality_gate_decisions_print import (
    QualityGateDecisionsPrintPagesMixin,
)
from .pages.quiz import QuizPagesMixin
from .pages.quiz_decisions_print import QuizDecisionsPrintPagesMixin
from .pages.reassigned_assignments_print import (
    ReassignedAssignmentsPrintPagesMixin,
)
from .pages.recalled_send_backs_print import RecalledSendBacksPrintPagesMixin
from .pages.removed_assignments_print import RemovedAssignmentsPrintPagesMixin
from .pages.restored_gold_print import RestoredGoldPrintPagesMixin
from .pages.review_sample import ReviewSamplePagesMixin
from .pages.review_sla import ReviewSlaPagesMixin
from .pages.review_sla_decisions_print import (
    ReviewSlaDecisionsPrintPagesMixin3973,
)
from .pages.review_verdicts_print import ReviewVerdictsPrintPagesMixin
from .pages.rework_note_edits_print import ReworkNoteEditsPrintPagesMixin
from .pages.rework_queue import ReworkQueuePagesMixin
from .pages.rework_queue_decisions_print import (
    ReworkQueueDecisionsPrintPagesMixin,
)
from .pages.sample_cancellations_print import (
    SampleCancellationsPrintPagesMixin,
)
from .pages.sample_draws_print import SampleDrawsPrintPagesMixin
from .pages.send_backs_print import SendBacksPrintPagesMixin
from .pages.span_review import SpanReviewPagesMixin
from .pages.span_review_decisions_print import (
    SpanReviewDecisionsPrintPagesMixin,
)
from .pages.training_decisions_print import (
    TrainingDecisionsPrintPagesMixin,
)
from .pages.training_print import TrainingPrintPagesMixin
from .pages.undone_acceptances_print import UndoneAcceptancesPrintPagesMixin
from .pages.undone_adjudications_print import (
    UndoneAdjudicationsPrintPagesMixin,
)
from .pages.wage_entry_decisions_print import (
    WageEntryDecisionsPrintPagesMixin,
)
from .pages.wage_statement_decisions_print import (
    WageStatementDecisionsPrintPagesMixin,
)
from .pages.wages import WagesPagesMixin
from .pages.withdrawn_labels_print import WithdrawnLabelsPrintPagesMixin
from .pages.workload import WorkloadPagesMixin
from .pages.year_archive_decisions_print import (
    YearArchiveDecisionsPrintPagesMixin,
)
from .store import Store
from .web_http import _Lock


class App(
    DashboardPagesMixin,
    LabelersPagesMixin,
    ProjectsPagesMixin,
    PeriodsPagesMixin,
    PeriodsPrintPagesMixin,
    BatchesPagesMixin,
    GuidePagesMixin,
    BackupPagesMixin,
    BackupDecisionsPrintPagesMixin,
    ReviewSamplePagesMixin,
    WagesPagesMixin,
    QuizPagesMixin,
    QuizDecisionsPrintPagesMixin,
    WorkloadPagesMixin,
    FleissPagesMixin,
    LabelAgreementPagesMixin,
    AssignmentFairnessPagesMixin,
    DeliveryChecklistPagesMixin,
    DeliveryChecklistDecisionsPrintPagesMixin,
    DeliveryPrintPagesMixin,
    DeliveryHistoryPrintPagesMixin,
    DeliveryPlanPrintPagesMixin,
    HandoverPagesMixin,
    ClientFeedbackPagesMixin,
    ClientFeedbackDecisionsPrintPagesMixin,
    BatchArchivePagesMixin,
    ItemNotesPagesMixin,
    ItemNoteDecisionsPrintPagesMixin,
    GuidelineDecisionsPrintPagesMixin,
    RecalledSendBacksPrintPagesMixin,
    SendBacksPrintPagesMixin,
    ReworkQueuePagesMixin,
    ReworkQueueDecisionsPrintPagesMixin,
    QualityGatePagesMixin,
    QualityGateDecisionsPrintPagesMixin,
    PayoutPagesMixin,
    GuidelineVersionPagesMixin,
    CalibrationPagesMixin,
    CauseCategoriesPrintPagesMixin,
    MonthCorrectionsPrintPagesMixin,
    MonthProjectsPrintPagesMixin,
    MonthLabelersPrintPagesMixin,
    MonthPooledPrintPagesMixin,
    FiscalPrintPagesMixin,
    IssuedReportsPrintPagesMixin,
    MonthBatchesPrintPagesMixin,
    HandoverOpenItemsPrintPagesMixin,
    HandoverDecisionsPrintPagesMixin,
    ReviewSlaPagesMixin,
    LabelerLoadPagesMixin,
    AdjudicationAgingPagesMixin,
    BatchComparePagesMixin,
    SpanReviewPagesMixin,
    SpanReviewDecisionsPrintPagesMixin,
    TrainingPrintPagesMixin,
    TrainingDecisionsPrintPagesMixin,
    InstructionDecisionsPrintPagesMixin,
    EventsPrintPagesMixin,
    FinalCorrectionsPrintPagesMixin,
    AllFinalCorrectionsPrintPagesMixin,
    ArchivesPrintPagesMixin,
    ArchiveHistoryPrintPagesMixin,
    PreviousAnswersPrintPagesMixin,
    ProjectHistoryPrintPagesMixin,
    LabelerMergesPrintPagesMixin,
    LabelerMergeDecisionsPrintPagesMixin,
    LabelerStatusHistoryPrintPagesMixin,
    NameSwapsPrintPagesMixin,
    ItemHistoryPrintPagesMixin,
    LabelSetPrintPagesMixin,
    BatchInstructionsPrintPagesMixin,
    LabelerQueuePrintPagesMixin,
    QualityBarPrintPagesMixin,
    AcceptedSinglesPrintPagesMixin,
    BatchNamePrintPagesMixin,
    BatchProjectPrintPagesMixin,
    BatchAssignmentsPrintPagesMixin,
    GoldTasksPrintPagesMixin,
    GoldEventsPrintPagesMixin,
    DeletedBatchesPrintPagesMixin,
    RemovedAssignmentsPrintPagesMixin,
    WithdrawnLabelsPrintPagesMixin,
    YearArchiveDecisionsPrintPagesMixin,
    CalibrationDecisionsPrintPagesMixin3957,
    ReviewSlaDecisionsPrintPagesMixin3973,
    ReassignedAssignmentsPrintPagesMixin,
    ExclusionsPrintPagesMixin,
    UndoneAdjudicationsPrintPagesMixin,
    AdjudicationsPrintPagesMixin,
    UndoneAcceptancesPrintPagesMixin,
    AcceptanceDecisionsPrintPagesMixin,
    AllAcceptanceDecisionsPrintPagesMixin,
    AllAdjudicationDecisionsPrintPagesMixin,
    AllSendBackDecisionsPrintPagesMixin4000,
    AllSampleDecisionsPrintPagesMixin4024,
    AllExclusionDecisionsPrintPagesMixin4008,
    AllWithdrawnLabelDecisionsPrintPagesMixin4014,
    AllReviewVerdictDecisionsPrintPagesMixin4013,
    AllReassignmentDecisionsPrintPagesMixin4020,
    AllGoldDecisionsPrintPagesMixin4025,
    AllGoldTasksPrintPagesMixin4068,
    AllLabelChangeDecisionsPrintPagesMixin4030,
    AllReworkNoteDecisionsPrintPagesMixin4038,
    AllQualityBarDecisionsPrintPagesMixin4035,
    AllInstructionAttachmentDecisionsPrintPagesMixin4055,
    AllEventsPrintPagesMixin4064,
    AllRemainingWorkPrintPagesMixin4061,
    AllDeliveriesPrintPagesMixin4046,
    AllAssignmentsPrintPagesMixin4054,
    AllBatchIdentityDecisionsPrintPagesMixin4040,
    AllBatchArchiveDecisionsPrintPagesMixin4044,
    AllAcceptedSinglesPrintPagesMixin4063,
    AllAdjudicationAgingPrintPagesMixin4075,
    ClearedVerdictsPrintPagesMixin,
    CauseDecisionsPrintPagesMixin,
    WageStatementDecisionsPrintPagesMixin,
    WageEntryDecisionsPrintPagesMixin,
    CauseCategoryChangesPrintPagesMixin,
    ReviewVerdictsPrintPagesMixin,
    InstructionsHistoryPrintPagesMixin,
    ReworkNoteEditsPrintPagesMixin,
    RestoredGoldPrintPagesMixin,
    SampleCancellationsPrintPagesMixin,
    SampleDrawsPrintPagesMixin,
):
    # The real store; each pages mixin declares the narrower
    # read-only surface it uses, and Store satisfies every one.
    store: Store
    lock: _Lock
    metrics: Metrics

    def __init__(self, store: Store, host: str, port: int) -> None:
        self.store = store
        self.host = host
        self.port = port
        self.csrf_token = secrets.token_urlsafe(32)
        self.lock = threading.Lock()
        self.metrics = Metrics()
        ensure_logging()
