"""Batch gold, review-sample, item, and assignment GET routes."""

import re
from collections.abc import Callable

from . import exporters
from .store_common import StoreError
from .web_get_routes_base import _WebGetRouteMixin


class _WebGetRoutesBatchGoldMixin(_WebGetRouteMixin):
    def _web_get_routes_batch_gold(
        self,
        path: str,
        query: dict[str, list[str]],
        message: str | None,
        error: str | None,
    ) -> bool:
        match = re.fullmatch(
            r"/batch/(\d+)(?:/(items|disagreements|quality|deliver|gold))?", path
        )
        if match:
            batch_id = int(match.group(1))
            section = match.group(2)
            sections: dict[
                str | None, Callable[[int, str | None, str | None], bytes | None]
            ] = {
                None: self.app.batch_page,
                "items": self.app.items_page,
                "disagreements": self.app.disagreements_page,
                "quality": self.app.quality_page,
                "deliver": self.app.deliver_page,
                "gold": self.app.gold_page,
            }
            page = sections[section](batch_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/gold-difficulty(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                print_page = self.app.gold_difficulty_print_page(batch_id)
                return self._web_get_send_or_not_found(print_page)
            if match.group(2):
                try:
                    content = self.app.store.gold_difficulty_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    content,
                    f'attachment; filename="batch-{batch_id}-gold-difficulty.csv"',
                )
            try:
                page = self.app.gold_difficulty_page(batch_id, message, error)
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.page("Bad request", "", error=str(exc))
                )
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/gold-coverage(\.csv|/print)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2) == "/print":
                print_page = self.app.gold_coverage_print_page(batch_id)
                return self._web_get_send_or_not_found(print_page)
            if match.group(2):
                try:
                    content = self.app.store.gold_coverage_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    content,
                    f'attachment; filename="batch-{batch_id}-gold-coverage.csv"',
                )
            try:
                page = self.app.gold_coverage_page(batch_id, message, error)
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.page("Bad request", "", error=str(exc))
                )
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/summary-print(\.csv)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2):
                summary_content = self.app.batch_summary_csv(batch_id)
                if summary_content is None:
                    return self._web_get_send_not_found()
                return self._web_get_send_csv(
                    summary_content,
                    f'attachment; filename="batch-{batch_id}-summary.csv"',
                )
            print_page = self.app.batch_summary_print_page(batch_id)
            return self._web_get_send_or_not_found(print_page)
        match = re.fullmatch(r"/batch/(\d+)/gold-print(\.csv)?", path)
        if match:
            batch_id = int(match.group(1))
            if match.group(2):
                try:
                    content = self.app.store.gold_print_csv(batch_id)
                except StoreError as exc:
                    return self._web_get_send_refused(f"Refused: {exc}")
                return self._web_get_send_csv(
                    content, f'attachment; filename="batch-{batch_id}-gold-print.csv"'
                )
            try:
                print_page = self.app.gold_print_page(batch_id)
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.page("Bad request", "", error=str(exc))
                )
            return self._web_get_send_or_not_found(print_page)
        match = re.fullmatch(r"/batch/(\d+)/gold\.csv", path)
        if match:
            try:
                content = self.app.store.gold_scores_csv(int(match.group(1)))
            except StoreError:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                content, 'attachment; filename="gold-scores.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/review-sample", path)
        if match:
            page = self.app.review_sample_page(int(match.group(1)), message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/batch/(\d+)/review-sample/print", path)
        if match:
            printed = self.app.review_samples_print_page(int(match.group(1)))
            return self._web_get_send_or_not_found(printed)
        match = re.fullmatch(r"/batch/(\d+)/review-sample\.csv", path)
        if match:
            batch_id = int(match.group(1))
            csv_content = self.app.review_samples_csv(batch_id)
            if csv_content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                csv_content,
                f'attachment; filename="batch-{batch_id}-review-samples.csv"',
            )
        match = re.fullmatch(r"/batch/(\d+)/review-sample/(\d+)\.csv", path)
        if match:
            batch_id, sample_id = int(match.group(1)), int(match.group(2))
            try:
                csv_content = self.app.store.review_sample_csv(batch_id, sample_id)
            except StoreError as exc:
                return self._web_get_send(
                    400, self.app.page("Review sample", "", error=str(exc))
                )
            return self._web_get_send_csv(
                csv_content, f'attachment; filename="review-sample-{sample_id}.csv"'
            )
        match = re.fullmatch(r"/batch/(\d+)/review-sample/(\d+)/print", path)
        if match:
            printed = self.app.review_sample_print_page(
                int(match.group(1)), int(match.group(2))
            )
            return self._web_get_send_or_not_found(printed)
        match = re.fullmatch(r"/item/(\d+)/history(\.csv|/print)", path)
        if match:
            item_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.item_history_print_page(item_id)
                return self._web_get_send_or_not_found(printed)
            history_content = self.app.item_history_csv(item_id)
            if history_content is None:
                return self._web_get_send_not_found()
            return self._web_get_send_csv(
                history_content, f'attachment; filename="item-{item_id}-history.csv"'
            )
        match = re.fullmatch(r"/item/(\d+)(\.csv|/print)?", path)
        if match:
            item_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.item_print_page(item_id)
                return self._web_get_send_or_not_found(printed)
            if match.group(2) == ".csv":
                item_content = self.app.item_csv(item_id)
                if item_content is None:
                    return self._web_get_send_not_found()
                return self._web_get_send_csv(
                    item_content, f'attachment; filename="item-{item_id}.csv"'
                )
            page = self.app.item_page(item_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/assignment/(\d+)(\.csv|/print)?", path)
        if match:
            assignment_id = int(match.group(1))
            if match.group(2) == "/print":
                printed = self.app.assignment_print_page(assignment_id)
                return self._web_get_send_or_not_found(printed)
            if match.group(2) == ".csv":
                assignment_content = self.app.assignment_csv(assignment_id)
                if assignment_content is None:
                    return self._web_get_send_not_found()
                return self._web_get_send_csv(
                    assignment_content,
                    f'attachment; filename="assignment-{assignment_id}.csv"',
                )
            page = self.app.assignment_page(assignment_id, message, error)
            return self._web_get_send_or_not_found(page)
        match = re.fullmatch(r"/delivery/(\d+)/download", path)
        if match:
            delivery = self.app.store.get_delivery(int(match.group(1)))
            if not delivery:
                return self._web_get_send_not_found()
            content_type = exporters.FORMATS[delivery["format"]][1]
            return self._web_get_send(
                200,
                delivery["content"],
                content_type,
                {
                    "Content-Disposition": (
                        f'attachment; filename="{delivery["filename"]}"'
                    )
                },
            )
        return False
