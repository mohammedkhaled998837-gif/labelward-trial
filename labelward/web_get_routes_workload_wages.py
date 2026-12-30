"""Workload, labeler load, batch compare, wage, and payout GET routes."""

import re

from .store_common import StoreError
from .web_get_routes_base import _WebGetRouteMixin


class _WebGetRoutesWorkloadWagesMixin(_WebGetRouteMixin):
    def _web_get_routes_workload_wages(
        self,
        path: str,
        query: dict[str, list[str]],
        message: str | None,
        error: str | None,
    ) -> bool:
        if path == "/workload":
            return self._web_get_send(
                200,
                self.app.workload_page(
                    next(iter(query.get("from") or []), None),
                    next(iter(query.get("to") or []), None),
                    message,
                    error,
                ),
            )
        if path == "/workload.csv":
            try:
                csv_content = self.app.store.labeler_workload_csv(
                    next(iter(query.get("from") or []), None),
                    next(iter(query.get("to") or []), None),
                )
            except StoreError as exc:
                return self._web_get_send_refused(f"Refused: {exc}")
            return self._web_get_send_csv(
                csv_content, 'attachment; filename="workload.csv"'
            )
        if path == "/workload/print":
            try:
                sheet = self.app.workload_print_page(
                    next(iter(query.get("from") or []), None),
                    next(iter(query.get("to") or []), None),
                )
            except StoreError as exc:
                return self._web_get_send_refused(f"Refused: {exc}")
            return self._web_get_send(200, sheet)
        if path == "/labeler-load":
            return self._web_get_send(
                200,
                self.app.labeler_load_page(
                    next(iter(query.get("capacities") or []), None),
                    message,
                    error,
                ),
            )
        if path == "/labeler-load/print":
            try:
                sheet = self.app.labeler_load_print_page(
                    next(iter(query.get("capacities") or []), None)
                )
            except StoreError as exc:
                return self._web_get_send_refused(f"Refused: {exc}")
            return self._web_get_send(200, sheet)
        if path == "/labeler-load.csv":
            try:
                csv_content = self.app.store.labeler_load_csv(
                    next(iter(query.get("capacities") or []), None)
                )
            except StoreError as exc:
                return self._web_get_send_refused(f"Refused: {exc}")
            return self._web_get_send_csv(
                csv_content, 'attachment; filename="labeler-load.csv"'
            )
        if path in ("/batch-compare", "/batch-compare.csv", "/batch-compare/print"):
            left_text = next(iter(query.get("left") or []), None)
            right_text = next(iter(query.get("right") or []), None)
            if left_text is None and right_text is None and path == "/batch-compare":
                return self._web_get_send(
                    200, self.app.batch_compare_page(None, None, message, error)
                )
            ids: list[int] = []
            for side, value in (("left", left_text), ("right", right_text)):
                if (
                    value is None
                    or not (value.isascii() and value.isdigit())
                    or len(value) > 18
                ):
                    return self._web_get_send_refused(
                        f"Refused: {side} batch {value!r} is not a batch "
                        "number; choose both batches, nothing was compared."
                    )
                ids.append(int(value))
            try:
                if path.endswith(".csv"):
                    csv_content = self.app.store.batch_compare_csv(ids[0], ids[1])
                    return self._web_get_send_csv(
                        csv_content, 'attachment; filename="batch-compare.csv"'
                    )
                if path == "/batch-compare/print":
                    page = self.app.batch_compare_print_page(ids[0], ids[1])
                else:
                    page = self.app.batch_compare_page(ids[0], ids[1], message, error)
            except StoreError as exc:
                return self._web_get_send_refused(f"Refused: {exc}")
            return self._web_get_send(200, page)
        if path == "/wages":
            return self._web_get_send(200, self.app.wages_page(message, error))
        if path == "/wages/print":
            return self._web_get_send(200, self.app.wages_print_page())
        if path == "/wages.csv":
            return self._web_get_send_csv(
                self.app.wages_csv(), 'attachment; filename="wages.csv"'
            )
        if path == "/wages/decisions/print":
            return self._web_get_send(
                200, self.app.wage_statement_decisions_print_page()
            )
        if path == "/wages/decisions.csv":
            return self._web_get_send_csv(
                self.app.wage_statement_decisions_csv(),
                'attachment; filename="wage-statement-decisions.csv"',
            )
        if path == "/wages/entry-decisions/print":
            return self._web_get_send(200, self.app.wage_entry_decisions_print_page())
        if path == "/wages/entry-decisions.csv":
            return self._web_get_send_csv(
                self.app.wage_entry_decisions_csv(),
                'attachment; filename="wage-entry-decisions.csv"',
            )
        match = re.fullmatch(r"/wages/(\d+)/corrections(\.csv|/print)", path)
        if match:
            statement_id = int(match.group(1))
            if match.group(2) == ".csv":
                corrections_content = self.app.wage_corrections_csv(statement_id)
                if corrections_content is None:
                    return self._web_get_send_not_found()
                return self._web_get_send_csv(
                    corrections_content,
                    f'attachment; filename="wage-corrections-{statement_id}.csv"',
                )
            corrections_printed = self.app.wage_corrections_print_page(statement_id)
            return self._web_get_send_or_not_found(corrections_printed)
        match = re.fullmatch(r"/wages/(\d+)/payouts(\.csv|/print)", path)
        if match:
            statement_id = int(match.group(1))
            if match.group(2) == ".csv":
                payout_content = self.app.payout_batches_csv(statement_id)
                if payout_content is None:
                    return self._web_get_send_not_found()
                return self._web_get_send_csv(
                    payout_content,
                    f'attachment; filename="payout-batches-{statement_id}.csv"',
                )
            payout_printed = self.app.payout_batches_print_page(statement_id)
            return self._web_get_send_or_not_found(payout_printed)
        match = re.fullmatch(r"/wages/(\d+)(\.csv|/print)?", path)
        if match:
            statement_id = int(match.group(1))
            if match.group(2) == ".csv":
                try:
                    content = self.app.store.wage_statement_csv(statement_id)
                except StoreError as exc:
                    return self._web_get_send(
                        400, self.app.page("Hours and pay", "", error=str(exc))
                    )
                return self._web_get_send_csv(
                    content, f'attachment; filename="pay-statement-{statement_id}.csv"'
                )
            if match.group(2) == "/print":
                try:
                    printed = self.app.wage_statement_print_page(statement_id)
                except StoreError as exc:
                    return self._web_get_send(
                        400, self.app.page("Hours and pay", "", error=str(exc))
                    )
                return self._web_get_send_or_not_found(printed)
            wage_page = self.app.wage_statement_page(statement_id, message, error)
            return self._web_get_send_or_not_found(wage_page)
        match = re.fullmatch(r"/payout/(\d+)(\.csv|/print)?", path)
        if match:
            payout_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.payout_batch_print_page(payout_id)
                return self._web_get_send_or_not_found(printed)
            if match.group(2):
                try:
                    content = self.app.store.payout_batch_csv(payout_id)
                except StoreError as exc:
                    return self._web_get_send(
                        400, self.app.page("Payout batch", "", error=str(exc))
                    )
                return self._web_get_send_csv(
                    content, f'attachment; filename="payout-{payout_id}.csv"'
                )
            payout_page = self.app.payout_batch_page(payout_id, message, error)
            return self._web_get_send_or_not_found(payout_page)
        return False
