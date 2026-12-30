"""Gold reading and reporting: lists, scores, difficulty, coverage."""

import io
from typing import TYPE_CHECKING, TypedDict

from .csv_writer import csv_writer
from .gold_coverage import GoldCoverageReport, coverage_csv, coverage_report
from .gold_difficulty import (
    GoldDifficultyReport,
    GoldWrongAnswer,
    difficulty_csv,
    difficulty_report,
)
from .gold_print import gold_print_csv, median_labeler_score_percent
from .store_batches_types import BatchRow
from .store_common import (
    ActionDecisionRow,
    action_decision_events,
)
from .store_contract import StoreContract


class GoldRow(TypedDict):
    item_id: int
    external_id: str
    text: str | None
    expected_label: str
    status: str
    assigned: int
    answered: int
    correct: int


GoldDecisionRow4025 = ActionDecisionRow


class GoldScoreRow(TypedDict):
    labeler_id: int
    labeler_name: str
    assigned: int
    answered: int
    correct: int
    score: float | None


class StoreGoldReportsMixin(StoreContract):
    if TYPE_CHECKING:

        def _gold_batch(self, batch_id: int) -> BatchRow: ...

    def list_gold_decision_events4025(self) -> list[GoldDecisionRow4025]:
        """Every recorded gold decision across batches, newest
        first."""
        return action_decision_events(
            self.db,
            {
                "gold_added": "added",
                "gold_imported": "imported",
                "gold_assigned": "assigned",
                "gold_withdrawn": "withdrawn",
                "gold_restored": "restored",
            },
        )

    def list_gold(self, batch_id: int) -> list[GoldRow]:
        rows = self.db.execute(
            "SELECT i.id AS item_id, i.external_id, i.text, "
            "g.expected_label, g.status, "
            "(SELECT COUNT(*) FROM assignments a WHERE a.item_id = i.id) "
            "AS assigned, "
            "(SELECT COUNT(*) FROM submissions s WHERE s.item_id = i.id "
            "AND s.status = 'active') AS answered, "
            "(SELECT COUNT(*) FROM submissions s WHERE s.item_id = i.id "
            "AND s.status = 'active' AND s.label = g.expected_label) "
            "AS correct "
            "FROM gold_tasks g JOIN items i ON i.id = g.item_id "
            "WHERE g.batch_id = ? ORDER BY i.position, i.id",
            (batch_id,),
        ).fetchall()
        return [
            {
                "item_id": int(r["item_id"]),
                "external_id": str(r["external_id"]),
                "text": str(r["text"]) if r["text"] is not None else None,
                "expected_label": str(r["expected_label"]),
                "status": str(r["status"]),
                "assigned": int(r["assigned"]),
                "answered": int(r["answered"]),
                "correct": int(r["correct"]),
            }
            for r in rows
        ]

    def gold_scores(self, batch_id: int) -> list[GoldScoreRow]:
        rows = self.db.execute(
            "SELECT l.id AS labeler_id, l.name AS labeler_name, "
            "COUNT(a.id) AS assigned, "
            "SUM(CASE WHEN s.id IS NOT NULL THEN 1 ELSE 0 END) AS answered, "
            "SUM(CASE WHEN s.label = g.expected_label THEN 1 ELSE 0 END) "
            "AS correct "
            "FROM assignments a "
            "JOIN gold_tasks g ON g.item_id = a.item_id "
            "AND g.status = 'active' "
            "JOIN labelers l ON l.id = a.labeler_id "
            "LEFT JOIN submissions s ON s.assignment_id = a.id "
            "AND s.status = 'active' "
            "WHERE a.batch_id = ? "
            "GROUP BY l.id, l.name ORDER BY l.name",
            (batch_id,),
        ).fetchall()
        scores: list[GoldScoreRow] = []
        for r in rows:
            answered = int(r["answered"] or 0)
            correct = int(r["correct"] or 0)
            scores.append(
                {
                    "labeler_id": int(r["labeler_id"]),
                    "labeler_name": str(r["labeler_name"]),
                    "assigned": int(r["assigned"]),
                    "answered": answered,
                    "correct": correct,
                    "score": (correct / answered) if answered else None,
                }
            )
        return scores

    def gold_scores_csv(self, batch_id: int) -> bytes:
        batch = self._gold_batch(batch_id)
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerow(
            [
                "batch",
                "labeler",
                "assigned",
                "answered",
                "correct",
                "score_percent",
                "median_labeler_score_percent",
            ]
        )
        scores = self.gold_scores(batch_id)
        median_percent = median_labeler_score_percent(scores)
        for score in scores:
            writer.writerow(
                [
                    batch["name"],
                    score["labeler_name"],
                    score["assigned"],
                    score["answered"],
                    score["correct"],
                    (
                        f"{score['score'] * 100:.1f}"
                        if score["score"] is not None
                        else ""
                    ),
                    median_percent,
                ]
            )
        return out.getvalue().encode("utf-8")

    def gold_difficulty(self, batch_id: int) -> GoldDifficultyReport:
        """Hardest active gold tasks first; see gold_difficulty.py."""
        self._gold_batch(batch_id)
        wrong_by_item: dict[int, list[GoldWrongAnswer]] = {}
        for r in self.db.execute(
            "SELECT s.item_id, s.label, COUNT(*) AS n FROM submissions s "
            "JOIN gold_tasks g ON g.item_id = s.item_id "
            "AND g.status = 'active' "
            "WHERE g.batch_id = ? AND s.status = 'active' "
            "AND s.label != g.expected_label "
            "GROUP BY s.item_id, s.label",
            (batch_id,),
        ):
            wrong_by_item.setdefault(int(r["item_id"]), []).append(
                {"label": str(r["label"]), "count": int(r["n"])}
            )
        return difficulty_report(self.list_gold(batch_id), wrong_by_item)

    def gold_difficulty_csv(self, batch_id: int) -> bytes:
        batch = self._gold_batch(batch_id)
        return difficulty_csv(batch["name"], self.gold_difficulty(batch_id))

    def gold_coverage(self, batch_id: int) -> GoldCoverageReport:
        """Active gold per expected label; see gold_coverage.py."""
        batch = self._gold_batch(batch_id)
        return coverage_report(batch["label_set"], self.list_gold(batch_id))

    def gold_coverage_csv(self, batch_id: int) -> bytes:
        batch = self._gold_batch(batch_id)
        return coverage_csv(batch["name"], self.gold_coverage(batch_id))

    def gold_print_csv(self, batch_id: int) -> bytes:
        """The printable gold report as one combined CSV, reading
        the same scores, difficulty and coverage the screens show."""
        batch = self._gold_batch(batch_id)
        return gold_print_csv(
            batch["name"],
            self.gold_scores(batch_id),
            self.gold_difficulty(batch_id),
            self.gold_coverage(batch_id),
        )
