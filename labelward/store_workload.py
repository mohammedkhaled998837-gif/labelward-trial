"""Assigned vs completed workload across batches (workload.py)."""

import datetime

from .store_common import StoreError
from .store_contract import StoreContract
from .workload import WorkloadReport, workload_csv, workload_report


def _range_date(text: str | None, name: str) -> datetime.date:
    if text is None or not text.strip(" \t"):
        raise StoreError(
            f"declare the {name} date of the workload range first; "
            "there is no default range and nothing is counted "
            "before you declare it"
        )
    try:
        parsed = datetime.date.fromisoformat(text.strip(" \t"))
    except ValueError:
        raise StoreError(
            f"workload {name} date {text!r} is not a date; write it as YYYY-MM-DD"
        ) from None
    if parsed.isoformat() != text.strip(" \t"):
        raise StoreError(
            f"workload {name} date {text!r} is not a date; write it as YYYY-MM-DD"
        )
    return parsed


class StoreWorkloadMixin(StoreContract):
    def labeler_workload(
        self, start_text: str | None, end_text: str | None
    ) -> WorkloadReport:
        start = _range_date(start_text, "from")
        end = _range_date(end_text, "to")
        if end < start:
            raise StoreError(
                f"workload range ends {end.isoformat()} before it "
                f"starts {start.isoformat()}; declare a range that "
                "runs forward"
            )
        labelers = [
            str(r["name"])
            for r in self.db.execute("SELECT name FROM labelers ORDER BY name")
        ]
        counts = [
            (str(r["labeler"]), str(r["batch"]), str(r["status"]), int(r["n"]))
            for r in self.db.execute(
                "SELECT l.name AS labeler, b.name AS batch, "
                "a.status AS status, COUNT(*) AS n "
                "FROM assignments a "
                "JOIN labelers l ON l.id = a.labeler_id "
                "JOIN batches b ON b.id = a.batch_id "
                "WHERE substr(a.created_at, 1, 10) BETWEEN ? AND ? "
                "AND a.item_id NOT IN (SELECT item_id FROM gold_tasks) "
                "AND a.item_id NOT IN (SELECT item_id FROM exclusions) "
                "GROUP BY l.name, b.name, a.status",
                (start.isoformat(), end.isoformat()),
            )
        ]
        return workload_report(start.isoformat(), end.isoformat(), labelers, counts)

    def labeler_workload_csv(self, start_text: str | None, end_text: str | None) -> str:
        return workload_csv(self.labeler_workload(start_text, end_text))
