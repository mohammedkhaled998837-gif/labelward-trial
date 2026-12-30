"""Confusion, pair, Fleiss, per-label, and box agreement measures."""

from .box_agreement import BoxAgreementReport, BoxTaskRow, match_boxes, median_of
from .confusion import ConfusionReport, confusion_csv, confusion_report
from .fleiss import FleissReport, fleiss_csv, fleiss_report
from .iou_review import IouReviewSummary, iou_review_csv, iou_review_summary
from .label_agreement import (
    LabelAgreementReport,
    label_agreement_csv,
    label_agreement_report,
)
from .pair_matrix import PairMatrixReport, pair_matrix_csv, pair_matrix_report
from .store_common import StoreError
from .store_quality_base import StoreQualityBaseMixin


class StoreQualityMeasuresMixin(StoreQualityBaseMixin):
    def confusion_matrices(self, batch_id: int) -> ConfusionReport:
        """Current answers vs final labels, per labeler.

        Classification only: a detection final is a box set, not a
        label. Excluded tasks never enter and gold never reaches
        list_items. Precision/recall with a zero denominator are
        undefined, never 0.
        """
        batch = self.get_batch(batch_id)
        if batch is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        if batch["task_type"] != "classification":
            raise StoreError(
                "confusion matrices are for classification batches; "
                f"this batch is {batch['task_type']} and its finals "
                "are box sets, not labels"
            )
        states = self._item_states(batch, self.list_items(batch_id))
        roster: dict[int, str] = {}
        answers: list[tuple[int, str, str, str]] = []
        for state in states:
            for assignment in state["assignments"]:
                roster[assignment["labeler_id"]] = assignment["labeler_name"]
            if state.get("exclusion"):
                continue
            final = state["final"]
            if not final or final["label"] is None:
                continue
            for sub in state["active_submissions"]:
                if sub["label"] is not None:
                    answers.append(
                        (
                            sub["labeler_id"],
                            sub["labeler_name"],
                            sub["label"],
                            final["label"],
                        )
                    )
        return confusion_report(batch["label_set"], roster.items(), answers)

    def confusion_matrices_csv(self, batch_id: int) -> str:
        return confusion_csv(self.confusion_matrices(batch_id))

    def pair_matrix(self, batch_id: int) -> PairMatrixReport:
        """Every labeler pair's agreement/kappa, current answers.

        Pairs that never shared a finished task stay in the matrix
        with compared 0 and undefined measures. Detection batches
        are refused by name: kappa is over labels, and box
        agreement has its own screen.
        """
        batch = self.get_batch(batch_id)
        if batch is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        if batch["task_type"] == "detection":
            raise StoreError(
                "the pair matrix is Cohen's kappa over labels; this is "
                "a detection batch, so use Box agreement (IoU) instead; "
                "nothing was exported"
            )
        return pair_matrix_report(self.quality(batch_id))

    def pair_matrix_csv(self, batch_id: int) -> str:
        return pair_matrix_csv(self.pair_matrix(batch_id))

    def fleiss_kappa(self, batch_id: int) -> FleissReport:
        """Fleiss' kappa over tasks with 3+ current answers.

        Fleiss (1971) fixed the raters per task; here each task's
        agreement uses its own rater count, and the screen says
        so. Tasks with fewer than three current label answers are
        counted beside, excluded tasks counted beside, and gold
        never reaches list_items. No qualifying task, or every
        included answer the same label, is undefined, never 0
        or 1. Detection batches are refused by name: kappa is
        over labels, and box agreement has its own screen.
        """
        batch = self.get_batch(batch_id)
        if batch is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        if batch["task_type"] == "detection":
            raise StoreError(
                "Fleiss' kappa is over labels; this is a detection "
                "batch, so use Box agreement (IoU) instead; "
                "nothing was exported"
            )
        included: list[dict[int, str]] = []
        fewer = 0
        excluded = 0
        for state in self._item_states(batch, self.list_items(batch_id)):
            if state.get("exclusion"):
                excluded += 1
                continue
            by_labeler = {
                sub["labeler_id"]: sub["label"]
                for sub in state["active_submissions"]
                if sub["label"] is not None
            }
            if len(by_labeler) >= 3:
                included.append(by_labeler)
            else:
                fewer += 1
        return fleiss_report(batch["label_set"], included, fewer, excluded)

    def fleiss_kappa_csv(self, batch_id: int) -> str:
        return fleiss_csv(self.fleiss_kappa(batch_id))

    def label_agreement(self, batch_id: int) -> LabelAgreementReport:
        """Per-label pair agreement over current answers.

        Tasks with two or more current label answers enter; tasks
        with fewer are counted beside, excluded counted beside,
        and gold never reaches list_items. A label no pair touches
        is undefined, never 0. Detection batches are refused by
        name: the breakdown is over labels, and box agreement has
        its own screen.
        """
        batch = self.get_batch(batch_id)
        if batch is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        if batch["task_type"] == "detection":
            raise StoreError(
                "per-label agreement is over labels; this is a "
                "detection batch, so use Box agreement (IoU) "
                "instead; nothing was exported"
            )
        included: list[list[str]] = []
        fewer = 0
        excluded = 0
        for state in self._item_states(batch, self.list_items(batch_id)):
            if state.get("exclusion"):
                excluded += 1
                continue
            by_labeler = {
                sub["labeler_id"]: sub["label"]
                for sub in state["active_submissions"]
                if sub["label"] is not None
            }
            if len(by_labeler) >= 2:
                included.append(list(by_labeler.values()))
            else:
                fewer += 1
        return label_agreement_report(batch["label_set"], included, fewer, excluded)

    def label_agreement_csv(self, batch_id: int) -> str:
        return label_agreement_csv(self.label_agreement(batch_id))

    def box_agreement(self, batch_id: int, threshold: float) -> BoxAgreementReport:
        """IoU box agreement over double-labeled tasks, current answers.

        The threshold is the QA lead's choice; there is no default.
        Each pair of labelers who both finished a task is compared:
        matched pairs at/above the threshold, missing boxes (first
        labeler only) and extra boxes (second labeler only).
        """
        batch = self.get_batch(batch_id)
        if batch is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        if batch["task_type"] != "detection":
            raise StoreError(
                "box agreement is for detection batches; this batch is "
                f"{batch['task_type']} and has no boxes to compare"
            )
        states = self._item_states(batch, self.list_items(batch_id))
        rows: list[BoxTaskRow] = []
        matched = missing = extra = 0
        iou_total = 0.0
        matched_ious: list[float] = []
        dice_total = 0.0
        for state in states:
            subs = state["active_submissions"]
            for i, sub_a in enumerate(subs):
                for sub_b in subs[i + 1 :]:
                    match = match_boxes(
                        sub_a["annotations"], sub_b["annotations"], threshold
                    )
                    rows.append(
                        {
                            "external_id": state["item"]["external_id"],
                            "labeler_a": sub_a["labeler_name"],
                            "labeler_b": sub_b["labeler_name"],
                            "match": match,
                        }
                    )
                    matched += len(match["matched"])
                    missing += len(match["missing"])
                    extra += len(match["extra"])
                    iou_total += sum(p["iou"] for p in match["matched"])
                    matched_ious.extend(p["iou"] for p in match["matched"])
                    dice_total += sum(p["dice"] for p in match["matched"])
        return {
            "threshold": threshold,
            "tasks_compared": len(rows),
            "matched": matched,
            "missing": missing,
            "extra": extra,
            "mean_iou": iou_total / matched if matched else None,
            "median_iou": median_of(matched_ious),
            "mean_dice": dice_total / matched if matched else None,
            "rows": rows,
        }

    def iou_review(self, batch_id: int, threshold: float) -> IouReviewSummary:
        """Disagreeing box comparisons worst first; see iou_review.py."""
        if not 0.0 < threshold <= 1.0:
            raise StoreError(
                f"IoU threshold {threshold!r} must be above 0 and at "
                "most 1; nothing was changed"
            )
        return iou_review_summary(self.box_agreement(batch_id, threshold))

    def iou_review_csv(self, batch_id: int, threshold: float) -> str:
        return iou_review_csv(self.iou_review(batch_id, threshold))
