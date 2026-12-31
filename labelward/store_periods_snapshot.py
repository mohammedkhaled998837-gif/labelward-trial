"""Period snapshots, issued-period listing, deltas against the
issued figures, and the period view."""

import sqlite3
from collections import Counter
from collections.abc import Sequence
from typing import TYPE_CHECKING, ClassVar

from . import metrics
from .store_common import (
    StoreError,
    _alpha_from_coincidence,
)
from .store_contract import StoreContract
from .store_periods_issue_types import (
    ChildVersionRow,
    CorrectionRow,
    DeltaLineRow,
    IssuedPeriodRow,
    PairCountRow,
    PairwisePooledRow,
    PeriodLabelerRow,
    PeriodViewRow,
    PooledRow,
    SnapshotBatchRow,
    SnapshotTotals,
)
from .store_periods_month_types import (
    AgreementSummaryRow,
    MonthRow,
    ReworkCounts,
    ReworkEventRow,
)
from .store_periods_snapshot_types import issued_period_row
from .store_periods_split import (
    PeriodNumericKey,
    PeriodTotalsRow,
    SplitRow,
)


class StorePeriodsSnapshotMixin(StoreContract):
    _PERIOD_NUMERIC: ClassVar[tuple[PeriodNumericKey, ...]]

    if TYPE_CHECKING:
        # Provided by sibling period mixins in the Store MRO.
        def month(self, start: str, end: str) -> MonthRow: ...

        def _rework_events(self) -> list[ReworkEventRow]: ...

        @staticmethod
        def _rework_counts(
            events: Sequence[ReworkEventRow], start: str, end: str
        ) -> ReworkCounts: ...

        @classmethod
        def _merge_project_splits(
            cls, splits: Sequence[Sequence[SplitRow] | None]
        ) -> list[SplitRow]: ...

        @classmethod
        def _check_project_split(
            cls, split: Sequence[SplitRow], totals: PeriodTotalsRow
        ) -> None: ...

    @staticmethod
    def _pooled_row(summary: AgreementSummaryRow | None) -> PooledRow | None:
        if summary is None:
            return None
        return {
            "task_type": summary["task_type"],
            "double_finished": summary["double_finished"],
            "raw_agreed": summary["raw_agreed"],
            "raw_compared": summary["raw_compared"],
            "raw_agreement": summary["raw_agreement"],
            "pairwise": [
                {
                    "labeler_a": pair["labeler_a"],
                    "labeler_b": pair["labeler_b"],
                    "compared": pair["compared"],
                    "agreed": pair["agreed"],
                    "disagreed": pair["disagreed"],
                    "raw_agreement": pair["raw_agreement"],
                    "kappa": pair["kappa"],
                    "confusion": [
                        PairCountRow(a=c["a"], b=c["b"], count=c["count"])
                        for c in pair["confusion"]
                    ],
                    "pair_counts": [
                        PairCountRow(a=c["a"], b=c["b"], count=c["count"])
                        for c in pair["pair_counts"]
                    ],
                }
                for pair in summary["pairwise"]
            ],
            "alpha": summary["alpha"],
            "coincidence": summary["coincidence"],
            "exact_box_set_compared": summary["exact_box_set_compared"],
            "exact_box_set_matched": summary["exact_box_set_matched"],
        }

    def _period_snapshot(self, start: str, end: str) -> SnapshotTotals:
        month = self.month(start, end)
        corrections: list[CorrectionRow] = [
            {
                "batch_name": c["batch_name"],
                "external_id": c["external_id"],
                "previous_label": c["previous_label"],
                "new_label": c["new_label"],
                "new_fact": c["new_fact"],
                "reason": c["reason"],
                "corrected_by": c["corrected_by"],
                "status": c["status"],
                "previous_provenance": c["previous_provenance"],
                "diff": c["diff"],
            }
            for c in month["corrections"]
        ]
        # Issued periods attribute send-backs to their event month
        # and carry still-open across months, over every batch.
        # The month page instead sums its printed batch rows
        # (batches created in the period), so its rework totals
        # must not be borrowed here: an October send-back still
        # open in December would vanish from the issued quarter.
        rework_events = self._rework_events()
        rework = self._rework_counts(rework_events, start, end)
        recorded = {
            b["id"]: (b["recorded_date"] or (b["created_at"] or "")[:10])
            for b in self.list_batches()
        }
        totals: SnapshotTotals = {
            **month["totals"],
            "rework_sent_back": rework["rework_sent_back"],
            "rework_reworked": rework["rework_reworked"],
            "rework_recalled": rework["rework_recalled"],
            "rework_still_open": rework["rework_still_open"],
            "detection_batches": month["detection_batches"],
            "batches": [b["name"] for b in month["batches"]],
            "batch_ids": [b["batch_id"] for b in month["batches"]],
            "pooled_original": self._pooled_row(month["pooled_original"]),
            "pooled_current": self._pooled_row(month["pooled"]),
            "pooled_note": month["pooled_note"],
            "per_labeler": {
                p["name"]: {
                    "matched_final": p["matched_final"],
                    "compared_final": p["compared_final"],
                    "matched_final_original": p["matched_final_original"],
                    "compared_final_original": p["compared_final_original"],
                    "status": p["status"],
                }
                for p in month["per_labeler"]
            },
            "corrections": corrections,
            "project_split": month["project_split"],
            "correction_keys": [
                [
                    c["batch_name"],
                    c["external_id"],
                    c.get("previous_label"),
                    c.get("new_label"),
                    c["reason"],
                    c["corrected_by"],
                ]
                for c in corrections
                if c["status"] != "withdrawn"
            ],
            "batch_rows": [
                {
                    "batch_id": b["batch_id"],
                    "name": b["name"],
                    "recorded_date": recorded.get(b["batch_id"], ""),
                    "task_type": b["task_type"],
                    "project_name": b["project_name"],
                    "imported": b["imported"],
                    "delivered": b["delivered"],
                    "ready": b["ready"],
                    "excluded": b["excluded"],
                    "unlabeled": b["unlabeled"],
                    "final_total": b["final_total"],
                    "delivery_versions": b["delivery_versions"],
                    "final_counts": dict(b["final_counts"]),
                    "per_label_final": dict(b["per_label_final"] or {}),
                }
                for b in month["batches"]
            ],
            "rework_events": [
                {
                    "id": e["id"],
                    "batch_id": e["batch_id"],
                    "external_id": e["external_id"],
                    "labeler_name": e["labeler_name"],
                    "sent_date": e["sent_date"],
                    "resolved_date": e["resolved_date"],
                    "outcome": e["outcome"],
                }
                for e in rework_events
                if start <= e["sent_date"] <= end
                or (e["resolved_date"] and start <= e["resolved_date"] <= end)
                or (
                    e["sent_date"] <= end
                    and not (e["resolved_date"] and e["resolved_date"] <= end)
                )
            ],
        }
        return totals

    @staticmethod
    def _merge_pooled(
        child_pooled: Sequence[PooledRow | None], live: SnapshotTotals
    ) -> PooledRow | None:
        children = [c for c in child_pooled if c]
        if not children:
            return None
        if any("coincidence" not in c for c in children):
            # Children issued before sufficient statistics were
            # recorded: raw counts still sum exactly; alpha/kappa
            # are named unavailable rather than borrowed live.
            compared = sum(c.get("raw_compared", 0) for c in children)
            agreed = sum(c.get("raw_agreed", 0) for c in children)
            return {
                "task_type": "classification",
                "double_finished": sum(c.get("double_finished", 0) for c in children),
                "raw_agreed": agreed,
                "raw_compared": compared,
                "raw_agreement": agreed / compared if compared else None,
                "pairwise": [],
                "alpha": None,
                "coincidence": {},
                "exact_box_set_compared": sum(
                    c.get("exact_box_set_compared", 0) for c in children
                ),
                "exact_box_set_matched": sum(
                    c.get("exact_box_set_matched", 0) for c in children
                ),
            }
        matrix: dict[str, dict[str, float]] = {}
        pairs: dict[tuple[str, str], Counter[tuple[str, str]]] = {}
        for child in children:
            for c, row in (child.get("coincidence") or {}).items():
                for k, v in row.items():
                    matrix.setdefault(c, {})[k] = (
                        matrix.setdefault(c, {}).get(k, 0.0) + v
                    )
            for pair in child.get("pairwise") or []:
                key = (pair["labeler_a"], pair["labeler_b"])
                entry = pairs.setdefault(key, Counter())
                for cell in pair.get("pair_counts") or []:
                    entry[(cell["a"], cell["b"])] += cell["count"]
        pairwise: list[PairwisePooledRow] = []
        for (a_name, b_name), counts in sorted(pairs.items()):
            pair_list = [pair for pair, n in counts.items() for _ in range(n)]
            agreed, compared = metrics.raw_agreement(pair_list)
            pairwise.append(
                {
                    "labeler_a": a_name,
                    "labeler_b": b_name,
                    "compared": compared,
                    "agreed": agreed,
                    "disagreed": compared - agreed,
                    "raw_agreement": agreed / compared if compared else None,
                    "kappa": metrics.cohens_kappa(pair_list),
                    "confusion": [
                        {"a": a, "b": b, "count": n}
                        for (a, b), n in sorted(counts.items())
                        if a != b
                    ],
                    "pair_counts": [
                        {"a": a, "b": b, "count": n}
                        for (a, b), n in sorted(counts.items())
                    ],
                }
            )
        compared = sum(c.get("raw_compared", 0) for c in children)
        agreed = sum(c.get("raw_agreed", 0) for c in children)
        return {
            "task_type": "classification",
            "double_finished": sum(c.get("double_finished", 0) for c in children),
            "raw_agreed": agreed,
            "raw_compared": compared,
            "raw_agreement": agreed / compared if compared else None,
            "pairwise": pairwise,
            "alpha": _alpha_from_coincidence(matrix),
            "coincidence": matrix,
            "exact_box_set_compared": sum(
                c.get("exact_box_set_compared", 0) for c in children
            ),
            "exact_box_set_matched": sum(
                c.get("exact_box_set_matched", 0) for c in children
            ),
        }

    def _sum_child_totals(
        self, child_totals: Sequence[SnapshotTotals], live: SnapshotTotals
    ) -> SnapshotTotals:
        numeric = {
            k: sum(c.get(k, 0) for c in child_totals) for k in self._PERIOD_NUMERIC
        }
        if child_totals:
            # Open send-backs are a stock at period end (last child),
            # not a sum of monthly stocks.
            numeric["rework_still_open"] = child_totals[-1].get("rework_still_open", 0)
        final_counts: Counter[str] = Counter()
        per_label_final: Counter[str] = Counter()
        for child in child_totals:
            final_counts.update(child.get("final_counts") or {})
            per_label_final.update(child.get("per_label_final") or {})
        people: dict[str, PeriodLabelerRow] = {}
        for child in child_totals:
            for name, profile in (child.get("per_labeler") or {}).items():
                person = people.setdefault(
                    name,
                    {
                        "matched_final": 0,
                        "compared_final": 0,
                        "matched_final_original": 0,
                        "compared_final_original": 0,
                        "status": profile.get("status", "active"),
                    },
                )
                # Standing is the latest child's, not the first:
                # a labeler active when April was issued who left
                # in May stands as left in the quarter, with the
                # April counts beside it.
                person["status"] = profile.get("status", person["status"])
                person["matched_final"] += profile.get("matched_final", 0)
                person["compared_final"] += profile.get("compared_final", 0)
                person["matched_final_original"] += profile.get(
                    "matched_final_original", 0
                )
                person["compared_final_original"] += profile.get(
                    "compared_final_original", 0
                )
        # A labeler who appears in no later child (she left before
        # May's batches) still stands by the roster at issue time:
        # counts stay the issued children's, standing is live, the
        # same borrowing pooled_note below already makes.
        for name, profile in (live.get("per_labeler") or {}).items():
            if name in people and profile.get("status"):
                people[name]["status"] = profile["status"]
        # Agreement recomputed from issued children's sufficient
        # statistics, never averaged and never taken from live data:
        # "then" stays the issued children even after a correction.
        totals: SnapshotTotals = {
            "imported": numeric["imported"],
            "delivered": numeric["delivered"],
            "ready": numeric.get("ready", 0),
            "excluded": numeric["excluded"],
            "unlabeled": numeric["unlabeled"],
            "final_total": numeric["final_total"],
            "delivery_versions": numeric["delivery_versions"],
            "rework_sent_back": numeric["rework_sent_back"],
            "rework_reworked": numeric["rework_reworked"],
            "rework_recalled": numeric["rework_recalled"],
            "rework_still_open": numeric["rework_still_open"],
            "detection_batches": numeric["detection_batches"],
            "final_counts": dict(final_counts),
            "per_label_final": dict(per_label_final),
            "batches": [name for c in child_totals for name in c.get("batches", [])],
            "batch_ids": [i for c in child_totals for i in c.get("batch_ids", [])],
            "per_labeler": people,
            "pooled_original": self._merge_pooled(
                [c.get("pooled_original") for c in child_totals], live
            ),
            "pooled_current": self._merge_pooled(
                [c.get("pooled_current") for c in child_totals], live
            ),
            "pooled_note": live.get("pooled_note"),
            "corrections": live.get("corrections", []),
            "batch_rows": [
                row for c in child_totals for row in c.get("batch_rows", [])
            ],
            "correction_keys": [
                key for c in child_totals for key in c.get("correction_keys", [])
            ],
            "rework_events": list(
                {
                    e["id"]: e for c in child_totals for e in c.get("rework_events", [])
                }.values()
            ),
            "project_split": self._merge_project_splits(
                [c.get("project_split") for c in child_totals]
            ),
        }
        split = totals.get("project_split") or []
        self._check_project_split(
            split,
            {
                "imported": totals["imported"],
                "delivered": totals["delivered"],
                "ready": totals.get("ready", 0),
                "excluded": totals["excluded"],
                "unlabeled": totals["unlabeled"],
            },
        )
        return totals

    def _issued_row(self, row: sqlite3.Row | None) -> IssuedPeriodRow | None:
        return issued_period_row(row)

    def list_issued_periods(self) -> list[IssuedPeriodRow]:
        return [
            issued
            for r in self.db.execute("SELECT * FROM issued_period_reports ORDER BY id")
            if (issued := self._issued_row(r)) is not None
        ]

    def get_issued_period(self, report_id: int) -> IssuedPeriodRow | None:
        row = self._issued_row(
            self.db.execute(
                "SELECT * FROM issued_period_reports WHERE id = ?", (report_id,)
            ).fetchone()
        )
        if row is not None and not row["hash_ok"]:
            raise StoreError(
                f"hash mismatch on the frozen {row['level']} report "
                f"for {row['period_start'][:7]} v{row['version_no']}: "
                "its files no longer match the SHA-256 recorded at "
                "issue, so it is not served. Restore the backup or "
                "re-issue the period; nothing was changed"
            )
        return row

    def _latest_issued(self, level: str, period_start: str) -> IssuedPeriodRow | None:
        return self._issued_row(
            self.db.execute(
                "SELECT * FROM issued_period_reports WHERE level = ? "
                "AND period_start = ? AND status = 'issued' "
                "ORDER BY version_no DESC LIMIT 1",
                (level, period_start),
            ).fetchone()
        )

    def _delta_lines(
        self, then: SnapshotTotals | None, now: SnapshotTotals
    ) -> list[DeltaLineRow]:
        """Then/now lines, each naming what moved that line.

        A cause is named only when the identified parts account
        for the line's whole delta: a batch that arrived after
        issue, a send-back event, a delivered-final correction.
        Anything else reads "not known" rather than borrowing a
        neighbouring line's cause.
        """
        delta_lines: list[DeltaLineRow] = []
        if then is None:
            return delta_lines
        then_rows = {r["batch_id"]: r for r in then.get("batch_rows", [])}
        now_rows = {r["batch_id"]: r for r in now.get("batch_rows", [])}
        then_ids = set(then_rows) or set(then.get("batch_ids", []))
        new_batches = [now_rows[i] for i in sorted(set(now_rows) - then_ids)]
        removed_batches = [then_rows[i] for i in sorted(set(then_rows) - set(now_rows))]

        def correction_key(c: CorrectionRow) -> tuple[object, ...]:
            return (
                c["batch_name"],
                c["external_id"],
                c.get("previous_label"),
                c.get("new_label"),
                c["reason"],
                c["corrected_by"],
            )

        then_corrections = {
            correction_key(c)
            for c in then.get("corrections", [])
            if c["status"] != "withdrawn"
        } | {tuple(key) for key in then.get("correction_keys", [])}
        corrections_known = "corrections" in then or "correction_keys" in then
        new_corrections = [
            c
            for c in now.get("corrections", [])
            if c["status"] != "withdrawn"
            and corrections_known
            and correction_key(c) not in then_corrections
        ]

        def correction_text(c: CorrectionRow) -> str:
            return (
                f"correction {c['batch_name']} task {c['external_id']}: "
                f"{c.get('previous_label')} -> {c.get('new_label')} "
                f"({c['new_fact']}; {c['reason']}; {c['corrected_by']})"
            )

        def batch_text(row: SnapshotBatchRow, sign: int) -> str:
            verb = "new batch" if sign > 0 else "batch no longer in period"
            return (
                f"{verb} {row['name']} ({row['imported']} tasks, "
                f"recorded {row['recorded_date']})"
            )

        then_events = {e["id"]: e for e in then.get("rework_events", [])}
        now_events = {e["id"]: e for e in now.get("rework_events", [])}
        events_known = "rework_events" in then
        changed_events = (
            [
                (then_events.get(i), now_events.get(i))
                for i in sorted(set(then_events) | set(now_events))
                if then_events.get(i) != now_events.get(i)
            ]
            if events_known
            else []
        )

        def event_text(old: object, new: object) -> str:
            event = new or old
            if not isinstance(event, dict):
                raise ValueError(
                    "changed rework event is missing; refusing to name "
                    "its cause without it"
                )
            return (
                f"send-back task {event['external_id']} "
                f"({event['labeler_name']}, sent {event['sent_date']}"
                + (
                    f", {event['outcome']} {event['resolved_date']})"
                    if event.get("resolved_date")
                    else ", still open)"
                )
            )

        def cause(parts: list[tuple[int, str]], delta: int) -> str:
            named = [text for amount, text in parts if amount]
            if named and sum(amount for amount, _ in parts) == delta:
                return "; ".join(named)
            return "not known"

        def batch_parts(key: str) -> list[tuple[int, str]]:
            def value(row: SnapshotBatchRow) -> int:
                values = {
                    "imported": row["imported"],
                    "delivered": row["delivered"],
                    "ready": row["ready"],
                    "excluded": row["excluded"],
                    "unlabeled": row["unlabeled"],
                    "final_total": row["final_total"],
                    "delivery_versions": row["delivery_versions"],
                    "detection_batches": (1 if row["task_type"] == "detection" else 0),
                }
                return values.get(key, 0)

            return [(value(row), batch_text(row, 1)) for row in new_batches] + [
                (-value(row), batch_text(row, -1)) for row in removed_batches
            ]

        def line(measure: str, then_value: int, now_value: int, why: str) -> None:
            delta_lines.append(
                {
                    "measure": measure,
                    "then": then_value,
                    "now": now_value,
                    "delta": now_value - then_value,
                    "cause": why,
                }
            )

        for key in self._PERIOD_NUMERIC:
            t = then.get(key, 0)
            n = now.get(key, 0)
            if t == n:
                continue
            parts: list[tuple[int, str]] = batch_parts(key)
            if key == "delivery_versions":
                for batch_id in sorted(set(then_rows) & set(now_rows)):
                    diff = (
                        now_rows[batch_id]["delivery_versions"]
                        - then_rows[batch_id]["delivery_versions"]
                    )
                    if diff:
                        parts.append(
                            (
                                diff,
                                "delivery version recorded for "
                                f"{now_rows[batch_id]['name']}",
                            )
                        )
                parts.extend((1, correction_text(c)) for c in new_corrections)
            if key.startswith("rework_"):
                for old, new in changed_events:
                    if key == "rework_sent_back":
                        amount = (1 if new else 0) - (1 if old else 0)
                    elif key == "rework_reworked":
                        amount = (1 if new and new["outcome"] == "reworked" else 0) - (
                            1 if old and old["outcome"] == "reworked" else 0
                        )
                    elif key == "rework_recalled":
                        amount = (1 if new and new["outcome"] == "recalled" else 0) - (
                            1 if old and old["outcome"] == "recalled" else 0
                        )
                    else:  # still open
                        amount = (1 if new and not new["resolved_date"] else 0) - (
                            1 if old and not old["resolved_date"] else 0
                        )
                    if amount:
                        parts.append((amount, event_text(old, new)))
            if key in ("delivered", "ready", "unlabeled", "final_total"):
                # A send-back takes a final out; its return puts
                # one back. Counted per task, not per assignment.
                tasks: dict[tuple[int, str], tuple[bool, bool]] = {}
                for old, new in changed_events:
                    event = new or old
                    if event is None:
                        raise ValueError(
                            "changed rework event is missing; refusing to "
                            "count its final-label effect without it"
                        )
                    task = (event["batch_id"], event["external_id"])
                    was_open, is_open = tasks.get(task, (False, False))
                    tasks[task] = (
                        was_open or bool(old and not old["resolved_date"]),
                        is_open or bool(new and not new["resolved_date"]),
                    )
                for (batch_id, external_id), (was_open, is_open) in sorted(
                    tasks.items()
                ):
                    if was_open == is_open:
                        continue
                    amount = -1 if is_open else 1
                    if key == "unlabeled":
                        amount = -amount
                    if key == "delivered":
                        amount = 0
                    if amount:
                        batch_row = now_rows.get(batch_id)
                        name = batch_row["name"] if batch_row else ""
                        parts.append(
                            (
                                amount,
                                f"send-back task {external_id}"
                                + (f" in {name}" if name else ""),
                            )
                        )
            line(key, t, n, cause(parts, n - t))
        for label in sorted(
            set(then.get("per_label_final", {})) | set(now.get("per_label_final", {}))
        ):
            t = then.get("per_label_final", {}).get(label, 0)
            n = now.get("per_label_final", {}).get(label, 0)
            parts = [
                (row["per_label_final"].get(label, 0), batch_text(row, 1))
                for row in new_batches
            ] + [
                (-row["per_label_final"].get(label, 0), batch_text(row, -1))
                for row in removed_batches
            ]
            touched = any(
                label in (c.get("previous_label"), c.get("new_label"))
                for c in new_corrections
            )
            unknown = False
            if not then_rows:
                for c in new_corrections:
                    amount = (1 if c.get("new_label") == label else 0) - (
                        1 if c.get("previous_label") == label else 0
                    )
                    parts.append((amount, correction_text(c)))
            # An old batch whose final count for this label moved by
            # more than its corrections: a send-back task in that
            # batch leaving or returning is the named remainder;
            # anything else stays not known.
            for batch_id in sorted(set(then_rows) & set(now_rows)):
                moved = now_rows[batch_id]["per_label_final"].get(label, 0) - then_rows[
                    batch_id
                ]["per_label_final"].get(label, 0)
                batch_corrections = [
                    c
                    for c in now.get("corrections", [])
                    if c["status"] != "withdrawn"
                    and c["batch_name"] == now_rows[batch_id]["name"]
                ]
                corrected = sum(
                    (1 if c.get("new_label") == label else 0)
                    - (1 if c.get("previous_label") == label else 0)
                    for c in batch_corrections
                )
                # A correction already inside the issued figures
                # moves nothing now; only one that accounts for
                # part of this batch's move is named.
                if (
                    moved
                    and corrected
                    and (corrected > 0) == (moved > 0)
                    and abs(corrected) <= abs(moved)
                ):
                    for c in batch_corrections:
                        amount = (1 if c.get("new_label") == label else 0) - (
                            1 if c.get("previous_label") == label else 0
                        )
                        if amount:
                            parts.append((amount, correction_text(c)))
                    remainder = moved - corrected
                else:
                    remainder = moved
                if not remainder:
                    continue
                batch_events = [
                    e for e in now_events.values() if e["batch_id"] == batch_id
                ]
                if batch_events and events_known:
                    names = ", ".join(sorted({e["external_id"] for e in batch_events}))
                    parts.append(
                        (
                            remainder,
                            f"send-back task {names} in {now_rows[batch_id]['name']}",
                        )
                    )
                else:
                    unknown = True
            if t != n or touched:
                line(
                    f"final {label}",
                    t,
                    n,
                    "not known" if unknown else cause(parts, n - t),
                )
        for name in sorted(
            set(then.get("final_counts", {})) | set(now.get("final_counts", {}))
        ):
            t = then.get("final_counts", {}).get(name, 0)
            n = now.get("final_counts", {}).get(name, 0)
            if t == n:
                continue
            parts = [
                (row["final_counts"].get(name, 0), batch_text(row, 1))
                for row in new_batches
            ] + [
                (-row["final_counts"].get(name, 0), batch_text(row, -1))
                for row in removed_batches
            ]
            for c in new_corrections:
                amount = (1 if name == "adjudicated" else 0) - (
                    1 if c.get("previous_provenance") == name else 0
                )
                parts.append((amount, correction_text(c)))
            line(f"provenance {name}", t, n, cause(parts, n - t))
        for name in sorted(
            set(then.get("per_labeler", {})) | set(now.get("per_labeler", {}))
        ):
            then_person = then.get("per_labeler", {}).get(name)
            now_person = now.get("per_labeler", {}).get(name)
            t = then_person.get("matched_final", 0) if then_person else 0
            n = now_person.get("matched_final", 0) if now_person else 0
            if t == n:
                continue
            parts = []
            for c in new_corrections:
                correction_diff = c.get("diff") or {}
                profiles = (
                    correction_diff.get("profiles")
                    if isinstance(correction_diff, dict)
                    else None
                )
                amount = 0
                if isinstance(profiles, dict):
                    profile = profiles.get(name)
                    if isinstance(profile, dict):
                        amount = int(profile.get("matched_final", 0) or 0)
                parts.append((amount, correction_text(c)))
            line(f"{name} matched final", t, n, cause(parts, n - t))
        pooled_then: PooledRow = then.get("pooled_original") or {}
        pooled_now: PooledRow = now.get("pooled_original") or {}
        if (
            pooled_then.get("raw_agreed") == pooled_now.get("raw_agreed")
            and pooled_then.get("raw_compared") == pooled_now.get("raw_compared")
            and any(d["delta"] for d in delta_lines)
        ):
            line(
                "agreed original (answers unchanged)",
                pooled_then.get("raw_agreed", 0),
                pooled_now.get("raw_agreed", 0),
                "original answers unchanged",
            )
        then_split = {r["project"]: r for r in (then.get("project_split") or [])}
        now_split = {r["project"]: r for r in (now.get("project_split") or [])}
        for name in sorted(set(then_split) | set(now_split)):
            if name == "Total":
                continue
            then_row = then_split.get(name)
            now_row = now_split.get(name)
            t = then_row.get("imported", 0) if then_row else 0
            n = now_row.get("imported", 0) if now_row else 0
            if t != n:
                parts = [
                    (row["imported"], batch_text(row, 1))
                    for row in new_batches
                    if (row["project_name"] or "Unassigned") == name
                ] + [
                    (-row["imported"], batch_text(row, -1))
                    for row in removed_batches
                    if (row["project_name"] or "Unassigned") == name
                ]
                line(
                    f"project {name} imported",
                    t,
                    n,
                    cause(parts, n - t),
                )
        return delta_lines

    def period_view(self, level: str, period: str) -> PeriodViewRow:
        start, end, children = self._period_bounds(level, period)
        missing: list[str] = []
        child_versions: list[ChildVersionRow] = []
        for child_level, child_period in children:
            child_start, _, _ = self._period_bounds(child_level, child_period)
            issued = self._latest_issued(child_level, child_start)
            if issued is None:
                missing.append(child_period)
            else:
                child_versions.append(
                    {
                        "level": child_level,
                        "period": child_period,
                        "version_no": issued["version_no"],
                        "report_id": issued["id"],
                    }
                )
        issued = self._latest_issued(level, start)
        now = self._period_snapshot(start, end)
        then = issued["totals"] if issued else None
        delta_lines = self._delta_lines(then, now)
        built_on_withdrawn: list[str] = []
        if issued:
            for child in issued["child_versions"]:
                row = self.get_issued_period(child["report_id"])
                if row and row["status"] == "withdrawn":
                    built_on_withdrawn.append(child["period"])
        return {
            "level": level,
            "period": period,
            "start": start,
            "end": end,
            "fiscal_start_month": self.fiscal_start_month(),
            "missing_children": missing,
            "child_versions": child_versions,
            "issued": issued,
            "then": then,
            "now": now,
            "delta_lines": delta_lines,
            "built_on_withdrawn": built_on_withdrawn,
        }
