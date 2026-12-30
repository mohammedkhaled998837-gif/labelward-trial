"""Domain methods split from store.py; behavior unchanged."""

from typing import TYPE_CHECKING, TypedDict

from .store_admin_types import EventRow, event_row
from .store_batches_types import BatchRow
from .store_common import StoreError, check_no_control_chars, now_iso
from .store_contract import StoreContract
from .store_instructions_causes import pattern_causes
from .store_training_sessions import StoreTrainingSessionsMixin


class _InstructionVersionRow(TypedDict):
    """The instruction version fields error patterns read."""

    set_name: str
    version_no: int
    label: str


class ErrorPattern(TypedDict):
    """One repeated-error group (error_patterns patterns)."""

    labeler_id: int
    labeler_name: str
    chose: str
    final: str
    instruction_version_id: int | None
    instruction_set_name: str | None
    instruction_version_no: int | None
    instruction_label: str
    count: int
    task_ids: list[str]
    batches: list[str]
    reasons: list[str]
    cause: str | None


class CauseCount(TypedDict):
    """One cause x labeler x version count (error_patterns)."""

    cause: str
    labeler_name: str
    instruction_version_no: int | None
    instruction_label: str
    count: int


class ErrorPatterns(TypedDict):
    """error_patterns: grouped errors, causes counted openly."""

    patterns: list[ErrorPattern]
    total_errors: int
    uncategorised: int
    cause_counts: list[CauseCount]
    detection_batches_excluded: int
    note: str | None


