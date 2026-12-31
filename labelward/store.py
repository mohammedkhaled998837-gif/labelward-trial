"""SQLite storage and the labeling-quality domain rules (see store_*.py)."""

import contextlib
import os
import sqlite3
import threading
from collections.abc import Iterator

from .store_admin import StoreAdminMixin
from .store_assignment_fairness import StoreAssignmentFairnessMixin
from .store_backup import StoreBackupMixin
from .store_batch_archive import StoreBatchArchiveMixin
from .store_batch_compare import StoreBatchCompareMixin
from .store_batches import StoreBatchesMixin
from .store_calibration import StoreCalibrationMixin
from .store_capacity import StoreCapacityMixin
from .store_client_feedback import StoreClientFeedbackMixin
from .store_common import (
    StoreError,
    now_iso,
)
from .store_core_schema import SCHEMA
from .store_delivery import StoreDeliveryMixin
from .store_delivery_checklist import StoreDeliveryChecklistMixin
from .store_delivery_print import StoreDeliveryPrintMixin
from .store_gold import StoreGoldMixin
from .store_guideline_version import StoreGuidelineVersionMixin
from .store_handover import StoreHandoverMixin
from .store_instructions import StoreInstructionsMixin
from .store_item_notes import StoreItemNotesMixin
from .store_labeler_load import StoreLabelerLoadMixin
from .store_payout import StorePayoutMixin
from .store_periods import StorePeriodsMixin
from .store_projects import StoreProjectsMixin
from .store_quality import StoreQualityMixin
from .store_quality_gate import StoreQualityGateMixin
from .store_quiz import StoreQuizMixin
from .store_quiz_read import StoreQuizReadMixin
from .store_review_sample import StoreReviewSampleMixin
from .store_review_sla import StoreReviewSlaMixin
from .store_rework_queue import StoreReworkQueueMixin
from .store_span_review import StoreSpanReviewMixin
from .store_split import StoreSplitMixin
from .store_training import StoreTrainingMixin
from .store_wages import StoreWagesMixin
from .store_wages_read import StoreWagesReadMixin
from .store_work import StoreWorkMixin
from .store_workload import StoreWorkloadMixin


