"""Batch agreement and quality GET routes; behavior unchanged."""

import re

from .box_agreement import box_agreement_csv
from .store_common import StoreError
from .web_get_routes_base import _WebGetRouteMixin


class _WebGetRoutesBatchQualityMixin(_WebGetRouteMixin):
    def _web_get_routes_batch_quality(
        self,
        path: str,
        query: dict[str, list[str]],
        message: str | None,
        error: str | None,
    ) -> bool:
        match = re.fullmatch(r"/batch/(\d+)/boxes(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            threshold_text = next(iter(query.get("iou") or []), None)
            if match.group(2) == "/print":
                if threshold_text is None or not threshold_text.strip():
                    return self._web_get_send_refused(
                        "Refused: choose an IoU threshold (?iou=...) "
                        "first; there is no default."
                    )
                try:
                    threshold = float(threshold_text)
                except ValueError:
                    return self._web_get_send_refused(
                        "Refused: IoU threshold must be a number above "
                        f"0 and at most 1; got {threshold_text!r}."
                    )
                try:
                    printed = self.app.boxes_print_page(batch_id, threshold)
                except (ValueError, StoreError) as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                if threshold_text is None or not threshold_text.strip():
                    return self._web_get_send_refused(
                        "Refused: choose an IoU threshold (?iou=...) "
                        "first; there is no default."
                    )
                try:
                    box_report = self.app.store.box_agreement(
                        batch_id, float(threshold_text)
                    )
                except (ValueError, StoreError) as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    box_agreement_csv(box_report),
                    f'attachment; filename="batch-{batch_id}-boxes.csv"',
                )
            page = self.app.boxes_page(batch_id, threshold_text, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/iou-review(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            threshold_text = next(iter(query.get("iou") or []), None)
            if match.group(2) == "/print":
                if threshold_text is None or not threshold_text.strip():
                    return self._web_get_send_refused(
                        "Refused: choose an IoU threshold (?iou=...) "
                        "first; there is no default."
                    )
                try:
                    printed = self.app.iou_review_print_page(
                        batch_id, float(threshold_text)
                    )
                except (ValueError, StoreError) as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                if threshold_text is None or not threshold_text.strip():
                    return self._web_get_send_refused(
                        "Refused: choose an IoU threshold (?iou=...) "
                        "first; there is no default."
                    )
                try:
                    review_csv = self.app.store.iou_review_csv(
                        batch_id, float(threshold_text)
                    )
                except (ValueError, StoreError) as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    review_csv,
                    f'attachment; filename="batch-{batch_id}-iou-review.csv"',
                )
            page = self.app.iou_review_page(batch_id, threshold_text, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/duplicates(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            threshold_text = next(iter(query.get("similarity") or []), None)
            if match.group(2) == "/print":
                try:
                    printed = self.app.duplicates_print_page(batch_id, threshold_text)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                if threshold_text is None or not threshold_text.strip():
                    return self._web_get_send_refused(
                        "Refused: choose a similarity threshold "
                        "(?similarity=...) first; there is no default."
                    )
                try:
                    csv_content = self.app.store.duplicate_tasks_csv(
                        batch_id, float(threshold_text)
                    )
                except (ValueError, StoreError) as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-duplicates.csv"',
                )
            page = self.app.duplicates_page(batch_id, threshold_text, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/confusion(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                try:
                    printed = self.app.confusion_print_page(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    csv_content = self.app.store.confusion_matrices_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-confusion.csv"',
                )
            page = self.app.confusion_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/throughput(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.throughput_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    csv_content = self.app.store.labeler_throughput_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-throughput.csv"',
                )
            page = self.app.throughput_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/time-outliers(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            factor_text = next(iter(query.get("factor") or []), None)
            if match.group(2) == "/print":
                try:
                    printed = self.app.time_outliers_print_page(batch_id, factor_text)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    csv_content = self.app.store.time_outliers_csv(
                        batch_id, factor_text
                    )
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-time-outliers.csv"',
                )
            page = self.app.time_outliers_page(batch_id, factor_text, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/revisions(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                try:
                    printed = self.app.revisions_print_page(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    csv_content = self.app.store.answer_revisions_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-revisions.csv"',
                )
            page = self.app.revisions_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/error-trend(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                try:
                    printed = self.app.error_trend_print_page(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    csv_content = self.app.store.error_cause_trend_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-error-trend.csv"',
                )
            page = self.app.error_trend_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        return False
