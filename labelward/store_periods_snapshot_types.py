"""Row shapes and stored-JSON readers for period snapshots.

The TypedDicts name the month aggregate fields the snapshot path
reads. The readers narrow an issued_period_reports row field by
field: totals_json/child_versions_json are read back into the
snapshot shapes instead of being assumed, older issued children
that lack optional totals fields keep the .get defaults the sum
and delta paths already used (missing counts read as zero, as
those paths treated them), and a stored shape that would have
crashed those paths is refused by name. Behavior otherwise
unchanged.
"""

import hashlib
import json
import sqlite3
from typing import TypedDict

from .store_common import StoreError
from .store_periods_issue_types import (
    ChildVersionRow,
    CorrectionRow,
    IssuedPeriodRow,
    PairCountRow,
    PairwisePooledRow,
    PeriodLabelerRow,
    PooledRow,
    SnapshotBatchRow,
    SnapshotReworkEventRow,
    SnapshotTotals,
)
from .store_periods_split import MonthTotalsRow, SplitRow

# The month totals block a period snapshot starts from.
MonthTotalsRef = MonthTotalsRow


class MonthBatchRef(TypedDict):
    """The batch fields a period snapshot lists."""

    batch_id: int
    name: str


class MonthLabelerRef(TypedDict):
    """The per-labeler fields a period snapshot keeps."""

    name: str
    matched_final: int
    compared_final: int
    matched_final_original: int
    compared_final_original: int
    status: str


class MonthRef(TypedDict):
    """The store.month aggregate fields the snapshot path reads."""

    totals: MonthTotalsRef
    detection_batches: int
    batches: list[MonthBatchRef]
    pooled_original: PooledRow | None
    pooled: PooledRow | None
    pooled_note: str | None
    per_labeler: list[MonthLabelerRef]
    corrections: list[CorrectionRow]
    project_split: list[SplitRow]


def _refuse(field: str) -> StoreError:
    return StoreError(
        f"the stored issued-period {field} is not the shape this "
        "program writes, so the issued report is not served; "
        "restore the backup or re-issue the period; nothing was "
        "changed"
    )


