"""Issuing and withdrawing period reports, with child-drift checks
and project history recording."""

import datetime
import hashlib
import json
import sqlite3
from collections.abc import Sequence
from typing import TYPE_CHECKING

from .store_common import (
    StoreError,
    actual_date,
    check_name_length,
    check_no_control_chars,
    check_text_length,
    now_iso,
)
from .store_contract import StoreContract
from .store_periods_issue_types import (
    DeltaLineRow,
    IssuedPeriodRow,
    IssuePayload,
    PeriodViewRow,
    SnapshotTotals,
)


class StorePeriodsIssueMixin(StoreContract):
    if TYPE_CHECKING:
        # Provided by sibling period mixins in the Store MRO.

        def get_issued_period(self, report_id: int) -> IssuedPeriodRow | None: ...

        def period_view(self, level: str, period: str) -> PeriodViewRow: ...

        def _sum_child_totals(
            self, child_totals: Sequence[SnapshotTotals], live: SnapshotTotals
        ) -> SnapshotTotals: ...

        def _delta_lines(
            self, then: SnapshotTotals | None, now: SnapshotTotals
        ) -> list[DeltaLineRow]: ...

    def _check_child_drift(
        self,
        level: str,
        child_totals: Sequence[SnapshotTotals],
        totals: SnapshotTotals,
        live: SnapshotTotals,
    ) -> None:
        """Structural drift refuses; events/corrections are delta.

        "Then" is the sum of issued children even when the parent
        is issued after a correction or a January rework: those
        appear as named then/now/delta lines on the parent. A batch
        that belongs to a child period but was never in the issued
        child (late batch, reversed import) is structural: refuse
        naming it until the child is re-issued, so issued totals
        never sit beside agreement over other batches.
        """
        drift = []
        child_ids = set(totals.get("batch_ids", []))
        live_ids = set(live.get("batch_ids", []))
        if child_ids or live_ids:
            if child_ids != live_ids:
                drift.append(
                    "batches: issued children "
                    + (", ".join(sorted(totals.get("batches", []))) or "none")
                    + "; live "
                    + (", ".join(sorted(live.get("batches", []))) or "none")
                )
        elif set(totals.get("batches", [])) != set(live.get("batches", [])):
            drift.append(
                "batches: issued children "
                + (", ".join(sorted(totals.get("batches", []))) or "none")
                + "; live "
                + (", ".join(sorted(live.get("batches", []))) or "none")
            )
        if totals["imported"] != live["imported"]:
            drift.append(
                f"imported: issued children {totals['imported']}, "
                f"live {live['imported']}"
            )
        if totals.get("detection_batches", 0) != live.get("detection_batches", 0):
            drift.append(
                "detection_batches: issued children "
                f"{totals.get('detection_batches', 0)}, "
                f"live {live.get('detection_batches', 0)}"
            )
        if drift:
            child_name = "month" if level == "quarter" else "quarter"
            raise StoreError(
                f"cannot issue this {level}: live data has drifted "
                "from its issued children — "
                + "; ".join(drift)
                + f". Re-issue the affected child {child_name} "
                "first (new version, with its reason), then issue "
                f"this {level}. Nothing was issued"
            )

    def issue_period(
        self,
        level: str,
        period: str,
        issuer: str | None,
        issued_date: str | None,
        note: str | None = None,
        no_note: bool = False,
        reason: str | None = None,
    ) -> IssuedPeriodRow | None:
        check_no_control_chars(issuer or "", "who issues this report")
        check_no_control_chars(note or "", "issued-period note", allow_newlines=True)
        check_no_control_chars(
            reason or "", "issued-period reason", allow_newlines=True
        )
        issuer = (issuer or "").strip()
        issued_date = (issued_date or "").strip()
        note = (note or "").strip()
        if not issuer:
            raise StoreError("name who issues this report; nothing was issued")
        check_name_length(issuer, "who issues this report")
        check_text_length((reason or "").strip(), "issued-period reason")
        # Issuing already happened, so a tomorrow issue date (the
        # one-day typo at month closing) is refused by name.
        checked_issue_date = actual_date(issued_date, "issue date")
        if checked_issue_date is None:
            raise StoreError("enter the issue date (YYYY-MM-DD); nothing was issued")
        issued_date = checked_issue_date
        issued_on = datetime.date.fromisoformat(issued_date)
        if not note and not no_note:
            raise StoreError(
                "write a note, or explicitly confirm no note; nothing was issued"
            )
        if len(note) > 50000:
            raise StoreError(
                f"issued-period note is {len(note)} characters; "
                "the limit is 50000; shorten it; nothing was issued"
            )
        if self.fiscal_start_month() is None:
            raise StoreError(
                "choose the fiscal-year start month first (Periods "
                "page); no fiscal calendar is assumed and nothing "
                "was issued"
            )
        start, _, _ = self._period_bounds(level, period)
        # Version standing before we take the write lock: a version
        # that appears while we wait is a concurrent issue, and the
        # reason typed for this attempt does not authorise another.
        pre_latest = max(
            [
                r["version_no"]
                for r in self.list_issued_periods()
                if r["level"] == level and r["period_start"] == start
            ],
            default=0,
        )
        with self._lock:
            try:
                self.db.execute("BEGIN IMMEDIATE")
            except sqlite3.Error:
                raise StoreError(
                    f"the database was busy issuing {level} "
                    f"{period}; nothing was issued, try again"
                ) from None
            try:
                report_id = self._issue_period_locked(
                    level,
                    period,
                    issuer,
                    issued_date,
                    issued_on,
                    note,
                    reason,
                    pre_latest,
                )
                self.db.commit()
            except StoreError:
                self.db.rollback()
                raise
            except sqlite3.Error:
                self.db.rollback()
                raise StoreError(
                    f"issuing {level} {period} was refused by the "
                    "database (a concurrent issue may have won); "
                    "nothing was issued by this attempt"
                ) from None
            return self.get_issued_period(report_id)

    def _issue_period_locked(
        self,
        level: str,
        period: str,
        issuer: str,
        issued_date: str,
        issued_on: datetime.date,
        note: str,
        reason: str | None,
        pre_latest: int,
    ) -> int:
        view = self.period_view(level, period)
        if issued_on < datetime.date.fromisoformat(view["start"]):
            raise StoreError(
                f"issue date {issued_date} is before this {level} "
                f"starts ({view['start']}); nothing was issued"
            )
        date_warning = None
        if (issued_on - datetime.date.fromisoformat(view["end"])).days > 366:
            date_warning = (
                f"Warning: issue date {issued_date} is more than "
                f"366 days after this {level} ends ({view['end']}); "
                "recorded as entered."
            )
        elif issued_on <= datetime.date.fromisoformat(view["end"]):
            # Issued while the period still runs: the same face
            # warning as a very late issue, recorded as entered.
            date_warning = (
                f"Warning: issue date {issued_date} is before this "
                f"{level} ends ({view['end']}); the {level} had not "
                "finished when issued; recorded as entered."
            )
        if view["missing_children"]:
            child_name = "month" if level == "quarter" else "quarter"
            raise StoreError(
                f"cannot issue this {level}: {child_name}(s) "
                + ", ".join(view["missing_children"])
                + " not issued yet. Nothing was issued and nothing "
                "was estimated"
            )
        existing = [
            r
            for r in self.list_issued_periods()
            if r["level"] == level and r["period_start"] == view["start"]
        ]
        latest = max([r["version_no"] for r in existing], default=0)
        if latest != pre_latest:
            raise StoreError(
                f"this {level} was just issued as v{latest} by a "
                "concurrent attempt; re-issuing again needs a new "
                "reason. Nothing was issued by this attempt"
            )
        if existing and not (reason or "").strip():
            raise StoreError(
                "re-issuing creates a new version beside the old "
                "one and needs a written reason; nothing was issued"
            )
        if existing:
            standing = existing[-1]
            if (
                standing["issuer"] == issuer
                and standing["issued_date"] == issued_date
                and (standing["note"] or None) == (note or None)
                and (standing["reason"] or None) == ((reason or "").strip() or None)
            ):
                raise StoreError(
                    f"this {level} already stands issued as "
                    f"v{latest} with the same issuer, date, note "
                    "and reason; that identical re-issue is refused "
                    "so a double submission cannot mint versions. "
                    "Re-issuing again needs a new reason naming "
                    "what changed. Nothing was issued"
                )
        if level == "month":
            totals = view["now"]
        else:
            child_totals: list[SnapshotTotals] = []
            for c in view["child_versions"]:
                child = self.get_issued_period(c["report_id"])
                if child is None:
                    raise StoreError(
                        f"issued child {c['period']} v{c['version_no']} "
                        "no longer exists; nothing was issued"
                    )
                child_totals.append(child["totals"])
            totals = self._sum_child_totals(child_totals, view["now"])
            self._check_child_drift(level, child_totals, totals, view["now"])
        delta_lines = self._delta_lines(totals, view["now"])
        version_no = latest + 1
        payload: IssuePayload = {
            "level": level,
            "period": period,
            "start": view["start"],
            "end": view["end"],
            "version_no": version_no,
            "fiscal_start_month": view["fiscal_start_month"],
            "belonging_rule": "batch creation date (QA lead)",
            "issuer": issuer,
            "issued_date": issued_date,
            "issue_date_warning": date_warning,
            "note": note or None,
            "reason": (reason or "").strip() or None,
            "child_versions": view["child_versions"],
            "totals": {k: v for k, v in totals.items() if k != "corrections"},
            "now_totals": {k: v for k, v in view["now"].items() if k != "corrections"},
            "delta_lines": delta_lines,
        }
        report_json = json.dumps(
            payload, ensure_ascii=False, indent=2, default=str
        ).encode("utf-8")
        lines = [
            f"# {level.capitalize()} report — {period} "
            f"({view['start']} to {view['end']}) v{version_no}",
            "",
            f"- Fiscal year starts in month "
            f"{view['fiscal_start_month']} (QA lead's named setting)",
            "- A batch belongs by its creation date (QA lead).",
            f"- Issued by {issuer} on {issued_date}."
            + (f" Note: {note}" if note else " No note (confirmed)."),
        ]
        if date_warning:
            lines.append(f"- {date_warning}")
        if payload["reason"]:
            lines.append(f"- Re-issue reason: {payload['reason']}")
        if view["child_versions"]:
            lines.append(
                "- Built from issued "
                + ", ".join(
                    f"{c['period']} v{c['version_no']}" for c in view["child_versions"]
                )
                + "."
            )
        lines += [
            "",
            f"Imported {totals['imported']} = delivered "
            f"{totals['delivered']} + ready {totals.get('ready', 0)} "
            f"+ excluded {totals['excluded']} "
            f"+ unlabeled {totals['unlabeled']}.",
            f"Finals {totals['final_total']}: "
            + ", ".join(f"{k} {v}" for k, v in sorted(totals["final_counts"].items()))
            + ".",
            "Final labels: "
            + (
                ", ".join(
                    f"{k} {v}" for k, v in sorted(totals["per_label_final"].items())
                )
                or "none"
            )
            + ".",
            f"Deliveries (versions) {totals['delivery_versions']}. "
            f"Send-backs {totals['rework_sent_back']} sent, "
            f"{totals['rework_reworked']} reworked, "
            f"{totals['rework_still_open']} still open.",
            f"Detection batches {totals['detection_batches']} "
            "(counted and named, never pooled into label "
            "agreement).",
        ]
        pooled = totals.get("pooled_original") or {}
        if pooled.get("raw_compared"):
            lines.append(
                f"Pooled original agreement "
                f"{pooled['raw_agreed']}/{pooled['raw_compared']} "
                f"(recomputed from answers, never averaged)."
            )
        if totals.get("pooled_note"):
            lines.append(f"- {totals['pooled_note']}")
        lines += [
            "",
            "## Projects",
            "",
            "Project grouping is the QA lead's named answer at "
            "import; No project counts as Unassigned. Rows "
            "plus Unassigned sum to Total exactly.",
            "",
        ]
        for row in totals.get("project_split") or []:
            lines.append(
                f"- {row['project']}: imported {row['imported']} = "
                f"delivered {row['delivered']} "
                f"+ ready {row.get('ready', 0)} + excluded "
                f"{row['excluded']} + unlabeled {row['unlabeled']}; "
                f"detection delivered {row['detection_delivered']}; "
                f"classification finals "
                f"{row['classification_finals']} (agreed "
                f"{row['finals_agreed']}, adjudicated "
                f"{row['finals_adjudicated']}, single "
                f"{row['finals_single']}); compared original "
                f"{row['agreed_original']}/{row['compared_original']}"
                + (f" ({row['agreement_note']})" if row.get("agreement_note") else "")
            )
        if delta_lines:
            lines += [
                "",
                "## Then / now / delta",
                "",
                "Then is the sum of the issued child versions "
                "named above; now is current data. Every "
                "difference is a named line, never a silent "
                "restatement.",
                "",
            ]
            for d in delta_lines:
                lines.append(
                    f"- {d['measure']}: then {d['then']}, "
                    f"now {d['now']}, delta {d['delta']:+d} "
                    f"({d['cause']})"
                )
        lines += ["", "## Labelers", ""]
        for name, profile in sorted(totals["per_labeler"].items()):
            lines.append(
                f"- {name}: matched final "
                f"{profile['matched_final']}/"
                f"{profile['compared_final']} "
                f"({profile['status']})"
            )
        report_md = ("\n".join(lines) + "\n").encode("utf-8")
        cur = self.db.execute(
            "INSERT INTO issued_period_reports (level,"
            " period_start, period_end, fiscal_start_month,"
            " version_no, status, issuer, issued_date, issued_at,"
            " note, reason, child_versions_json, totals_json,"
            " report_md, report_json, md_sha256, json_sha256,"
            " supersedes_id) VALUES (?,?,?,?,?,'issued',?,?,?,?,"
            "?,?,?,?,?,?,?,?)",
            (
                level,
                view["start"],
                view["end"],
                view["fiscal_start_month"],
                version_no,
                issuer,
                issued_date,
                now_iso(),
                note or None,
                (reason or "").strip() or None,
                json.dumps(view["child_versions"]),
                json.dumps(payload["totals"], ensure_ascii=False, default=str),
                report_md,
                report_json,
                hashlib.sha256(report_md).hexdigest(),
                hashlib.sha256(report_json).hexdigest(),
                existing[-1]["id"] if existing else None,
            ),
        )
        if cur.lastrowid is None:
            raise StoreError(
                f"issuing {level} {period} recorded no report id; nothing was issued"
            )
        return cur.lastrowid

    def withdraw_issued_period(
        self, report_id: int, reason: str | None, actor: str | None
    ) -> IssuedPeriodRow | None:
        check_no_control_chars(
            reason or "",
            "issued-report withdrawal reason",
            allow_newlines=True,
        )
        check_no_control_chars(actor or "", "who withdraws it")
        reason_text = (reason or "").strip()
        actor_text = (actor or "").strip()
        if not reason_text or not actor_text:
            raise StoreError(
                "withdrawing an issued report needs a reason and "
                "who withdraws it; nothing changed"
            )
        with self._lock:
            try:
                self.db.execute("BEGIN IMMEDIATE")
            except sqlite3.Error:
                raise StoreError(
                    "the database was busy withdrawing that report; "
                    "nothing changed, try again"
                ) from None
            try:
                row = self.get_issued_period(report_id)
                if row is None:
                    raise StoreError(
                        "that issued report does not exist; nothing changed"
                    )
                if row["status"] == "withdrawn":
                    raise StoreError(
                        "that version is already withdrawn; its "
                        "reason stands and nothing changed"
                    )
                cur = self.db.execute(
                    "UPDATE issued_period_reports "
                    "SET status='withdrawn', withdrawn_by=?, "
                    "withdrawn_at=?, withdraw_reason=? "
                    "WHERE id=? AND status != 'withdrawn'",
                    (actor_text, now_iso(), reason_text, report_id),
                )
                if cur.rowcount != 1:
                    raise StoreError(
                        "that version is already withdrawn; its "
                        "reason stands and nothing changed"
                    )
                self.db.commit()
            except StoreError:
                self.db.rollback()
                raise
            except sqlite3.Error:
                self.db.rollback()
                raise StoreError(
                    "withdrawing that report was refused by the "
                    "database; nothing changed"
                ) from None
            return self.get_issued_period(report_id)