class StoreTrainingMixin(StoreTrainingSessionsMixin, StoreContract):
    if TYPE_CHECKING:
        # Provided by sibling store mixins in the Store MRO.

        def _get_instruction_version(
            self, version_id: int
        ) -> _InstructionVersionRow | None: ...

    def set_pattern_cause(
        self,
        labeler_id: int,
        chose: str,
        final: str,
        instruction_version_id: int | None,
        cause_id: int,
        actor: str | None,
    ) -> None:
        check_no_control_chars(actor or "", "who recorded the cause")
        actor = (actor or "").strip()
        if not actor:
            raise StoreError("record who recorded the cause")
        if not self.db.execute(
            "SELECT id FROM cause_categories WHERE id = ?", (cause_id,)
        ).fetchone():
            raise StoreError("cause category not found")
        if not self.get_labeler(labeler_id):
            raise StoreError(f"labeler {labeler_id} not found; no cause was recorded")
        if instruction_version_id and not self._get_instruction_version(
            instruction_version_id
        ):
            raise StoreError(
                f"instruction version {instruction_version_id} not "
                "found; no cause was recorded"
            )
        patterns = self.error_patterns()["patterns"]
        if not any(
            p["labeler_id"] == labeler_id
            and p["chose"] == chose
            and p["final"] == final
            and (p["instruction_version_id"] or 0) == (instruction_version_id or 0)
            for p in patterns
        ):
            raise StoreError(
                f"no error pattern {chose!r} -> {final!r} exists for "
                "this labeler"
                + (
                    f" under instruction version {instruction_version_id}"
                    if instruction_version_id
                    else " with no instruction version recorded"
                )
                + "; a cause is recorded only for a pattern shown "
                "on the Repeated errors page; nothing was recorded"
            )
        with self.db:
            self.db.execute(
                "INSERT INTO pattern_causes (labeler_id, chose, final, "
                "instruction_version_id, cause_id, recorded_by, "
                "created_at) VALUES (?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(labeler_id, chose, final, "
                "instruction_version_id) DO UPDATE SET "
                "cause_id = excluded.cause_id, "
                "recorded_by = excluded.recorded_by, "
                "created_at = excluded.created_at",
                (
                    labeler_id,
                    chose,
                    final,
                    instruction_version_id or 0,
                    cause_id,
                    actor,
                    now_iso(),
                ),
            )
            self._event(
                None,
                None,
                "pattern-cause-recorded",
                actor,
                f"labeler {labeler_id} {chose} -> {final} "
                f"(version {instruction_version_id or 'none'})",
            )

    def clear_pattern_cause(
        self,
        labeler_id: int,
        chose: str,
        final: str,
        instruction_version_id: int | None,
        actor: str | None,
    ) -> None:
        check_no_control_chars(actor or "", "who cleared the cause")
        actor = (actor or "").strip()
        if not actor:
            raise StoreError("record who cleared the cause; nothing was cleared")
        with self.db:
            cur = self.db.execute(
                "DELETE FROM pattern_causes WHERE labeler_id = ? AND "
                "chose = ? AND final = ? AND instruction_version_id = ?",
                (labeler_id, chose, final, instruction_version_id or 0),
            )
            if not cur.rowcount:
                raise StoreError("no cause is recorded for that pattern")
            self._event(
                None,
                None,
                "pattern-cause-cleared",
                actor,
                f"labeler {labeler_id} {chose} -> {final}",
            )

    def list_pattern_cause_events(self) -> list[EventRow]:
        """Every pattern-cause record/clear decision, newest first."""
        return [
            event_row(r)
            for r in self.db.execute(
                "SELECT * FROM events WHERE kind IN "
                "('pattern-cause-recorded', 'pattern-cause-cleared') "
                "ORDER BY id DESC"
            )
        ]

    def list_training_decision_events(self) -> list[EventRow]:
        """Every training decision event, newest first."""
        return [
            event_row(r)
            for r in self.db.execute(
                "SELECT * FROM events WHERE kind IN "
                "('training-created', 'training-answer-corrected', "
                "'training-answer-withdrawn', "
                "'training-exercise-removed', 'training-attendance', "
                "'training-completed', 'training-cancelled', "
                "'training-reopened', 'training-bar-corrected') "
                "ORDER BY id DESC"
            )
        ]

    def error_patterns(
        self,
        batch_id: int | None = None,
        batch_ids: list[int] | None = None,
    ) -> ErrorPatterns:
        """Repeated-error drill-down, optionally scoped to batches."""
        batches: list[BatchRow]
        if batch_id is not None:
            only_batch = self.get_batch(batch_id)
            if only_batch is None:
                raise StoreError("batch not found")
            batches = [only_batch]
        elif batch_ids is not None:
            batches = [
                found for found in (self.get_batch(b) for b in batch_ids) if found
            ]
        else:
            batches = self.list_batches()
        causes = pattern_causes(self.db)
        patterns: dict[tuple[int, str, str, int], ErrorPattern] = {}
        detection_batches = 0
        for batch in batches:
            if batch["task_type"] == "detection":
                detection_batches += 1
                continue
            quality = self.quality(batch["id"])
            assignment_version = {
                a["id"]: a["instruction_version_id"]
                for state in quality["states"]
                for a in state["assignments"]
            }
            for state in quality["states"]:
                final = state["final"]
                if final is None:
                    continue
                final_label = final["label"]
                if final_label is None or final["provenance"] == "single-labeled":
                    continue
                for sub in state["all_submissions"]:
                    chose = sub["original_label"]
                    if chose is None or chose == final_label:
                        continue
                    version_id = assignment_version.get(sub["assignment_id"])
                    version = (
                        self._get_instruction_version(version_id)
                        if version_id
                        else None
                    )
                    key = (sub["labeler_id"], chose, final_label, version_id or 0)
                    pattern = patterns.setdefault(
                        key,
                        {
                            "labeler_id": sub["labeler_id"],
                            "labeler_name": sub["labeler_name"],
                            "chose": chose,
                            "final": final_label,
                            "instruction_version_id": version_id,
                            "instruction_set_name": (
                                version["set_name"] if version else None
                            ),
                            "instruction_version_no": (
                                version["version_no"] if version else None
                            ),
                            "instruction_label": (
                                version["label"]
                                if version
                                else "no instructions recorded"
                            ),
                            "count": 0,
                            "task_ids": [],
                            "batches": [],
                            "reasons": [],
                            "cause": causes.get(key),
                        },
                    )
                    pattern["count"] += 1
                    pattern["task_ids"].append(state["item"]["external_id"])
                    if batch["name"] not in pattern["batches"]:
                        pattern["batches"].append(batch["name"])
                    adjudication = state["adjudication"]
                    reason = adjudication["reason"] if adjudication else None
                    if reason and reason not in pattern["reasons"]:
                        pattern["reasons"].append(reason)
        pattern_list = sorted(
            patterns.values(),
            key=lambda p: (
                -p["count"],
                p["labeler_name"],
                p["chose"],
                p["final"],
                p["instruction_version_no"] or 0,
            ),
        )
        cause_counts: dict[tuple[str, str, int | None, str], CauseCount] = {}
        uncategorised = 0
        for pattern in pattern_list:
            cause = pattern["cause"] or "uncategorised"
            if pattern["cause"] is None:
                uncategorised += pattern["count"]
            cause_key = (
                cause,
                pattern["labeler_name"],
                pattern["instruction_version_no"],
                pattern["instruction_label"],
            )
            entry = cause_counts.setdefault(
                cause_key,
                {
                    "cause": cause,
                    "labeler_name": pattern["labeler_name"],
                    "instruction_version_no": pattern["instruction_version_no"],
                    "instruction_label": pattern["instruction_label"],
                    "count": 0,
                },
            )
            entry["count"] += pattern["count"]
        return {
            "patterns": pattern_list,
            "total_errors": sum(p["count"] for p in pattern_list),
            "uncategorised": uncategorised,
            "cause_counts": sorted(
                cause_counts.values(),
                key=lambda c: (
                    c["cause"],
                    c["labeler_name"],
                    c["instruction_version_no"] or 0,
                ),
            ),
            "detection_batches_excluded": detection_batches,
            "note": (
                "Error patterns are label comparisons; detection "
                "batches are excluded and counted, no box-match rule "
                "is claimed."
                if detection_batches
                else None
            ),
        }
