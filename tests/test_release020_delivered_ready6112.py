"""Hand numbers first:

1) Six tasks, no delivery at all, two tasks sent back for rework:
   delivered 0 (nothing is in a current delivery version),
   ready 3 (final, not sent back, not delivered),
   unlabeled 3 (the two sent back plus the one with no final),
   excluded 0; 0 + 3 + 0 + 3 = 6 imported.
2) Finals good 2, bad 1 standing, and one more bad task whose two
   assignments are both sent back: that task has no final while it
   is out, so per-label finals read good 2, bad 1. When both
   assignments return bad, the task is final bad again:
   good 2, bad 2.
3) November issued with 20 imported. T02 is then corrected, and a
   new batch of 6 tasks recorded 2026-11-28 arrives: imported
   20 -> 26, and that line's cause is the new batch, not the
   correction. The final bad line moves by the correction alone.
"""

import csv
import io
import json
import unittest

from labelward import exporters
from labelward.importers import parse_csv
from labelward.store import Store
from labelward.store_periods_snapshot_types import snapshot_totals
from tests.http_helper import HttpDay

LABELS = ["good", "bad"]


def make_batch(
    store: Store, name: str, ids: list[str], recorded: str | None = None
) -> int:
    lines = ["id,text"] + [f"{i},message {i}" for i in ids]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name,
        "classification",
        LABELS,
        "csv",
        result,
        recorded_date_value=recorded,
    )
    assert batch_id is not None
    return int(batch_id)


def assignments(store: Store, batch_id: int) -> dict[tuple[str, str], int]:
    out: dict[tuple[str, str], int] = {}
    for labeler in store.list_labelers():
        for a in store.assignments_for_labeler(labeler["id"]):
            if a["batch_id"] == batch_id:
                out[(a["external_id"], labeler["name"])] = a["id"]
    return out


def submit(store: Store, assignment_id: int, label: str) -> None:
    store.submit(assignment_id, [{"label": label, "bbox": None, "coord": None}])


class DeliveredReadyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")

    def tearDown(self) -> None:
        self.day.close()

    def agree(self, batch_id: int, answers: dict[str, str]) -> None:
        by_key = assignments(self.store, batch_id)
        for external_id, label in answers.items():
            submit(self.store, by_key[(external_id, "Sara")], label)
            submit(self.store, by_key[(external_id, "Omar")], label)

    def test_no_delivery_ready_and_rework_out_of_finals(self) -> None:
        batch = make_batch(
            self.store,
            "Ready6112",
            ["T1", "T2", "T3", "T4", "T5", "T6"],
            recorded="2026-11-03",
        )
        self.store.assign_batch(batch, [self.sara["id"], self.omar["id"]], 6)
        # Finals: T1 good, T2 good, T3 bad, T4 bad, T5 bad; T6 none.
        self.agree(
            batch,
            {"T1": "good", "T2": "good", "T3": "bad", "T4": "bad", "T5": "bad"},
        )
        by_key = assignments(self.store, batch)
        # Two tasks sent back: T4 and T5 (one assignment each).
        self.store.request_rework(by_key[("T4", "Sara")], "Re-read T4.", "Lead")
        self.store.request_rework(by_key[("T5", "Sara")], "Re-read T5.", "Lead")

        month = self.store.month("2026-11-01", "2026-11-30")
        totals = month["totals"]
        self.assertEqual(
            (
                totals["imported"],
                totals["delivered"],
                totals["ready"],
                totals["excluded"],
                totals["unlabeled"],
            ),
            (6, 0, 3, 0, 3),
        )
        self.assertEqual(
            totals["delivered"]
            + totals["ready"]
            + totals["excluded"]
            + totals["unlabeled"],
            totals["imported"],
        )
        row = month["batches"][0]
        self.assertEqual((row["delivered"], row["ready"], row["unlabeled"]), (0, 3, 3))
        project_total = month["project_split"][-1]
        self.assertEqual(
            (
                project_total["imported"],
                project_total["delivered"],
                project_total["ready"],
                project_total["excluded"],
                project_total["unlabeled"],
            ),
            (6, 0, 3, 0, 3),
        )
        # Item 2 at this state: T4/T5 out, standing finals good2 bad1.
        self.assertEqual(totals["per_label_final"], {"good": 2, "bad": 1})
        self.assertEqual(totals["final_total"], 3)
        quality = self.store.quality(batch)
        self.assertEqual(quality["per_label_final"], {"good": 2, "bad": 1})
        self.assertEqual(quality["final_total"], 3)

        # Surfaces: month page, print, CSV, JSON, projects print/CSV,
        # period page/print/CSV.
        period = "start=2026-11-01&end=2026-11-30"
        for path in (
            f"/month?{period}",
            f"/month/print?{period}",
            f"/month/batches/print?{period}",
            f"/month/projects/print?{period}",
            "/periods?level=month&period=2026-11",
            "/periods/print?level=month&period=2026-11",
        ):
            status, page = self.day.get(path)
            self.assertEqual(status, 200, path)
            self.assertIn("ready", page.lower(), path)
            self.assertTrue(
                "delivered 0" in page.lower().replace("\n", " ")
                or "<td>6</td><td>0</td><td>3</td>" in page,
                path,
            )
        status, raw = self.day.get(f"/month.csv?{period}")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertTrue(rows)
        self.assertIn("ready", rows[0])
        self.assertEqual(
            sum(
                int(r["ready"])
                for r in rows
                if r.get("section") == "batch" and r.get("ready")
            ),
            3,
        )
        status, raw = self.day.get(f"/month/report.json?{period}")
        self.assertEqual(status, 200)
        report = json.loads(raw)
        text = json.dumps(report)
        self.assertIn('"ready": 3', text)
        self.assertIn('"delivered": 0', text)
        status, raw = self.day.get("/periods.csv?level=month&period=2026-11")
        self.assertEqual(status, 200)
        self.assertIn("ready", raw.lower())

        # Both sent-back tasks return bad: finals good2 bad3,
        # ready rises to 5, unlabeled falls to 1 (T6 only).
        submit(self.store, by_key[("T4", "Sara")], "bad")
        submit(self.store, by_key[("T5", "Sara")], "bad")
        month = self.store.month("2026-11-01", "2026-11-30")
        self.assertEqual(month["totals"]["per_label_final"], {"good": 2, "bad": 3})
        self.assertEqual(
            (
                month["totals"]["delivered"],
                month["totals"]["ready"],
                month["totals"]["unlabeled"],
            ),
            (0, 5, 1),
        )

    def test_both_assignments_out_then_return_bad(self) -> None:
        # Item 2 exactly: good 2 and bad 1 standing, the fourth
        # task (final bad) has both assignments sent back, so it
        # is out of the finals; both return bad, good 2 bad 2.
        batch = make_batch(
            self.store, "Finals6112", ["A", "B", "C", "D"], recorded="2026-11-03"
        )
        self.store.assign_batch(batch, [self.sara["id"], self.omar["id"]], 4)
        self.agree(batch, {"A": "good", "B": "good", "C": "bad", "D": "bad"})
        by_key = assignments(self.store, batch)
        self.store.request_rework(by_key[("D", "Sara")], "Re-read D.", "Lead")
        self.store.request_rework(by_key[("D", "Omar")], "Re-read D.", "Lead")
        quality = self.store.quality(batch)
        self.assertEqual(quality["per_label_final"], {"good": 2, "bad": 1})
        self.assertEqual(quality["final_total"], 3)
        submit(self.store, by_key[("D", "Sara")], "bad")
        # One assignment still out: still no final for D.
        self.assertEqual(
            self.store.quality(batch)["per_label_final"], {"good": 2, "bad": 1}
        )
        submit(self.store, by_key[("D", "Omar")], "bad")
        quality = self.store.quality(batch)
        self.assertEqual(quality["per_label_final"], {"good": 2, "bad": 2})
        self.assertEqual(quality["final_total"], 4)

    def test_delta_cause_per_line(self) -> None:
        ids = [f"T{i:02d}" for i in range(1, 21)]
        batch = make_batch(self.store, "Delta6112", ids, recorded="2026-11-03")
        self.store.assign_batch(batch, [self.sara["id"], self.omar["id"]], 20)
        self.agree(
            batch, {i: ("good" if n <= 10 else "bad") for n, i in enumerate(ids, 1)}
        )
        exporters.make_delivery(self.store, batch, "csv", created_by="Lead")
        self.store.set_fiscal_start_month(1, "Lead", "Calendar year.")
        issued = self.store.issue_period(
            "month", "2026-11", "Lead", "2026-12-01", note="November issued."
        )
        assert issued is not None
        frozen_md = issued["report_md"]
        frozen_json = issued["report_json"]

        item = {i["external_id"]: i for i in self.store.list_items(batch)}["T02"]
        exporters.correct_final(
            self.store,
            item["id"],
            [{"label": "bad", "bbox": None, "coord": None}],
            "Client confirmed T02 is bad.",
            "Wrong final recorded.",
            "Lead",
        )
        make_batch(
            self.store,
            "Late6112",
            [f"L{i}" for i in range(1, 7)],
            recorded="2026-11-28",
        )
        view = self.store.period_view("month", "2026-11")
        lines = {line["measure"]: line for line in view["delta_lines"]}
        self.assertIn("imported", lines)
        imported = lines["imported"]
        self.assertEqual(
            (imported["then"], imported["now"], imported["delta"]), (20, 26, 6)
        )
        self.assertIn("Late6112", imported["cause"])
        self.assertIn("2026-11-28", imported["cause"])
        self.assertNotIn("T02", imported["cause"])
        bad = lines["final bad"]
        self.assertEqual((bad["then"], bad["now"], bad["delta"]), (10, 11, 1))
        self.assertIn("T02", bad["cause"])
        self.assertNotIn("Late6112", bad["cause"])
        for line in view["delta_lines"]:
            self.assertTrue(line["cause"].strip(), line)
        # The issued report keeps its frozen text byte for byte.
        reread = self.store.get_issued_period(issued["id"])
        assert reread is not None
        self.assertEqual(reread["report_md"], frozen_md)
        self.assertEqual(reread["report_json"], frozen_json)

    def test_old_issued_totals_without_ready_still_read(self) -> None:
        # Totals issued before the ready line: delivered already
        # included ready, so ready reads 0 and the frozen sum
        # 6 = 3 + 0 + 0 + 3 stands as issued.
        totals = snapshot_totals(
            json.dumps(
                {
                    "imported": 6,
                    "delivered": 3,
                    "excluded": 0,
                    "unlabeled": 3,
                    "final_total": 3,
                }
            )
        )
        self.assertEqual(totals["ready"], 0)
        self.assertEqual(
            totals["delivered"]
            + totals["ready"]
            + totals["excluded"]
            + totals["unlabeled"],
            totals["imported"],
        )


if __name__ == "__main__":
    unittest.main()
