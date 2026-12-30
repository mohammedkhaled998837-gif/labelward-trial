"""Assignment load fairness for one batch (assignment_fairness.py)."""

from .assignment_fairness import (
    FairnessReport,
    fairness_csv,
    fairness_report,
    parse_fairness_targets,
)
from .store_common import StoreError
from .store_contract import StoreContract


class StoreAssignmentFairnessMixin(StoreContract):
    def assignment_fairness(
        self, batch_id: int, targets_text: str | None = None
    ) -> FairnessReport:
        """Standing load per labeler, vs entered targets only."""
        if self.get_batch(batch_id) is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        roster = [
            str(r["name"])
            for r in self.db.execute("SELECT name FROM labelers ORDER BY name")
        ]
        targets = parse_fairness_targets(targets_text, roster)
        counts: dict[str, int] = {}
        cancelled = 0
        for row in self.db.execute(
            "SELECT l.name AS labeler, a.status AS status, "
            "COUNT(*) AS n FROM assignments a "
            "JOIN labelers l ON l.id = a.labeler_id "
            "WHERE a.batch_id = ? "
            "AND a.item_id NOT IN (SELECT item_id FROM gold_tasks) "
            "AND a.item_id NOT IN (SELECT item_id FROM exclusions) "
            "GROUP BY l.name, a.status",
            (batch_id,),
        ):
            if str(row["status"]) == "cancelled":
                cancelled += int(row["n"])
            else:
                name = str(row["labeler"])
                counts[name] = counts.get(name, 0) + int(row["n"])
        return fairness_report(counts, cancelled, targets)

    def assignment_fairness_csv(
        self, batch_id: int, targets_text: str | None = None
    ) -> str:
        """The fairness comparison as CSV; refuses without targets."""
        return fairness_csv(self.assignment_fairness(batch_id, targets_text))
