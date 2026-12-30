"""Throughput, outlier, revision, cost, and error-trend reports."""

import datetime
from decimal import Decimal

from .cost_per_task import CostPerTaskReport, cost_per_task_csv, cost_per_task_report
from .error_trend import ErrorTrendReport, trend_csv, trend_report
from .revisions import RevisionsReport, revisions_csv, revisions_report
from .store_common import StoreError
from .store_instructions_causes import pattern_causes
from .store_quality_base import StoreQualityBaseMixin
from .store_wages import WageStatementRow
from .throughput import ThroughputReport, throughput_csv, throughput_report
from .time_outliers import (
    TimedAnswer,
    TimeOutliersReport,
    parse_factor,
    time_outliers_csv,
    time_outliers_report,
)


class StoreQualityOperationsMixin(StoreQualityBaseMixin):
    def labeler_throughput(self, batch_id: int) -> ThroughputReport:
        """Current answers and recorded lead times, per labeler.

        The recorded time is the annotation extra's lead_time
        seconds kept from import; an answer's results repeat it, so
        the first recorded number counts once per answer. Answers
        with no recorded time are counted beside, never guessed;
        no recorded times, or a zero total, is undefined, never 0
        or infinite. Excluded tasks never enter and gold never
        reaches list_items.
        """
        batch = self.get_batch(batch_id)
        if batch is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        states = self._item_states(batch, self.list_items(batch_id))
        roster: dict[int, str] = {}
        answers: list[tuple[int, str, float | None]] = []
        for state in states:
            for assignment in state["assignments"]:
                roster[assignment["labeler_id"]] = assignment["labeler_name"]
            if state.get("exclusion"):
                continue
            for sub in state["active_submissions"]:
                seconds: float | None = None
                for annotation in sub["annotations"]:
                    extra = annotation.get("extra") or {}
                    recorded = extra.get("lead_time")
                    if isinstance(recorded, (int, float)) and not isinstance(
                        recorded, bool
                    ):
                        seconds = float(recorded)
                        break
                answers.append((sub["labeler_id"], sub["labeler_name"], seconds))
        return throughput_report(roster.items(), answers)

    def labeler_throughput_csv(self, batch_id: int) -> str:
        return throughput_csv(self.labeler_throughput(batch_id))

    def time_outliers(
        self, batch_id: int, factor_text: str | None = None
    ) -> TimeOutliersReport:
        """Current answers far from the median recorded lead time.

        The factor is the lead's, above 1, with no default: slow
        is strictly over factor x median, fast strictly under
        median / factor. The recorded time is the annotation
        extra's lead_time seconds, once per answer as on the
        throughput page. Answers with no recorded time are
        counted beside, never guessed; no timed answers, or a
        zero median, lists no rows. Excluded tasks never enter
        and gold never reaches list_items.
        """
        batch = self.get_batch(batch_id)
        if batch is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        factor = parse_factor(factor_text)
        states = self._item_states(batch, self.list_items(batch_id))
        answers: list[TimedAnswer] = []
        for state in states:
            if state.get("exclusion"):
                continue
            for sub in state["active_submissions"]:
                seconds: Decimal | None = None
                for annotation in sub["annotations"]:
                    extra = annotation.get("extra") or {}
                    recorded = extra.get("lead_time")
                    if isinstance(recorded, (int, float)) and not isinstance(
                        recorded, bool
                    ):
                        seconds = Decimal(str(recorded))
                        break
                answers.append(
                    {
                        "item_id": state["item"]["id"],
                        "external_id": state["item"]["external_id"],
                        "labeler_name": sub["labeler_name"],
                        "seconds": seconds,
                    }
                )
        return time_outliers_report(answers, factor)

    def time_outliers_csv(self, batch_id: int, factor_text: str | None = None) -> str:
        """The outlier rows as CSV; refuses without a factor."""
        return time_outliers_csv(self.time_outliers(batch_id, factor_text))

    def answer_revisions(self, batch_id: int) -> RevisionsReport:
        """Per-task answer timeline: original, revisions, decisions.

        Built from the quality report's states, rework, and final
        corrections, so it can never disagree with the agreement
        numbers. Gold never reaches list_items; excluded tasks stay
        in with their exclusion named.
        """
        if self.get_batch(batch_id) is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        quality = self.quality(batch_id)
        return revisions_report(
            quality["states"], quality["rework"], quality["corrections"]
        )

    def answer_revisions_csv(self, batch_id: int) -> str:
        return revisions_csv(self.answer_revisions(batch_id))

    def cost_per_task(
        self, batch_id: int, statement_ids: list[int]
    ) -> CostPerTaskReport:
        """Selected wage statements' pay over this batch's finals.

        The leader selects the statements; an empty selection
        computes nothing (the screen asks, the CSV refuses). A
        repeated or unknown statement is refused by name so no
        pay is counted twice or invented. Final tasks count
        classification finals plus decided detection box sets;
        gold and excluded tasks never reach the count.
        """
        if self.get_batch(batch_id) is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        seen: set[int] = set()
        statements: list[WageStatementRow] = []
        for statement_id in statement_ids:
            if statement_id in seen:
                raise StoreError(
                    f"statement {statement_id} is selected twice; its "
                    "pay would count twice, so nothing was computed "
                    "or exported"
                )
            seen.add(statement_id)
            statement = self.get_wage_statement(statement_id)
            if statement is None:
                raise StoreError(
                    f"statement {statement_id} does not exist; "
                    "nothing was computed or exported"
                )
            statements.append(statement)
        quality = self.quality(batch_id)
        final_total = quality["final_total"] + (quality["final_box_sets_decided"] or 0)
        return cost_per_task_report(final_total, statements)

    def cost_per_task_csv(self, batch_id: int, statement_ids: list[int]) -> str:
        """The cost as CSV; refuses without a selected statement."""
        return cost_per_task_csv(self.cost_per_task(batch_id, statement_ids))

    def error_cause_trend(self, batch_id: int) -> ErrorTrendReport:
        """Recorded error causes by ISO week of adjudication.

        An error is an original answer differing from the final
        label (the Repeated errors definition), single-labeled and
        excluded tasks out, gold never in list_items. The cause is
        the lead's recorded pattern cause for that labeler, chosen
        label, final label, and instruction version; no recorded
        cause counts as uncategorised, named. The week is the ISO
        week of the day the adjudication was recorded; errors with
        no adjudication date are counted beside, never guessed
        into a week. A detection batch is refused by name: causes
        are recorded over labels.
        """
        batch = self.get_batch(batch_id)
        if batch is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        if batch["task_type"] == "detection":
            raise StoreError(
                "the error-cause trend is over labels; this is a "
                "detection batch, so use Box agreement (IoU) instead; "
                "nothing was exported"
            )
        causes = pattern_causes(self.db)
        states = self._item_states(batch, self.list_items(batch_id))
        errors: list[tuple[datetime.date | None, str | None]] = []
        for state in states:
            if state.get("exclusion"):
                continue
            final = state["final"]
            if final is None:
                continue
            final_label = final["label"]
            if final_label is None or final["provenance"] == "single-labeled":
                continue
            adjudication = state["adjudication"]
            when: datetime.date | None = None
            if adjudication is not None:
                try:
                    when = datetime.date.fromisoformat(adjudication["created_at"][:10])
                except ValueError:
                    when = None
            versions = {
                a["id"]: a["instruction_version_id"] for a in state["assignments"]
            }
            for sub in state["all_submissions"]:
                chose = sub["original_label"]
                if chose is None or chose == final_label:
                    continue
                key = (
                    sub["labeler_id"],
                    chose,
                    final_label,
                    versions.get(sub["assignment_id"]) or 0,
                )
                errors.append((when, causes.get(key)))
        return trend_report(errors)

    def error_cause_trend_csv(self, batch_id: int) -> str:
        return trend_csv(self.error_cause_trend(batch_id))