class Store(
    StoreBackupMixin,
    StoreBatchesMixin,
    StoreWorkMixin,
    StoreDeliveryMixin,
    StoreAdminMixin,
    StoreQualityMixin,
    StoreReviewSampleMixin,
    StoreInstructionsMixin,
    StoreTrainingMixin,
    StorePeriodsMixin,
    StoreProjectsMixin,
    StoreGoldMixin,
    StoreWagesMixin,
    StoreWagesReadMixin,
    StoreCapacityMixin,
    StoreSplitMixin,
    StoreQuizMixin,
    StoreQuizReadMixin,
    StoreWorkloadMixin,
    StoreAssignmentFairnessMixin,
    StoreDeliveryChecklistMixin,
    StoreDeliveryPrintMixin,
    StoreHandoverMixin,
    StoreClientFeedbackMixin,
    StoreBatchArchiveMixin,
    StoreItemNotesMixin,
    StoreReworkQueueMixin,
    StoreQualityGateMixin,
    StorePayoutMixin,
    StoreGuidelineVersionMixin,
    StoreCalibrationMixin,
    StoreReviewSlaMixin,
    StoreLabelerLoadMixin,
    StoreBatchCompareMixin,
    StoreSpanReviewMixin,
):
    SCHEMA_VERSION = 1
    BACKUP_TABLES = (
        "batches",
        "items",
        "assignments",
        "submissions",
        "submission_history",
        "cancelled_annotations",
        "adjudications",
        "accepted_singles",
        "rework_requests",
        "deliveries",
        "delivery_versions",
        "final_corrections",
        "exclusions",
        "import_reports",
        "labelers",
        "labeler_merges",
        "instruction_sets",
        "instruction_versions",
        "cause_categories",
        "pattern_causes",
        "training_sessions",
        "training_exercises",
        "gold_tasks",
        "predictions",
        "period_settings",
        "issued_period_reports",
        "projects",
        "project_history",
        "archives",
        "tombstones",
        "events",
        "review_samples",
        "review_sample_items",
        "wage_statements",
        "wage_entries",
        "wage_entry_history",
        "guideline_quizzes",
        "quiz_questions",
        "quiz_attempts",
        "quiz_answers",
        "delivery_checklist_items",
        "delivery_checklist_history",
        "shift_handovers",
        "handover_items",
        "client_feedback_items",
        "client_feedback_history",
        "item_notes",
        "rework_queue_items",
        "rework_queue_history",
        "payout_batches",
        "payout_lines",
        "guideline_versions",
        "guideline_version_acks",
        "guideline_version_history",
        "calibration_entries",
        "calibration_history",
        "review_sla_targets",
        "review_sla_entries",
        "review_sla_history",
        "quality_gates",
        "quality_gate_history",
        "span_review_items",
        "span_review_history",
    )

    @staticmethod
    def _corrupt_database_error(exc: Exception) -> StoreError:
        return StoreError(
            "the database file is corrupt or not a Labelward database "
            f"({exc}); Labelward cannot use it. Set the file aside and "
            "restore a backup copy, then try again"
        )

    @staticmethod
    def _unopenable_database_error(exc: Exception) -> StoreError:
        return StoreError(
            "the database file could not be opened or used "
            f"({exc}); Labelward cannot use it. Check the database "
            "path and permissions, or set the file aside and restore "
            "a backup copy, then try again"
        )

    def __init__(self, path: str) -> None:
        self.path = path
        if path != ":memory:":
            directory = os.path.dirname(os.path.abspath(path))
            os.makedirs(directory, exist_ok=True)
        self._lock = threading.RLock()
        self._atomic_depth = 0
        # One archive bundle is written at a time per store; a second
        # concurrent archive is refused by name instead of racing
        # the bundle folder and the archive row.
        self._archive_lock = threading.Lock()
        try:
            self.db = sqlite3.connect(path, check_same_thread=False)
        except sqlite3.OperationalError as exc:
            raise self._unopenable_database_error(exc) from None
        except sqlite3.DatabaseError as exc:
            raise self._corrupt_database_error(exc) from None
        try:
            self._initialise()
        except sqlite3.OperationalError as exc:
            self.db.close()
            raise self._unopenable_database_error(exc) from None
        except sqlite3.DatabaseError as exc:
            self.db.close()
            raise self._corrupt_database_error(exc) from None
        except BaseException:
            self.db.close()
            raise

    def _initialise(self) -> None:
        self.db.execute("PRAGMA busy_timeout = 5000")
        self.db.row_factory = sqlite3.Row
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version > self.SCHEMA_VERSION:
            self.db.close()
            raise StoreError(
                f"this database is schema version {version}, newer than "
                f"this program's schema version {self.SCHEMA_VERSION}; "
                "it was not opened. Use the newer program, or restore "
                "a backup made by this version"
            )
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SCHEMA)
        # Columns added after the first schema; keep older databases open.
        for table, column, kind in (
            ("batches", "content_hash", "TEXT"),
            ("batches", "label_from_name", "TEXT"),
            ("import_reports", "content_hash", "TEXT"),
            ("import_reports", "delimiter", "TEXT"),
            ("import_reports", "encoding", "TEXT"),
            ("import_reports", "reversed_at", "TEXT"),
            ("rework_requests", "answer_label", "TEXT"),
            ("rework_requests", "answer_annotations_json", "TEXT"),
            ("rework_requests", "recalled_at", "TEXT"),
            ("labelers", "status", "TEXT NOT NULL DEFAULT 'active'"),
            ("labelers", "left_at", "TEXT"),
            ("labelers", "left_reason", "TEXT"),
            ("labelers", "left_by", "TEXT"),
            ("batches", "instruction_version_id", "INTEGER"),
            ("assignments", "instruction_version_id", "INTEGER"),
            ("deliveries", "version_id", "INTEGER"),
            ("deliveries", "version_no", "INTEGER"),
            ("batches", "recorded_date", "TEXT"),
            ("labelers", "joined_date", "TEXT"),
            ("labelers", "left_date", "TEXT"),
            ("deliveries", "recorded_date", "TEXT"),
            ("delivery_versions", "recorded_date", "TEXT"),
            ("final_corrections", "recorded_date", "TEXT"),
            ("instruction_versions", "activated_date", "TEXT"),
            ("training_sessions", "recorded_date", "TEXT"),
            ("batches", "project_id", "INTEGER"),
            ("batches", "archived_at", "TEXT"),
            ("batches", "archived_by", "TEXT"),
            ("batches", "archive_reason", "TEXT"),
            ("rework_requests", "recorded_date", "TEXT"),
            ("rework_requests", "resolved_recorded_date", "TEXT"),
            ("rework_requests", "recalled_recorded_date", "TEXT"),
            ("payout_lines", "entry_id", "INTEGER"),
            ("payout_lines", "returned_on", "TEXT"),
            ("payout_lines", "returned_payment_reference", "TEXT"),
            ("payout_lines", "returned_paid_on", "TEXT"),
            ("payout_lines", "return_reason", "TEXT"),
            ("payout_lines", "first_returned_on", "TEXT"),
            ("payout_lines", "first_returned_payment_reference", "TEXT"),
            ("payout_lines", "first_returned_paid_on", "TEXT"),
            ("payout_lines", "first_return_reason", "TEXT"),
            ("payout_lines", "deduction_statement_id", "INTEGER"),
            ("payout_lines", "deduction_labeler_id", "INTEGER"),
            ("payout_lines", "deduction_date", "TEXT"),
        ):
            existing = {
                row["name"] for row in self.db.execute(f"PRAGMA table_info({table})")
            }
            if column not in existing:
                self.db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
        self.db.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS batches_content_hash_unique "
            "ON batches(content_hash) WHERE content_hash IS NOT NULL"
        )
        # Deliveries recorded before versioned packages existed become
        # version 1 as they stand; their content and hashes do not move.
        for row in self.db.execute(
            "SELECT DISTINCT batch_id FROM deliveries WHERE version_id IS NULL"
        ).fetchall():
            batch_id = row["batch_id"]
            existing = self.db.execute(
                "SELECT id FROM delivery_versions WHERE batch_id = ? "
                "ORDER BY version_no LIMIT 1",
                (batch_id,),
            ).fetchone()
            if existing:
                version_id = existing["id"]
            else:
                cur = self.db.execute(
                    "INSERT INTO delivery_versions (batch_id, version_no, "
                    "kind, created_at, status, snapshot_json) "
                    "VALUES (?, 1, 'delivery', ?, 'current', '{}')",
                    (batch_id, now_iso()),
                )
                version_id = cur.lastrowid
            self.db.execute(
                "UPDATE deliveries SET version_id = ?, version_no = 1 "
                "WHERE batch_id = ? AND version_id IS NULL",
                (version_id, batch_id),
            )
        if version != self.SCHEMA_VERSION:
            self.db.execute(f"PRAGMA user_version = {self.SCHEMA_VERSION}")
        self.db.commit()

    def close(self) -> None:
        self.db.close()

    def rollback_unfinished_transaction(self) -> None:
        """Discard a transaction left open by a failed request.

        A request that fails after a direct write must not leave its
        partial work visible on this connection or block every later
        write behind an unfinished transaction.
        """
        with self._lock:
            if self.db.in_transaction:
                self.db.rollback()

    @contextlib.contextmanager
    def atomic(self, what: str) -> Iterator[None]:
        """One press, one transaction, nestable.

        The outermost block takes BEGIN IMMEDIATE (write lock before
        any check reads) and commits or rolls back whole; inner
        blocks join it instead of committing early the way
        ``with self.db`` would. A failure at any step leaves the
        database exactly as it was before the press.
        """
        with self._lock:
            if self._atomic_depth:
                self._atomic_depth += 1
                try:
                    yield
                finally:
                    self._atomic_depth -= 1
                return
            try:
                self.db.execute("BEGIN IMMEDIATE")
            except sqlite3.Error:
                raise StoreError(
                    f"the database was busy {what}; nothing was changed, try again"
                ) from None
            self._atomic_depth = 1
            try:
                yield
            except StoreError:
                self.db.rollback()
                raise
            except sqlite3.Error:
                self.db.rollback()
                raise StoreError(
                    f"{what} was refused by the database (a "
                    "concurrent change may have won); nothing was "
                    "changed by this attempt"
                ) from None
            except BaseException:
                self.db.rollback()
                raise
            else:
                self.db.commit()
            finally:
                self._atomic_depth = 0

    @contextlib.contextmanager
    def _immediate(self, what: str) -> Iterator[None]:
        """One atomic check-and-write against concurrent writers.

        BEGIN IMMEDIATE takes the database write lock before the
        checks run, so a second writer (another tab on this store,
        or another program on the same file) cannot slip between
        the check and the write; it waits, then re-checks against
        the winner's committed state and is refused by name.
        """
        with self._lock:
            try:
                self.db.execute("BEGIN IMMEDIATE")
            except sqlite3.Error:
                raise StoreError(
                    f"the database was busy {what}; nothing was changed, try again"
                ) from None
            try:
                yield
            except StoreError:
                self.db.rollback()
                raise
            except sqlite3.Error:
                self.db.rollback()
                raise StoreError(
                    f"{what} was refused by the database (a "
                    "concurrent change may have won); nothing was "
                    "changed by this attempt"
                ) from None
            except BaseException:
                # Any other failure after a write still ends the
                # transaction; leaving BEGIN IMMEDIATE open would
                # strand the partial write and block later work.
                self.db.rollback()
                raise
            else:
                self.db.commit()
