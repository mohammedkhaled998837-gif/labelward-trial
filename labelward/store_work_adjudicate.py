"""Guards on finished work, adjudication, and accepting
single-labeled items."""

import hashlib
import json
from collections.abc import Sequence
from typing import TYPE_CHECKING, TypedDict

from .store_common import (
    Annotation,
    StoreError,
    annotations_text,
    atomic_press,
    check_no_control_chars,
    now_iso,
)
from .store_contract import StoreContract
from .store_work_accept import MAX_ADJUDICATION_REASON as MAX_ADJUDICATION_REASON
from .store_work_accept import StoreWorkAcceptMixin
from .store_work_accept import _BatchRef as _BatchRef
from .store_work_accept import _ItemRef as _ItemRef

# Distinguishes an internal caller that never had a page token
# (expected omitted) from a screen POST that arrived without one
# (expected=None from the web layer): the latter must not overwrite.
_EXPECTED_UNSET = object()


class _SignatureEntry(TypedDict):
    """One task in a frozen delivery signature
    (store_delivery.delivery_signature), read back from the
    stored snapshot JSON."""

    external_id: str
    final_label: str | None
    has_final_annotations: bool
    excluded: bool


class StoreWorkAdjudicateMixin(StoreWorkAcceptMixin, StoreContract):
    if TYPE_CHECKING:
        # Provided by sibling store mixins in the Store MRO.

        def _validate_submission_annotations(
            self,
            batch: _BatchRef,
            item: _ItemRef,
            annotations: list[Annotation],
        ) -> list[Annotation]: ...

    def _has_deliveries(self, batch_id: int) -> bool:
        return (
            self.db.execute(
                "SELECT 1 FROM deliveries WHERE batch_id = ? "
                "UNION SELECT 1 FROM delivery_versions WHERE batch_id = ? "
                "LIMIT 1",
                (batch_id, batch_id),
            ).fetchone()
            is not None
        )

    def _refuse_delivered_batch(self, batch_id: int, what: str) -> None:
        """A delivered batch is frozen history.

        Deleting it, changing its label set, quality bar, or name
        after delivery would quietly rewrite what the frozen
        delivery files carry, so each is refused named; a wrong
        final is corrected through Correct delivered final, which
        makes a new version beside the frozen old one.
        """
        if not self._has_deliveries(batch_id):
            return
        row = self.db.execute(
            "SELECT name FROM batches WHERE id = ?", (batch_id,)
        ).fetchone()
        name = row["name"] if row else batch_id
        raise StoreError(
            f"batch {name!r} has been delivered, so {what} cannot "
            "change quietly here — the frozen delivery files carry "
            "it as delivered; nothing was saved. Use Correct "
            "delivered final on the task page for a wrong final, "
            "with a new fact and a written reason, beside the "
            "frozen old delivery"
        )

    def _refuse_labeler_delivered(self, labeler_ids: Sequence[int], what: str) -> None:
        rows = self.db.execute(
            "SELECT DISTINCT b.name FROM assignments a "
            "JOIN deliveries d ON d.batch_id = a.batch_id "
            "JOIN batches b ON b.id = a.batch_id "
            f"WHERE a.labeler_id IN ({','.join('?' * len(labeler_ids))}) "
            "ORDER BY b.name",
            tuple(labeler_ids),
        ).fetchall()
        if rows:
            names = ", ".join(repr(r["name"]) for r in rows)
            raise StoreError(
                f"this labeler worked on delivered batch(es) {names}, "
                f"so {what} cannot change quietly here — the frozen "
                "delivery report carries the name as delivered and "
                "live provenance would stop matching it; nothing "
                "was saved"
            )

    def _refuse_excluded_work(self, item: _ItemRef, action: str) -> None:
        exclusion = self.db.execute(
            "SELECT reason, excluded_by FROM exclusions WHERE item_id = ?",
            (item["id"],),
        ).fetchone()
        if exclusion:
            raise StoreError(
                f"Not saved: task {item['external_id']} is excluded "
                f"from delivery ({exclusion['reason']} by "
                f"{exclusion['excluded_by']}), so it cannot be "
                f"{action} while excluded; nothing was saved. "
                "Undo the exclusion on the task page first, then "
                "work on it in the open."
            )

    def _delivered_in_current_version(self, item: _ItemRef) -> bool:
        """True only when this task's final is frozen as delivered.

        A task excluded as unfinished in a partial delivery was never
        delivered: finishing it through adjudication, accept-single,
        or its queue, then delivering a new version, is the open path
        the README names, so the batch having some delivery must not
        block it. Legacy deliveries with no frozen signature cannot
        prove which tasks were delivered, so they stay frozen.
        """
        if not self._has_deliveries(item["batch_id"]):
            return False
        frozen = self._frozen_signature(item["batch_id"])
        if frozen is None:
            return True
        entry = next(
            (e for e in frozen if e["external_id"] == item["external_id"]),
            None,
        )
        return bool(
            entry
            and not entry["excluded"]
            and (entry["final_label"] is not None or entry["has_final_annotations"])
        )

    def _frozen_signature(self, batch_id: int) -> list[_SignatureEntry] | None:
        """The current delivery version's frozen signature, or None
        when there is none to read (no current version, a legacy
        snapshot without one, or a malformed one): the caller then
        keeps the batch frozen, as before."""
        row = self.db.execute(
            "SELECT snapshot_json FROM delivery_versions "
            "WHERE batch_id = ? AND status = 'current' "
            "ORDER BY version_no DESC LIMIT 1",
            (batch_id,),
        ).fetchone()
        if row is None:
            return None
        loaded: object = json.loads(row["snapshot_json"] or "{}")
        if not isinstance(loaded, dict):
            return None
        signature = loaded.get("signature")
        if not isinstance(signature, list):
            return None
        entries: list[_SignatureEntry] = []
        for raw in signature:
            if not isinstance(raw, dict):
                return None
            external_id = raw.get("external_id")
            final_label = raw.get("final_label")
            final_annotations = raw.get("final_annotations")
            if not isinstance(external_id, str):
                return None
            if final_label is not None and not isinstance(final_label, str):
                return None
            if final_annotations is not None and not isinstance(
                final_annotations, list
            ):
                return None
            entries.append(
                {
                    "external_id": external_id,
                    "final_label": final_label,
                    "has_final_annotations": bool(final_annotations),
                    "excluded": bool(raw.get("excluded")),
                }
            )
        return entries

    def _refuse_quiet_final_change(self, item: _ItemRef) -> None:
        if self._delivered_in_current_version(item):
            raise StoreError(
                "this batch has been delivered, so its final cannot "
                "change quietly here; use Correct delivered final on "
                "the task page — the correction needs a new fact and "
                "a written reason, previews its diff, and creates a "
                "new delivery version beside the frozen old one"
            )

    def adjudication_token(self, item_id: int) -> str:
        """Optimistic-concurrency token for the adjudication form."""
        row = self.db.execute(
            "SELECT final_label, final_annotations_json, reason, "
            "adjudicator, updated_at FROM adjudications "
            "WHERE item_id = ?",
            (item_id,),
        ).fetchone()
        if not row:
            return "none"
        payload = json.dumps(dict(row), ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @atomic_press("adjudicating")
    def adjudicate(
        self,
        item_id: int,
        final_annotations: list[Annotation],
        reason: str | None,
        adjudicator: str | None,
        _correction: bool = False,
        expected: str | None | object = _EXPECTED_UNSET,
    ) -> str:
        item = self.get_item(item_id)
        if not item:
            raise StoreError("task not found")
        self._refuse_archived_batch(item["batch_id"])
        self._refuse_gold_item(item_id, "adjudicate")
        check_no_control_chars(reason or "", "adjudication reason", allow_newlines=True)
        check_no_control_chars(adjudicator or "", "adjudicator name")
        reason = (reason or "").strip()
        adjudicator = (adjudicator or "").strip()
        batch = self.get_batch(item["batch_id"])
        if batch is None:
            raise StoreError("batch not found; nothing was saved")
        exclusion = self.db.execute(
            "SELECT reason, excluded_by FROM exclusions WHERE item_id = ?",
            (item_id,),
        ).fetchone()
        if exclusion:
            raise StoreError(
                f"Not saved: task {item['external_id']} is excluded "
                f"from delivery ({exclusion['reason']} by "
                f"{exclusion['excluded_by']}), so it cannot be "
                "adjudicated while excluded; nothing was saved. "
                "Undo the exclusion on the task page first, then "
                "adjudicate in the open."
            )
        if len(reason) > MAX_ADJUDICATION_REASON:
            raise StoreError(
                f"Not saved: the adjudication reason is {len(reason)} "
                f"characters; the limit is {MAX_ADJUDICATION_REASON}; "
                "shorten it and save again; nothing was saved."
            )
        if not _correction:
            self._refuse_quiet_final_change(item)
        if not reason:
            if batch["task_type"] == "detection":
                raise StoreError(
                    "Not saved. A final box set needs a written reason, "
                    "and the reason is blank. The task still has no "
                    "final box set and is still in the disagreement "
                    "queue. Write why these boxes are right, then save "
                    "again."
                )
            raise StoreError(
                "Not saved. A final label needs a written reason, and "
                "the reason is blank. The task still has no final label "
                "and is still in the disagreement queue. Write why this "
                "label is right, then save again."
            )
        if not adjudicator:
            raise StoreError("name who adjudicated")
        final_annotations = self._validate_submission_annotations(
            batch, item, [{**a} for a in final_annotations]
        )
        final_label = (
            final_annotations[0]["label"]
            if (batch["task_type"] == "classification")
            else None
        )
        existing_row = self.db.execute(
            "SELECT * FROM adjudications WHERE item_id = ?", (item_id,)
        ).fetchone()
        if existing_row and not _correction:
            same = (
                existing_row["final_label"] == final_label
                and json.loads(existing_row["final_annotations_json"])
                == final_annotations
                and existing_row["reason"] == reason
                and existing_row["adjudicator"] == adjudicator
            )
            if same:
                return "already_done"
        if expected is not _EXPECTED_UNSET and not _correction:
            if not expected and existing_row:
                # A first adjudication loses no decision, but a
                # tokenless POST must never overwrite one: the
                # screen form always carries the token, so its
                # absence means the current final was not in view.
                current = (
                    repr(existing_row["final_label"])
                    if existing_row["final_label"] is not None
                    else annotations_text(
                        json.loads(existing_row["final_annotations_json"])
                    )
                )
                raise StoreError(
                    "Not saved: this adjudication arrived without "
                    "the task page's current-state token, so it "
                    f"cannot replace the current final {current} "
                    f"by {existing_row['adjudicator']} — "
                    f"{existing_row['reason']}. Reload the task "
                    "and decide again with that in view; nothing "
                    "was saved."
                )
            if expected and expected != self.adjudication_token(item_id):
                if existing_row:
                    current = (
                        repr(existing_row["final_label"])
                        if existing_row["final_label"] is not None
                        else annotations_text(
                            json.loads(existing_row["final_annotations_json"])
                        )
                    )
                    raise StoreError(
                        "Not saved: this task was adjudicated since "
                        f"the page loaded. Current final is {current} "
                        f"by {existing_row['adjudicator']} — "
                        f"{existing_row['reason']}. Reload the task "
                        "and decide again with that in view; your "
                        "stale-page decision was not applied"
                    )
                raise StoreError(
                    "Not saved: this task's adjudication changed "
                    "since the page loaded (it was undone). Reload "
                    "the task and decide again"
                )
        with self.atomic("adjudicating"):
            existing = self.db.execute(
                "SELECT * FROM adjudications WHERE item_id = ?", (item_id,)
            ).fetchone()
            if existing:
                self.db.execute(
                    "UPDATE adjudications SET final_label = ?, "
                    "final_annotations_json = ?, reason = ?, adjudicator = ?, "
                    "updated_at = ? WHERE item_id = ?",
                    (
                        final_label,
                        json.dumps(final_annotations, ensure_ascii=False),
                        reason,
                        adjudicator,
                        now_iso(),
                        item_id,
                    ),
                )
            else:
                self.db.execute(
                    "INSERT INTO adjudications (item_id, final_label, "
                    "final_annotations_json, reason, adjudicator, created_at, "
                    "updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        item_id,
                        final_label,
                        json.dumps(final_annotations, ensure_ascii=False),
                        reason,
                        adjudicator,
                        now_iso(),
                        now_iso(),
                    ),
                )
            detail = (
                f"task {item['external_id']}: "
                f"{final_label or annotations_text(final_annotations)}"
                f" — {reason}"
            )
            if existing:
                previous = (
                    repr(existing["final_label"])
                    if existing["final_label"] is not None
                    else annotations_text(
                        json.loads(existing["final_annotations_json"])
                    )
                )
                detail += (
                    f" (changed from {previous} by "
                    f"{existing['adjudicator']} — {existing['reason']})"
                )
            self._event(item["batch_id"], item_id, "adjudicated", adjudicator, detail)
        return "saved"