def _int(value: object, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise _refuse(field)
    return value


def _opt_int(value: object, field: str) -> int | None:
    return None if value is None else _int(value, field)


def _str(value: object, field: str) -> str:
    if not isinstance(value, str):
        raise _refuse(field)
    return value


def _opt_str(value: object, field: str) -> str | None:
    return None if value is None else _str(value, field)


def _opt_float(value: object, field: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _refuse(field)
    return float(value)


def _dict(value: object, field: str) -> dict[str, object]:
    if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
        raise _refuse(field)
    return value


def _list(value: object, field: str) -> list[object]:
    if not isinstance(value, list):
        raise _refuse(field)
    return value


def _counts(value: object, field: str) -> dict[str, int]:
    return {key: _int(count, field) for key, count in _dict(value, field).items()}


def _pair_counts(value: object, field: str) -> list[PairCountRow]:
    rows: list[PairCountRow] = []
    for entry in _list(value, field):
        cell = _dict(entry, field)
        rows.append(
            {
                "a": _str(cell.get("a"), field),
                "b": _str(cell.get("b"), field),
                "count": _int(cell.get("count"), field),
            }
        )
    return rows


def _pairwise(value: object) -> list[PairwisePooledRow]:
    rows: list[PairwisePooledRow] = []
    for entry in _list(value, "totals pooled pairwise"):
        pair = _dict(entry, "totals pooled pairwise")
        row: PairwisePooledRow = {
            "labeler_a": _str(pair.get("labeler_a"), "totals pooled pairwise"),
            "labeler_b": _str(pair.get("labeler_b"), "totals pooled pairwise"),
            "compared": _int(pair.get("compared", 0), "totals pooled pairwise"),
            "agreed": _int(pair.get("agreed", 0), "totals pooled pairwise"),
            "disagreed": _int(pair.get("disagreed", 0), "totals pooled pairwise"),
            "raw_agreement": _opt_float(
                pair.get("raw_agreement"), "totals pooled pairwise"
            ),
            "kappa": _opt_float(pair.get("kappa"), "totals pooled pairwise"),
            "confusion": _pair_counts(
                pair.get("confusion", []), "totals pooled pairwise"
            ),
        }
        if "pair_counts" in pair:
            row["pair_counts"] = _pair_counts(
                pair["pair_counts"], "totals pooled pairwise"
            )
        rows.append(row)
    return rows


def _pooled(value: object) -> PooledRow | None:
    if value is None:
        return None
    stored = _dict(value, "totals pooled agreement")
    row: PooledRow = {}
    if "task_type" in stored:
        row["task_type"] = _str(stored["task_type"], "totals pooled agreement")
    for key in (
        "double_finished",
        "raw_agreed",
        "raw_compared",
        "exact_box_set_compared",
        "exact_box_set_matched",
    ):
        if key in stored:
            row[key] = _int(stored[key], "totals pooled agreement")
    if "raw_agreement" in stored:
        row["raw_agreement"] = _opt_float(
            stored["raw_agreement"], "totals pooled agreement"
        )
    if "alpha" in stored:
        row["alpha"] = _opt_float(stored["alpha"], "totals pooled agreement")
    if "pairwise" in stored:
        row["pairwise"] = _pairwise(stored["pairwise"])
    if "coincidence" in stored:
        matrix: dict[str, dict[str, float]] = {}
        for label, cells in _dict(
            stored["coincidence"], "totals pooled coincidence"
        ).items():
            matrix[label] = {
                other: _opt_float(weight, "totals pooled coincidence") or 0.0
                for other, weight in _dict(cells, "totals pooled coincidence").items()
            }
        row["coincidence"] = matrix
    return row


def _corrections(value: object) -> list[CorrectionRow]:
    rows: list[CorrectionRow] = []
    for entry in _list(value, "totals corrections"):
        correction = _dict(entry, "totals corrections")
        row: CorrectionRow = {
            "batch_name": _str(correction.get("batch_name"), "totals corrections"),
            "external_id": _str(correction.get("external_id"), "totals corrections"),
            "previous_label": _opt_str(
                correction.get("previous_label"), "totals corrections"
            ),
            "new_label": _opt_str(correction.get("new_label"), "totals corrections"),
            "new_fact": _str(correction.get("new_fact"), "totals corrections"),
            "reason": _str(correction.get("reason"), "totals corrections"),
            "corrected_by": _str(correction.get("corrected_by"), "totals corrections"),
            "status": _str(correction.get("status"), "totals corrections"),
        }
        if "previous_provenance" in correction:
            row["previous_provenance"] = _opt_str(
                correction["previous_provenance"], "totals corrections"
            )
        stored_diff = correction.get("diff")
        if isinstance(stored_diff, dict):
            row["diff"] = {str(k): v for k, v in stored_diff.items()}
        rows.append(row)
    return rows


def _batch_rows(value: object) -> list[SnapshotBatchRow]:
    rows: list[SnapshotBatchRow] = []
    for entry in _list(value, "totals batch rows"):
        row = _dict(entry, "totals batch rows")
        rows.append(
            {
                "batch_id": _int(row.get("batch_id", 0), "totals batch rows"),
                "name": _str(row.get("name"), "totals batch rows"),
                "recorded_date": _str(row.get("recorded_date"), "totals batch rows"),
                "task_type": _str(row.get("task_type"), "totals batch rows"),
                "project_name": _opt_str(row.get("project_name"), "totals batch rows"),
                "imported": _int(row.get("imported", 0), "totals batch rows"),
                "delivered": _int(row.get("delivered", 0), "totals batch rows"),
                "ready": _int(row.get("ready", 0), "totals batch rows"),
                "excluded": _int(row.get("excluded", 0), "totals batch rows"),
                "unlabeled": _int(row.get("unlabeled", 0), "totals batch rows"),
                "final_total": _int(row.get("final_total", 0), "totals batch rows"),
                "delivery_versions": _int(
                    row.get("delivery_versions", 0), "totals batch rows"
                ),
                "final_counts": _counts(
                    row.get("final_counts", {}), "totals batch rows"
                ),
                "per_label_final": _counts(
                    row.get("per_label_final", {}), "totals batch rows"
                ),
            }
        )
    return rows


def _rework_events(value: object) -> list[SnapshotReworkEventRow]:
    rows: list[SnapshotReworkEventRow] = []
    for entry in _list(value, "totals rework events"):
        row = _dict(entry, "totals rework events")
        rows.append(
            {
                "id": _int(row.get("id", 0), "totals rework events"),
                "batch_id": _int(row.get("batch_id", 0), "totals rework events"),
                "external_id": _str(row.get("external_id"), "totals rework events"),
                "labeler_name": _str(row.get("labeler_name"), "totals rework events"),
                "sent_date": _str(row.get("sent_date"), "totals rework events"),
                "resolved_date": _opt_str(
                    row.get("resolved_date"), "totals rework events"
                ),
                "outcome": _str(row.get("outcome"), "totals rework events"),
            }
        )
    return rows


def _project_split(value: object) -> list[SplitRow] | None:
    if value is None:
        return None
    rows: list[SplitRow] = []
    for entry in _list(value, "totals project split"):
        split = _dict(entry, "totals project split")
        row: SplitRow = {
            "project": _str(split.get("project"), "totals project split"),
            "project_id": _opt_int(split.get("project_id"), "totals project split"),
            "per_label_final": _counts(
                split.get("per_label_final", {}), "totals project split"
            ),
            "imported": _int(split.get("imported", 0), "totals project split"),
            "delivered": _int(split.get("delivered", 0), "totals project split"),
            # Older issued splits predate the ready line; their
            # delivered already included it, so ready reads 0 and
            # the frozen sum stands as issued.
            "ready": _int(split.get("ready", 0), "totals project split"),
            "excluded": _int(split.get("excluded", 0), "totals project split"),
            "unlabeled": _int(split.get("unlabeled", 0), "totals project split"),
            "detection_delivered": _int(
                split.get("detection_delivered", 0), "totals project split"
            ),
            "classification_finals": _int(
                split.get("classification_finals", 0), "totals project split"
            ),
            "finals_agreed": _int(
                split.get("finals_agreed", 0), "totals project split"
            ),
            "finals_adjudicated": _int(
                split.get("finals_adjudicated", 0), "totals project split"
            ),
            "finals_single": _int(
                split.get("finals_single", 0), "totals project split"
            ),
            "compared_original": _int(
                split.get("compared_original", 0), "totals project split"
            ),
            "agreed_original": _int(
                split.get("agreed_original", 0), "totals project split"
            ),
        }
        if "agreement_note" in split:
            row["agreement_note"] = _opt_str(
                split["agreement_note"], "totals project split"
            )
        rows.append(row)
    return rows


def _per_labeler(value: object) -> dict[str, PeriodLabelerRow]:
    people: dict[str, PeriodLabelerRow] = {}
    for name, entry in _dict(value, "totals per-labeler counts").items():
        profile = _dict(entry, "totals per-labeler counts")
        people[name] = {
            "matched_final": _int(
                profile.get("matched_final", 0), "totals per-labeler counts"
            ),
            "compared_final": _int(
                profile.get("compared_final", 0), "totals per-labeler counts"
            ),
            "matched_final_original": _int(
                profile.get("matched_final_original", 0),
                "totals per-labeler counts",
            ),
            "compared_final_original": _int(
                profile.get("compared_final_original", 0),
                "totals per-labeler counts",
            ),
            "status": _str(
                profile.get("status", "active"), "totals per-labeler counts"
            ),
        }
    return people


def snapshot_totals(text: str) -> SnapshotTotals:
    """Read totals_json back as snapshot totals."""
    try:
        loaded: object = json.loads(text)
    except ValueError:
        raise _refuse("totals") from None
    stored = _dict(loaded, "totals")
    totals: SnapshotTotals = {
        "imported": _int(stored.get("imported", 0), "totals"),
        "delivered": _int(stored.get("delivered", 0), "totals"),
        "ready": _int(stored.get("ready", 0), "totals"),
        "excluded": _int(stored.get("excluded", 0), "totals"),
        "unlabeled": _int(stored.get("unlabeled", 0), "totals"),
        "final_total": _int(stored.get("final_total", 0), "totals"),
        # Totals written before the rename hold the count under the
        # old "deliveries" key; read the new name first, then fall
        # back so old issued periods keep their count, not 0.
        "delivery_versions": _int(
            stored.get("delivery_versions", stored.get("deliveries", 0)),
            "totals",
        ),
        "rework_sent_back": _int(stored.get("rework_sent_back", 0), "totals"),
        "rework_reworked": _int(stored.get("rework_reworked", 0), "totals"),
        "rework_recalled": _int(stored.get("rework_recalled", 0), "totals"),
        "rework_still_open": _int(stored.get("rework_still_open", 0), "totals"),
        "final_counts": _counts(stored.get("final_counts", {}), "totals"),
        "per_label_final": _counts(stored.get("per_label_final", {}), "totals"),
        "per_labeler": _per_labeler(stored.get("per_labeler", {})),
    }
    if "detection_batches" in stored:
        totals["detection_batches"] = _int(stored["detection_batches"], "totals")
    if "batches" in stored:
        totals["batches"] = [
            _str(name, "totals batches")
            for name in _list(stored["batches"], "totals batches")
        ]
    if "batch_ids" in stored:
        totals["batch_ids"] = [
            _int(batch_id, "totals batch ids")
            for batch_id in _list(stored["batch_ids"], "totals batch ids")
        ]
    if "pooled_original" in stored:
        totals["pooled_original"] = _pooled(stored["pooled_original"])
    if "pooled_current" in stored:
        totals["pooled_current"] = _pooled(stored["pooled_current"])
    if "pooled_note" in stored:
        totals["pooled_note"] = _opt_str(stored["pooled_note"], "totals")
    if "corrections" in stored:
        totals["corrections"] = _corrections(stored["corrections"])
    if "project_split" in stored:
        totals["project_split"] = _project_split(stored["project_split"])
    if "correction_keys" in stored:
        totals["correction_keys"] = [
            [
                _opt_str(part, "totals correction keys")
                for part in _list(key, "totals correction keys")
            ]
            for key in _list(stored["correction_keys"], "totals correction keys")
        ]
    if "batch_rows" in stored:
        totals["batch_rows"] = _batch_rows(stored["batch_rows"])
    if "rework_events" in stored:
        totals["rework_events"] = _rework_events(stored["rework_events"])
    return totals


def child_versions(text: str) -> list[ChildVersionRow]:
    """Read child_versions_json back as child version rows."""
    try:
        loaded: object = json.loads(text)
    except ValueError:
        raise _refuse("child versions") from None
    rows: list[ChildVersionRow] = []
    for entry in _list(loaded, "child versions"):
        child = _dict(entry, "child versions")
        rows.append(
            {
                "level": _str(child.get("level"), "child versions"),
                "period": _str(child.get("period"), "child versions"),
                "version_no": _int(child.get("version_no"), "child versions"),
                "report_id": _int(child.get("report_id"), "child versions"),
            }
        )
    return rows


def _sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def issued_period_row(row: sqlite3.Row | None) -> IssuedPeriodRow | None:
    """One issued_period_reports row as the snapshot path returns
    it: totals/child_versions read back, plus the hash check."""
    if row is None:
        return None
    report_md = row["report_md"]
    report_json = row["report_json"]
    if not isinstance(report_md, bytes) or not isinstance(report_json, bytes):
        raise _refuse("report files")
    return {
        "id": int(row["id"]),
        "level": str(row["level"]),
        "period_start": str(row["period_start"]),
        "period_end": str(row["period_end"]),
        "fiscal_start_month": _opt_int(row["fiscal_start_month"], "fiscal start month"),
        "version_no": int(row["version_no"]),
        "status": str(row["status"]),
        "issuer": str(row["issuer"]),
        "issued_date": str(row["issued_date"]),
        "issued_at": str(row["issued_at"]),
        "note": _opt_str(row["note"], "note"),
        "reason": _opt_str(row["reason"], "reason"),
        "report_md": report_md,
        "report_json": report_json,
        "md_sha256": str(row["md_sha256"]),
        "json_sha256": str(row["json_sha256"]),
        "supersedes_id": _opt_int(row["supersedes_id"], "superseded report"),
        "withdrawn_by": _opt_str(row["withdrawn_by"], "withdrawn by"),
        "withdrawn_at": _opt_str(row["withdrawn_at"], "withdrawn at"),
        "withdraw_reason": _opt_str(row["withdraw_reason"], "withdraw reason"),
        "totals": snapshot_totals(str(row["totals_json"])),
        "child_versions": child_versions(str(row["child_versions_json"])),
        "hash_ok": _sha(report_md) == str(row["md_sha256"])
        and _sha(report_json) == str(row["json_sha256"]),
    }
