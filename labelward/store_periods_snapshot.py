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
        corrections: list[CorrectionRow] = [c for c in month["corrections"]]
        # Issued periods attribute send-backs to their event month
        # and carry still-open across months, over every batch.
        # The month page instead sums its printed batch rows
        # (batches created in the period), so its rework totals
        # must not be borrowed here: an October send-back still
        # open in December would vanish from the issued quarter.
        rework = self._rework_counts(self._rework_events(), start, end)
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
        delta_lines: list[DeltaLineRow] = []
        if then is None:
            return delta_lines
        causes = (
            "; ".join(
                f"{c['batch_name']} task {c['external_id']}: "
                f"{c.get('previous_label')} -> {c.get('new_label')} "
                f"({c['new_fact']}; {c['reason']}; "
                f"{c['corrected_by']})"
                for c in now.get("corrections", [])
                if c["status"] != "withdrawn"
            )
            or "current data differs from the issued report"
        )

        def line(measure: str, then_value: int, now_value: int) -> None:
            delta_lines.append(
                {
                    "measure": measure,
                    "then": then_value,
                    "now": now_value,
                    "delta": now_value - then_value,
                    "cause": causes,
                }
            )

        for key in self._PERIOD_NUMERIC:
            if then.get(key, 0) != now.get(key, 0):
                line(key, then.get(key, 0), now.get(key, 0))
        for label in sorted(
            set(then.get("per_label_final", {})) | set(now.get("per_label_final", {}))
        ):
            t = then.get("per_label_final", {}).get(label, 0)
            n = now.get("per_label_final", {}).get(label, 0)
            if t != n or causes != "current data differs from the issued report":
                line(f"final {label}", t, n)
        for name in sorted(
            set(then.get("final_counts", {})) | set(now.get("final_counts", {}))
        ):
            t = then.get("final_counts", {}).get(name, 0)
            n = now.get("final_counts", {}).get(name, 0)
            if t != n:
                line(f"provenance {name}", t, n)
        for name in sorted(
            set(then.get("per_labeler", {})) | set(now.get("per_labeler", {}))
        ):
            then_person = then.get("per_labeler", {}).get(name)
            now_person = now.get("per_labeler", {}).get(name)
            t = then_person.get("matched_final", 0) if then_person else 0
            n = now_person.get("matched_final", 0) if now_person else 0
            if t != n:
                line(f"{name} matched final", t, n)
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
                delta_lines.append(
                    {
                        "measure": f"project {name} imported",
                        "then": t,
                        "now": n,
                        "delta": n - t,
                        "cause": "batch project assignment changed "
                        "after issue; the issued report "
                        "stays frozen",
                    }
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
