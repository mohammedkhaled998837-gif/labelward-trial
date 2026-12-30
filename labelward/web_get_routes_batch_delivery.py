"""Batch delivery, calibration, cost, split, and drift GET routes."""

import re

from .store_common import StoreError
from .web_get_routes_base import _WebGetRouteMixin


class _WebGetRoutesBatchDeliveryMixin(_WebGetRouteMixin):
    def _web_get_routes_batch_delivery(
        self,
        path: str,
        query: dict[str, list[str]],
        message: str | None,
        error: str | None,
    ) -> bool:
        match = re.fullmatch(r"/batch/(\d+)/delivery-checklist(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.delivery_checklist_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    csv_content = self.app.store.delivery_checklist_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-delivery-checklist.csv"',
                )
            page = self.app.delivery_checklist_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/delivery-print(\.csv)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2):
                try:
                    csv_content = self.app.store.delivery_print_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-delivery-print.csv"',
                )
            page = self.app.delivery_print_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/client-feedback(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.client_feedback_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    csv_content = self.app.store.client_feedback_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-client-feedback.csv"',
                )
            page = self.app.client_feedback_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/guideline-version(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                page = self.app.guideline_version_print_page(batch_id)
                return self._web_get_send_or_not_found(page)
            if match.group(2):
                try:
                    csv_content = self.app.store.guideline_version_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-guideline-version.csv"',
                )
            page = self.app.guideline_version_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/review-sla(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                page = self.app.review_sla_print_page(batch_id)
                return self._web_get_send_or_not_found(page)
            if match.group(2):
                try:
                    csv_content = self.app.store.review_sla_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-review-sla.csv"',
                )
            page = self.app.review_sla_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/archive(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                print_page = self.app.batch_archive_print_page(batch_id)
                return self._web_get_send_or_not_found(print_page)
            if match.group(2):
                try:
                    csv_content = self.app.store.batch_archive_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content, f'attachment; filename="batch-{batch_id}-archive.csv"'
                )
            page = self.app.batch_archive_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/rework-queue/print", path)
        if match:
            print_page = self.app.rework_queue_print_page(int(match.group(1)))
            return self._web_get_send_or_not_found(print_page)
        match = re.fullmatch(r"/batch/(\d+)/rework-queue(\.csv)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2):
                try:
                    csv_content = self.app.store.rework_queue_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-rework-queue.csv"',
                )
            page = self.app.rework_queue_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/span-review/print", path)
        if match:
            print_page = self.app.span_review_print_page(int(match.group(1)))
            return self._web_get_send_or_not_found(print_page)
        match = re.fullmatch(r"/batch/(\d+)/span-review(\.csv)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2):
                try:
                    csv_content = self.app.store.span_review_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-span-review.csv"',
                )
            page = self.app.span_review_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/calibration(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.calibration_print_page(batch_id)
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    csv_content = self.app.store.calibration_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-calibration.csv"',
                )
            page = self.app.calibration_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/quality-gate/print", path)
        if match:
            print_page = self.app.quality_gate_print_page(int(match.group(1)))
            return self._web_get_send_or_not_found(print_page)
        match = re.fullmatch(r"/batch/(\d+)/quality-gate(\.csv)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2):
                try:
                    csv_content = self.app.store.quality_gate_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-quality-gate.csv"',
                )
            page = self.app.quality_gate_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/cost-per-task(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            statement_ids: list[int] = []
            for value in query.get("statement") or []:
                # isdigit() alone accepts characters int() rejects
                # (superscript two) and absurd lengths; a statement
                # number is plain ASCII digits, at most 18.
                if not (value.isascii() and value.isdigit()) or len(value) > 18:
                    return self._web_get_send_refused(
                        f"Refused: statement {value!r} is not a "
                        "statement number; nothing was computed or "
                        "exported."
                    )
                statement_ids.append(int(value))
            if match.group(2) == "/print":
                try:
                    printed = self.app.cost_per_task_print_page(batch_id, statement_ids)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    csv_content = self.app.store.cost_per_task_csv(
                        batch_id, statement_ids
                    )
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-cost-per-task.csv"',
                )
            page = self.app.cost_per_task_page(batch_id, statement_ids, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/split(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            declared = {
                name: next(iter(query.get(name) or []), None)
                for name in ("train", "validation", "test", "seed", "stratified")
            }
            if match.group(2) == "/print":
                try:
                    page = self.app.split_print_page(
                        batch_id,
                        declared["train"],
                        declared["validation"],
                        declared["test"],
                        declared["seed"],
                        declared["stratified"],
                    )
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(page)
            if match.group(2):
                if any(value is None for value in declared.values()):
                    return self._web_get_send_refused(
                        "Refused: declare train, validation, and test "
                        "percents, a seed, and stratified yes/no first; "
                        "there is no default."
                    )
                try:
                    csv_content = self.app.store.dataset_split_csv(
                        batch_id,
                        declared["train"] or "",
                        declared["validation"] or "",
                        declared["test"] or "",
                        declared["seed"] or "",
                        declared["stratified"] or "",
                    )
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content, f'attachment; filename="batch-{batch_id}-split.csv"'
                )
            page = self.app.split_page(
                batch_id,
                declared["train"],
                declared["validation"],
                declared["test"],
                declared["seed"],
                declared["stratified"],
                message,
                error,
            )
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/drift(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            other_text = next(iter(query.get("other") or []), None)
            if match.group(2) == "/print":
                try:
                    printed = self.app.drift_print_page(batch_id, other_text)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    csv_content = self.app.store.label_drift_csv(batch_id, other_text)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content, f'attachment; filename="batch-{batch_id}-drift.csv"'
                )
            page = self.app.drift_page(batch_id, other_text, message, error)
            return self._web_get_send_or_not_found(page)
        return False
