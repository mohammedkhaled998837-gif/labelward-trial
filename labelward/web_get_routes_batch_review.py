"""Batch triage, capacity, and agreement GET routes; behavior unchanged."""

import re

from .store_common import StoreError
from .web_get_routes_base import _WebGetRouteMixin


class _WebGetRoutesBatchReviewMixin(_WebGetRouteMixin):
    def _web_get_routes_batch_review(
        self,
        path: str,
        query: dict[str, list[str]],
        message: str | None,
        error: str | None,
    ) -> bool:
        match = re.fullmatch(r"/batch/(\d+)/uncertainty(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            threshold_text = next(iter(query.get("threshold") or []), None)
            if match.group(2) == "/print":
                try:
                    printed = self.app.uncertainty_print_page(batch_id, threshold_text)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    csv_content = self.app.store.uncertainty_queue_csv(
                        batch_id, threshold_text
                    )
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-uncertainty.csv"',
                )
            page = self.app.uncertainty_page(batch_id, threshold_text, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/triage(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            order_text = next(iter(query.get("order") or []), None)
            if match.group(2) == "/print":
                try:
                    printed = self.app.triage_print_page(batch_id, order_text)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    csv_content = self.app.store.disagreement_triage_csv(
                        batch_id, order_text
                    )
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content, f'attachment; filename="batch-{batch_id}-triage.csv"'
                )
            page = self.app.triage_page(batch_id, order_text, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/capacity(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            start_text = next(iter(query.get("start") or []), None)
            rates: dict[int, str] = {}
            for name, values in query.items():
                if not re.fullmatch(r"rate_\d+", name) or not values:
                    continue
                digits = name[5:]
                if len(digits) > 18:
                    return self._web_get_send_refused(
                        f"Refused: a daily rate names a labeler number "
                        f"of at most 18 digits; got {len(digits)} digits, "
                        "so nothing was computed or exported."
                    )
                labeler_id = int(digits)
                if labeler_id in rates or len(values) > 1:
                    return self._web_get_send_refused(
                        f"Refused: labeler {labeler_id} has a daily "
                        "rate written twice; keep one rate per labeler, "
                        "so nothing was computed or exported."
                    )
                rates[labeler_id] = values[0]
            if match.group(2) == "/print":
                try:
                    printed = self.app.capacity_print_page(batch_id, start_text, rates)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                if start_text is None or not start_text.strip():
                    return self._web_get_send_refused(
                        "Refused: choose a start date (?start=...) "
                        "and a daily rate per labeler first; "
                        "there is no default."
                    )
                try:
                    content = self.app.store.capacity_csv(batch_id, start_text, rates)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    content, f'attachment; filename="batch-{batch_id}-capacity.csv"'
                )
            page = self.app.capacity_page(batch_id, start_text, rates, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/pairs(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                try:
                    printed = self.app.pairs_print_page(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    csv_content = self.app.store.pair_matrix_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content, f'attachment; filename="batch-{batch_id}-pairs.csv"'
                )
            page = self.app.pairs_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/fleiss(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                try:
                    printed = self.app.fleiss_print_page(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    csv_content = self.app.store.fleiss_kappa_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content, f'attachment; filename="batch-{batch_id}-fleiss.csv"'
                )
            page = self.app.fleiss_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/label-agreement(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                try:
                    printed = self.app.label_agreement_print_page(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    csv_content = self.app.store.label_agreement_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-label-agreement.csv"',
                )
            page = self.app.label_agreement_page(batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/adjudication-aging(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            as_of_text = next(iter(query.get("as_of") or []), None)
            max_wait_text = next(iter(query.get("max_wait_days") or []), None)
            if match.group(2) == ".csv":
                try:
                    csv_content = self.app.store.adjudication_aging_csv(
                        batch_id, as_of_text, max_wait_text
                    )
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-adjudication-aging.csv"',
                )
            if match.group(2) == "/print":
                try:
                    page = self.app.adjudication_aging_print_page(
                        batch_id, as_of_text, max_wait_text
                    )
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(page)
            page = self.app.adjudication_aging_page(
                batch_id, as_of_text, max_wait_text, message, error
            )
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/balance(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            targets_text = next(iter(query.get("targets") or []), None)
            if match.group(2) == "/print":
                try:
                    printed = self.app.balance_print_page(batch_id, targets_text)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    csv_content = self.app.store.label_balance_csv(
                        batch_id, targets_text
                    )
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content, f'attachment; filename="batch-{batch_id}-balance.csv"'
                )
            page = self.app.balance_page(batch_id, targets_text, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/assignment-fairness(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            targets_text = next(iter(query.get("targets") or []), None)
            if match.group(2) == ".csv":
                try:
                    csv_content = self.app.store.assignment_fairness_csv(
                        batch_id, targets_text
                    )
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    csv_content,
                    f'attachment; filename="batch-{batch_id}-assignment-fairness.csv"',
                )
            if match.group(2) == "/print":
                try:
                    printed = self.app.assignment_fairness_print_page(
                        batch_id, targets_text
                    )
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_or_not_found(printed)
            page = self.app.assignment_fairness_page(
                batch_id, targets_text, message, error
            )
            return self._web_get_send_or_not_found(page)
        return False
