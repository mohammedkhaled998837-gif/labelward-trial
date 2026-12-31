"""Per-project split of period totals, the fiscal calendar, and
period bounds."""

import re
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, ClassVar, Literal, TypedDict

from .store_common import (
    StoreError,
    check_name_length,
    check_no_control_chars,
    check_text_length,
    identity_key,
    now_iso,
)
from .store_contract import StoreContract

if TYPE_CHECKING:
    pass


class FiscalSettingRow(TypedDict):
    fiscal_start_month: int
    set_by: str
    set_at: str
    change_reason: str | None


PeriodNumericKey = Literal[
    "imported",
    "delivered",
    "ready",
    "excluded",
    "unlabeled",
    "final_total",
    "delivery_versions",
    "rework_sent_back",
    "rework_reworked",
    "rework_recalled",
    "rework_still_open",
    "detection_batches",
]

SplitNumericKey = Literal[
    "imported",
    "delivered",
    "ready",
    "excluded",
    "unlabeled",
    "detection_delivered",
    "classification_finals",
    "finals_agreed",
    "finals_adjudicated",
    "finals_single",
    "compared_original",
    "agreed_original",
]

SPLIT_NUMERIC_KEYS: tuple[SplitNumericKey, ...] = (
    "imported",
    "delivered",
    "ready",
    "excluded",
    "unlabeled",
    "detection_delivered",
    "classification_finals",
    "finals_agreed",
    "finals_adjudicated",
    "finals_single",
    "compared_original",
    "agreed_original",
)


class _SplitRowBase(TypedDict):
    """One per-project split row, as _project_split builds it."""

    project: str
    project_id: int | None
    per_label_final: dict[str, int]
    imported: int
    delivered: int
    ready: int
    excluded: int
    unlabeled: int
    detection_delivered: int
    classification_finals: int
    finals_agreed: int
    finals_adjudicated: int
    finals_single: int
    compared_original: int
    agreed_original: int


class SplitRow(_SplitRowBase, total=False):
    """A split row once its agreement note is named; a row read
    back from an older issued snapshot may lack the note."""

    agreement_note: str | None


class SplitBatchRow(TypedDict, total=False):
    """The per-batch month fields the project split sums."""

    project_name: str | None
    project_id: int | None
    imported: int
    delivered: int
    ready: int
    excluded: int
    unlabeled: int
    detection_delivered: int
    classification_finals: int
    finals_agreed: int
    finals_adjudicated: int
    finals_single: int
    compared_original: int
    agreed_original: int
    final_counts: Mapping[str, int] | None
    per_label_final: Mapping[str, int] | None


class MonthTotalsRow(TypedDict):
    """The month totals block: the plain sum of the batch rows."""

    imported: int
    delivered: int
    ready: int
    excluded: int
    unlabeled: int
    final_total: int
    final_counts: dict[str, int]
    per_label_final: dict[str, int]
    delivery_versions: int
    rework_sent_back: int
    rework_reworked: int
    rework_recalled: int
    rework_still_open: int


class PeriodTotalsRow(TypedDict, total=False):
    """The period totals the split is reconciled against."""

    imported: int
    delivered: int
    ready: int
    excluded: int
    unlabeled: int


