"""Open load across live batches (labeler_load.py)."""

from .labeler_load import LoadReport, load_csv, load_report, parse_capacities
from .store_contract import StoreContract


class StoreLabelerLoadMixin(StoreContract):
    def labeler_load(self, capacities_text: str | None = None) -> LoadReport:
        roster = [
            str(r["name"])
            for r in self.db.execute("SELECT name FROM labelers ORDER BY name")
        ]
        capacities = parse_capacities(capacities_text, roster)
        counts: dict[str, dict[str, int]] = {}
        for r in self.db.execute(
            "SELECT l.name AS labeler, a.status AS status, COUNT(*) AS n "
            "FROM assignments a "
            "JOIN labelers l ON l.id = a.labeler_id "
            "JOIN batches b ON b.id = a.batch_id "
            "WHERE a.status IN ('pending', 'rework') "
            "AND b.archived_at IS NULL "
            "AND a.item_id NOT IN (SELECT item_id FROM gold_tasks) "
            "AND a.item_id NOT IN (SELECT item_id FROM exclusions) "
            "GROUP BY l.name, a.status"
        ):
            counts.setdefault(str(r["labeler"]), {})[str(r["status"])] = int(r["n"])
        archived = self.db.execute(
            "SELECT COUNT(*) AS n FROM assignments a "
            "JOIN batches b ON b.id = a.batch_id "
            "WHERE a.status IN ('pending', 'rework') "
            "AND b.archived_at IS NOT NULL"
        ).fetchone()
        return load_report(roster, counts, int(archived["n"]), capacities)

    def labeler_load_csv(self, capacities_text: str | None = None) -> str:
        return load_csv(self.labeler_load(capacities_text))
