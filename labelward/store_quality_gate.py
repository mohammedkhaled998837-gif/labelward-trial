"""Quality gate storage (quality_gate.py)."""

import sqlite3
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING, TypedDict

from .quality_gate import (
    BASES,
    GateReport,
    GateRow,
    gate_csv,
    gate_margin,
    gate_report,
    gate_verdict,
)
from .store_batch_archive import BatchArchiveState
from .store_common import (
    StoreError,
    canonical_name,
    check_no_control_chars,
    check_text_length,
    now_iso,
)
from .store_contract import StoreContract
from .store_row_lookup import batch_row


class GateDecisionRow(TypedDict):
    batch_name: str
    basis: str
    old_value: str
    new_value: str
    reason: str
    actor: str
    created_at: str


class StoreQualityGateMixin(StoreContract):
    if TYPE_CHECKING:

        def batch_archive_state(self, batch_id: int) -> BatchArchiveState: ...

    def _gate_batch(self, batch_id: int) -> None:
        if self.get_batch(batch_id) is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")

    def _gate_fields(
        self, basis: str, threshold_text: str, actor: str
    ) -> tuple[str, Decimal, str]:
        if basis not in BASES:
            raise StoreError(
                f"quality gate basis {basis!r} is not agreement or "
                "completion; choose one, nothing was saved"
            )
        text = (threshold_text or "").strip()
        try:
            threshold = Decimal(text)
        except InvalidOperation:
            raise StoreError(
                f"quality gate threshold {threshold_text!r} is not a "
                "percent; nothing was saved"
            ) from None
        if not threshold.is_finite() or threshold < 0 or threshold > 100:
            raise StoreError(
                "quality gate threshold must be a percent from 0 to "
                "100; nothing was saved"
            )
        check_no_control_chars(actor, "quality gate set by")
        check_text_length(actor, "quality gate set by", 500)
        actor = canonical_name(actor)
        if not actor:
            raise StoreError("quality gate set by is blank; nothing was saved")
        return basis, threshold, actor

    def _gate_duplicate(
        self, batch_id: int, basis: str, exclude_id: int | None = None
    ) -> None:
        for row in self.db.execute(
            "SELECT id FROM quality_gates WHERE batch_id = ? AND basis = ? "
            "AND withdrawn_at IS NULL",
            (batch_id, basis),
        ):
            if int(row["id"]) != exclude_id:
                raise StoreError(
                    f"a standing {basis} quality gate already exists "
                    "for this batch; correct it instead, nothing was saved"
                )

    def add_quality_gate(
        self, batch_id: int, basis: str, threshold_text: str, actor: str
    ) -> int:
        self._gate_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        basis, threshold, actor = self._gate_fields(basis, threshold_text, actor)
        self._gate_duplicate(batch_id, basis)
        cur = self.db.execute(
            "INSERT INTO quality_gates (batch_id, basis, threshold_percent, "
            "set_by, created_at) VALUES (?, ?, ?, ?, ?)",
            (batch_id, basis, format(threshold, "f"), actor, now_iso()),
        )
        self.db.commit()
        return int(cur.lastrowid or 0)

    def _gate_row(self, batch_id: int, entry_id: int) -> sqlite3.Row:
        return batch_row(
            self.db,
            "SELECT * FROM quality_gates WHERE id = ? AND batch_id = ?",
            "quality gate",
            entry_id=entry_id,
            batch_id=batch_id,
        )

    def correct_quality_gate(
        self,
        batch_id: int,
        entry_id: int,
        basis: str,
        threshold_text: str,
        reason: str,
        actor: str,
    ) -> None:
        self._gate_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        row = self._gate_row(batch_id, entry_id)
        if row["withdrawn_at"] is not None:
            raise StoreError(
                "this quality gate is withdrawn; restore it before "
                "correcting; nothing was changed"
            )
        basis, threshold, actor = self._gate_fields(basis, threshold_text, actor)
        reason = canonical_name(reason)
        if not reason:
            raise StoreError(
                "a correction needs a reason and who made it; nothing was changed"
            )
        self._gate_duplicate(batch_id, basis, exclude_id=entry_id)
        old = f"{row['basis']} {row['threshold_percent']}%"
        new = f"{basis} {format(threshold, 'f')}%"
        self.db.execute(
            "UPDATE quality_gates SET basis = ?, threshold_percent = ?, "
            "set_by = ? WHERE id = ?",
            (basis, format(threshold, "f"), actor, entry_id),
        )
        self.db.execute(
            "INSERT INTO quality_gate_history (entry_id, old_value, "
            "new_value, reason, actor, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (entry_id, old, new, reason, actor, now_iso()),
        )
        self.db.commit()

    def _gate_withdraw(
        self, batch_id: int, entry_id: int, reason: str, actor: str, withdraw: bool
    ) -> None:
        self._gate_batch(batch_id)
        self._refuse_archived_batch(batch_id)
        row = self._gate_row(batch_id, entry_id)
        reason = canonical_name(reason)
        actor = canonical_name(actor)
        if not reason or not actor:
            raise StoreError("this needs a reason and who did it; nothing was changed")
        if withdraw and row["withdrawn_at"] is not None:
            raise StoreError("this quality gate is already withdrawn; nothing changed")
        if not withdraw:
            if row["withdrawn_at"] is None:
                raise StoreError("this quality gate is not withdrawn; nothing changed")
            self._gate_duplicate(batch_id, str(row["basis"]), exclude_id=entry_id)
        if withdraw:
            self.db.execute(
                "UPDATE quality_gates SET withdrawn_at = ?, withdrawn_by = ?, "
                "withdraw_reason = ? WHERE id = ?",
                (now_iso(), actor, reason, entry_id),
            )
        else:
            self.db.execute(
                "UPDATE quality_gates SET withdrawn_at = NULL, "
                "withdrawn_by = NULL, withdraw_reason = NULL WHERE id = ?",
                (entry_id,),
            )
        self.db.execute(
            "INSERT INTO quality_gate_history (entry_id, old_value, "
            "new_value, reason, actor, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (
                entry_id,
                "standing" if withdraw else "withdrawn",
                "withdrawn" if withdraw else "standing",
                reason,
                actor,
                now_iso(),
            ),
        )
        self.db.commit()

    def withdraw_quality_gate(
        self, batch_id: int, entry_id: int, reason: str, actor: str
    ) -> None:
        self._gate_withdraw(batch_id, entry_id, reason, actor, True)

    def restore_quality_gate(
        self, batch_id: int, entry_id: int, reason: str, actor: str
    ) -> None:
        self._gate_withdraw(batch_id, entry_id, reason, actor, False)

    def _gate_counts(self, batch_id: int, basis: str) -> tuple[int, int]:
        report = self.quality(batch_id)
        if basis == "agreement":
            return int(report["raw_agreed"]), int(report["raw_compared"])
        state = self.batch_archive_state(batch_id)
        finished = int(state["final"]) + int(state["excluded"])
        return finished, int(state["tasks"])

    def quality_gate(self, batch_id: int) -> GateReport:
        self._gate_batch(batch_id)
        rows: list[GateRow] = []
        for r in self.db.execute(
            "SELECT * FROM quality_gates WHERE batch_id = ? ORDER BY id",
            (batch_id,),
        ):
            threshold = Decimal(str(r["threshold_percent"]))
            numerator, denominator = self._gate_counts(batch_id, str(r["basis"]))
            observed, verdict = gate_verdict(numerator, denominator, threshold)
            rows.append(
                {
                    "id": int(r["id"]),
                    "basis": str(r["basis"]),
                    "threshold_percent": threshold,
                    "set_by": str(r["set_by"]),
                    "numerator": numerator,
                    "denominator": denominator,
                    "observed_percent": observed,
                    "margin_points": gate_margin(observed, threshold),
                    "verdict": verdict,
                    "withdrawn": r["withdrawn_at"] is not None,
                }
            )
        return gate_report(rows)

    def quality_gate_csv(self, batch_id: int) -> str:
        return gate_csv(self.quality_gate(batch_id))

    def list_quality_gate_decision_events(
        self,
    ) -> list[GateDecisionRow]:
        """Every recorded quality gate decision, newest first."""
        return [
            {
                "batch_name": str(r["batch_name"]),
                "basis": str(r["basis"]),
                "old_value": str(r["old_value"]),
                "new_value": str(r["new_value"]),
                "reason": str(r["reason"]),
                "actor": str(r["actor"] or ""),
                "created_at": str(r["created_at"]),
            }
            for r in self.db.execute(
                "SELECT b.name AS batch_name, g.basis, "
                "h.old_value, h.new_value, h.reason, h.actor, "
                "h.created_at FROM quality_gate_history h "
                "JOIN quality_gates g ON g.id = h.entry_id "
                "JOIN batches b ON b.id = g.batch_id "
                "ORDER BY h.id DESC"
            )
        ]