class StorePeriodsSplitMixin(StoreContract):
    _SPLIT_NUMERIC: ClassVar[tuple[SplitNumericKey, ...]] = SPLIT_NUMERIC_KEYS

    @classmethod
    def _split_row(cls, project: str, project_id: int | None = None) -> SplitRow:
        return {
            "project": project,
            "project_id": project_id,
            "per_label_final": {},
            "imported": 0,
            "delivered": 0,
            "ready": 0,
            "excluded": 0,
            "unlabeled": 0,
            "detection_delivered": 0,
            "classification_finals": 0,
            "finals_agreed": 0,
            "finals_adjudicated": 0,
            "finals_single": 0,
            "compared_original": 0,
            "agreed_original": 0,
        }

    @staticmethod
    def _split_display_name(name: str, project_id: int | None) -> str:
        # A real project may itself be named Total or Unassigned;
        # its row then says so, so it never merges into the
        # synthetic Unassigned/Total rows beside it.
        if project_id is not None and identity_key(name) in (
            "total",
            "unassigned",
        ):
            return f"{name} (project)"
        return name

    @classmethod
    def _project_split(cls, batches: Sequence[SplitBatchRow]) -> list[SplitRow]:
        rows: dict[tuple[str, int | str], SplitRow] = {}
        order: list[tuple[str, int | str]] = []
        for batch in batches:
            project_id = batch.get("project_id")
            raw_name = batch.get("project_name")
            if project_id is not None:
                key: tuple[str, int | str] = ("project", project_id)
                name = cls._split_display_name(raw_name or "Unassigned", project_id)
            elif raw_name:
                key = ("name", identity_key(raw_name))
                name = raw_name
            else:
                key = ("unassigned", "")
                name = "Unassigned"
            if key not in rows:
                rows[key] = cls._split_row(name, project_id)
                order.append(key)
            row = rows[key]
            row["imported"] += batch.get("imported", 0)
            row["delivered"] += batch.get("delivered", 0)
            row["ready"] += batch.get("ready", 0)
            row["excluded"] += batch.get("excluded", 0)
            row["unlabeled"] += batch.get("unlabeled", 0)
            row["detection_delivered"] += batch.get("detection_delivered", 0)
            row["classification_finals"] += batch.get("classification_finals", 0)
            row["compared_original"] += batch.get("compared_original", 0)
            row["agreed_original"] += batch.get("agreed_original", 0)
            counts = batch.get("final_counts") or {}
            row["finals_agreed"] += counts.get("agreed", 0)
            row["finals_adjudicated"] += counts.get("adjudicated", 0)
            row["finals_single"] += counts.get("single-labeled", 0)
            for label, n in (batch.get("per_label_final") or {}).items():
                row["per_label_final"][label] = row["per_label_final"].get(label, 0) + n
        if ("unassigned", "") not in rows:
            rows[("unassigned", "")] = cls._split_row("Unassigned")
            order.append(("unassigned", ""))
        total = cls._split_row("Total")
        for row_key in order:
            for numeric_key in cls._SPLIT_NUMERIC:
                total[numeric_key] += rows[row_key][numeric_key]
            for label, n in rows[row_key]["per_label_final"].items():
                total["per_label_final"][label] = (
                    total["per_label_final"].get(label, 0) + n
                )
        split = [rows[row_key] for row_key in order] + [total]
        for row in split:
            row["agreement_note"] = (
                None
                if row["compared_original"]
                else "not measurable: no compared classification answers"
            )
        return split

    @classmethod
    def _check_project_split(
        cls, split: Sequence[SplitRow], totals: PeriodTotalsRow
    ) -> None:
        total = next(
            (
                r
                for r in split
                if r["project"] == "Total" and r.get("project_id") is None
            ),
            None,
        )
        if total is None:
            raise StoreError("project split has no Total row; nothing was issued")
        for key in ("imported", "delivered", "ready", "excluded", "unlabeled"):
            if total[key] != totals.get(key, 0):
                raise StoreError(
                    f"project split {key} rows sum to {total[key]} "
                    f"but the period total is {totals.get(key, 0)}; "
                    "nothing was issued until they reconcile"
                )
        parts = [r for r in split if r is not total]
        for key in cls._SPLIT_NUMERIC:
            summed = sum(r[key] for r in parts)
            if summed != total[key]:
                raise StoreError(
                    f"project split {key}: project rows plus "
                    f"Unassigned sum to {summed}, Total says "
                    f"{total[key]}; nothing was issued"
                )

    @classmethod
    def _merge_project_splits(
        cls, splits: Sequence[Sequence[SplitRow] | None]
    ) -> list[SplitRow]:
        rows: dict[tuple[str, int | str], SplitRow] = {}
        order: list[tuple[str, int | str]] = []
        for split in splits:
            for entry in split or []:
                project_id = entry.get("project_id")
                if entry["project"] == "Total" and project_id is None:
                    continue
                if project_id is not None:
                    row_key: tuple[str, int | str] = ("project", project_id)
                    name = cls._split_display_name(entry["project"], project_id)
                elif entry["project"] == "Unassigned":
                    row_key = ("unassigned", "")
                    name = "Unassigned"
                else:
                    row_key = ("name", identity_key(entry["project"]))
                    name = entry["project"]
                if row_key not in rows:
                    rows[row_key] = cls._split_row(name, project_id)
                    order.append(row_key)
                for key in cls._SPLIT_NUMERIC:
                    rows[row_key][key] += entry.get(key, 0)
                for label, n in (entry.get("per_label_final") or {}).items():
                    rows[row_key]["per_label_final"][label] = (
                        rows[row_key]["per_label_final"].get(label, 0) + n
                    )
        if ("unassigned", "") not in rows:
            rows[("unassigned", "")] = cls._split_row("Unassigned")
            order.append(("unassigned", ""))
        total = cls._split_row("Total")
        for row_key in order:
            for numeric_key in cls._SPLIT_NUMERIC:
                total[numeric_key] += rows[row_key][numeric_key]
            for label, n in rows[row_key]["per_label_final"].items():
                total["per_label_final"][label] = (
                    total["per_label_final"].get(label, 0) + n
                )
        merged = [rows[row_key] for row_key in order] + [total]
        for row in merged:
            row["agreement_note"] = (
                None
                if row["compared_original"]
                else "not measurable: no compared classification answers"
            )
        return merged

    # ------------------------------------------------ issued periods
    # Owner: the QA lead. Fiscal-year start is a named setting,
    # nothing preselected; a quarter is exactly its 3 issued
    # months and a year its 4 issued quarters. Issued reports
    # are frozen
    # versions with hashes; corrections show as then/now/delta.

    _PERIOD_NUMERIC: ClassVar[tuple[PeriodNumericKey, ...]] = (
        "imported",
        "delivered",
        "ready",
        "excluded",
        "unlabeled",
        "final_total",
        "delivery_versions",
        "rework_sent_back",
        "rework_reworked",
        "rework_recalled",
        "rework_still_open",
        "detection_batches",
    )

    def fiscal_start_month(self) -> int | None:
        row = self.db.execute(
            "SELECT fiscal_start_month FROM period_settings WHERE id=1"
        ).fetchone()
        if not row or row["fiscal_start_month"] is None:
            return None
        return int(row["fiscal_start_month"])

    def fiscal_setting(self) -> FiscalSettingRow | None:
        """The recorded fiscal-year setting row, or None when no
        start has been named. Only the current setting is kept."""
        row = self.db.execute(
            "SELECT fiscal_start_month, set_by, set_at, change_reason"
            " FROM period_settings WHERE id=1"
        ).fetchone()
        if not row or row["fiscal_start_month"] is None:
            return None
        return {
            "fiscal_start_month": int(row["fiscal_start_month"]),
            "set_by": row["set_by"] or "",
            "set_at": row["set_at"] or "",
            "change_reason": row["change_reason"],
        }

    def set_fiscal_start_month(
        self, month: int | str | None, actor: str | None, reason: str | None = None
    ) -> int:
        check_no_control_chars(actor or "", "who sets the fiscal year")
        check_no_control_chars(
            reason or "", "fiscal-year change reason", allow_newlines=True
        )
        actor = (actor or "").strip()
        if not actor:
            raise StoreError("name who sets the fiscal year; nothing was changed")
        check_name_length(actor, "who sets the fiscal year")
        check_text_length((reason or "").strip(), "fiscal-year change reason")
        if isinstance(month, str):
            # Read as typed: raw int() also reads 1_0 as month 10,
            # +4, and control padding stripped away, silently
            # starting the fiscal year in a month nobody chose.
            check_no_control_chars(month, "fiscal-year start month")
            if not re.fullmatch(r"[ \t]*\d{1,2}[ \t]*", month):
                raise StoreError(
                    "fiscal-year start month must be a plain month "
                    f"number 1-12, got {month!r}; nothing was changed"
                )
            month_no = int(month.strip(" \t"))
        elif isinstance(month, int) and not isinstance(month, bool):
            month_no = month
        else:
            raise StoreError(
                "choose the fiscal-year start month; nothing is "
                "preselected and nothing was changed"
            )
        if not 1 <= month_no <= 12:
            raise StoreError(
                "fiscal-year start month must be 1-12; nothing was changed"
            )
        current = self.fiscal_start_month()
        if current is not None and current != month_no:
            if not (reason or "").strip():
                raise StoreError(
                    "changing the fiscal-year start needs a written "
                    "reason; issued periods keep their calendar"
                )
            moved = []
            for row in self.list_issued_periods():
                if row["level"] != "month":
                    continue
                y, m = int(row["period_start"][:4]), int(row["period_start"][5:7])
                old_fy = (y, current) if m >= current else (y - 1, current)
                new_fy = (y, month_no) if m >= month_no else (y - 1, month_no)
                if old_fy != new_fy:
                    moved.append(row["period_start"][:7])
            if moved:
                raise StoreError(
                    "that fiscal start would move already-issued "
                    "month(s) "
                    + ", ".join(sorted(set(moved)))
                    + " into a different fiscal year; withdraw and "
                    "re-issue them first, or pick a start that only "
                    "re-cuts unissued months. Nothing was changed"
                )
        with self._lock:
            self.db.execute(
                "INSERT INTO period_settings (id, fiscal_start_month,"
                " set_by, set_at, change_reason) VALUES (1,?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET fiscal_start_month=?,"
                " set_by=?, set_at=?, change_reason=?",
                (
                    month_no,
                    actor,
                    now_iso(),
                    (reason or "").strip() or None,
                    month_no,
                    actor,
                    now_iso(),
                    (reason or "").strip() or None,
                ),
            )
            self.db.commit()
        return month_no

    @staticmethod
    def _month_bounds(year: int, month: int) -> tuple[str, str]:
        import calendar as _cal

        last = _cal.monthrange(year, month)[1]
        return (f"{year:04d}-{month:02d}-01", f"{year:04d}-{month:02d}-{last:02d}")

    @staticmethod
    def _add_months(year: int, month: int, count: int) -> tuple[int, int]:
        total = year * 12 + (month - 1) + count
        return total // 12, total % 12 + 1

    def _period_bounds(
        self, level: str, period: str | None
    ) -> tuple[str, str, list[tuple[str, str]]]:
        if level not in ("month", "quarter", "year"):
            check_no_control_chars(level, "period level")
            raise StoreError(
                f"unknown period level {level!r}; choose month, "
                "quarter, or year; nothing was issued"
            )
        typed_period = period or ""
        # Read as typed: strip() and raw int() would silently read
        # 2_27-04 as year 227, 2027-+4 as April, and drop control
        # padding, issuing a period nobody wrote.
        check_no_control_chars(typed_period, "period")
        period = typed_period.strip(" \t")
        if not re.fullmatch(r"\d{4}-\d{2}", period):
            raise StoreError(
                f"period must be YYYY-MM (its first month), got "
                f"{typed_period!r}; nothing was issued"
            )
        year, month = int(period[:4]), int(period[5:7])
        if not 1 <= month <= 12:
            raise StoreError(
                f"period must be YYYY-MM (its first month), got "
                f"{typed_period!r}; nothing was issued"
            )
        if level == "month":
            start, end = self._month_bounds(year, month)
            return start, end, []
        fiscal = self.fiscal_start_month()
        if fiscal is None:
            raise StoreError(
                "choose the fiscal-year start month first (Periods "
                "page); no fiscal calendar is assumed and nothing "
                "was issued"
            )
        offset = (month - fiscal) % 12
        if level == "quarter" and offset % 3:
            raise StoreError(
                f"{period} is not a quarter start under a fiscal "
                f"year starting in month {fiscal}; nothing was issued"
            )
        if level == "year" and offset:
            raise StoreError(
                f"{period} is not the fiscal-year start (month "
                f"{fiscal}); nothing was issued"
            )
        span = 3 if level == "quarter" else 12
        end_year, end_month = self._add_months(year, month, span - 1)
        start, _ = self._month_bounds(year, month)
        _, end = self._month_bounds(end_year, end_month)
        if level == "quarter":
            children = []
            for i in range(3):
                cy, cm = self._add_months(year, month, i)
                children.append(("month", f"{cy:04d}-{cm:02d}"))
        else:
            children = []
            for i in range(0, 12, 3):
                cy, cm = self._add_months(year, month, i)
                children.append(("quarter", f"{cy:04d}-{cm:02d}"))
        return start, end, children
