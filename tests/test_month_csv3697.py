"""Month CSV export for the chosen period.

Hand-calculated first: batch =closed <batch>, 4 tasks, =Sara and
<Omar> double-label and agree positive on 2 (final), 1 excluded,
1 unlabeled. Imported 4 = delivered 0 (no delivery) + ready 2 + excluded 1
+ unlabeled 1;
finals 2 agreed; deliveries 0; send-backs 0 sent, 0 reworked,
0 still open. Each labeler worked 1 batch, submitted 2, and
matched the final 2/2 originally and currently, cancelled 0.
The CSV is header + total + 1 batch + 2 labelers = 5 lines, the
chosen period on every row, formula cells escaped. No period is
assumed: CSV without start/end is refused by name, a reversed
period too, and an empty period is header + a zero total row.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
PERIOD = "start=2000-01-01&end=2100-01-01"


class MonthCsvTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("=Sara")
        self.omar, _ = self.store.add_labeler("<Omar>")
        lines = ["id,text"] + [f"t-{i},message {i}" for i in range(4)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "=closed <batch>", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], 4)
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["external_id"] in ("t-0", "t-1"):
                    self.store.submit(assignment["id"], [{"label": "positive"}])
        items = self.store.list_items(batch_id)
        self.store.exclude_item(items[2]["id"], "duplicate", "QA lead")

    def tearDown(self) -> None:
        self.day.close()

    def test_month_csv_same_rows_as_screen_and_print(self) -> None:
        day = self.day
        month = self.store.month("2000-01-01", "2100-01-01")
        totals = month["totals"]
        self.assertEqual(
            (
                totals["imported"],
                totals["delivered"],
                totals["ready"],
                totals["excluded"],
                totals["unlabeled"],
                totals["final_total"],
                totals["delivery_versions"],
            ),
            (4, 0, 2, 1, 1, 2, 0),
        )
        status, page = day.get(f"/month?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("/month.csv?start=2000-01-01&amp;end=2100-01-01", page)
        status, sheet = day.get(f"/month/print?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("/month.csv?start=2000-01-01&amp;end=2100-01-01", sheet)
        status, raw = day.get(f"/month.csv?{PERIOD}")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 4)
        for row in rows:
            self.assertEqual((row["start"], row["end"]), ("2000-01-01", "2100-01-01"))
        total, batch = rows[0], rows[1]
        self.assertEqual(total["section"], "total")
        self.assertEqual(
            (
                total["imported"],
                total["delivered"],
                total["ready"],
                total["excluded"],
                total["unlabeled"],
                total["finals"],
                total["delivery_versions"],
                total["rework_sent_back"],
                total["rework_reworked"],
                total["rework_still_open"],
            ),
            ("4", "0", "2", "1", "1", "2", "0", "0", "0", "0"),
        )
        self.assertEqual(batch["section"], "batch")
        self.assertEqual(batch["name"], "'=closed <batch>")
        self.assertEqual(
            (
                batch["imported"],
                batch["delivered"],
                batch["ready"],
                batch["excluded"],
                batch["unlabeled"],
                batch["finals"],
            ),
            ("4", "0", "2", "1", "1", "2"),
        )
        people = {row["name"]: row for row in rows[2:]}
        self.assertEqual(set(people), {"'=Sara", "<Omar>"})
        for person in people.values():
            self.assertEqual(person["section"], "labeler")
            self.assertEqual(
                (
                    person["batches"],
                    person["submitted"],
                    person["match_final_original"],
                    person["match_final_current"],
                    person["cancelled"],
                ),
                ("1", "2", "2/2 = 1.0000", "2/2 = 1.0000", "0"),
            )

    def test_no_period_reversed_and_empty(self) -> None:
        day = self.day
        status, body = day.get("/month.csv")
        self.assertEqual(status, 400)
        self.assertIn("no period is assumed", body)
        status, body = day.get("/month.csv?start=2100-01-01&end=2000-01-01")
        self.assertEqual(status, 400)
        self.assertIn("before it starts", body)
        status, raw = day.get("/month.csv?start=1990-01-01&end=1990-01-31")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["section"], "total")
        self.assertEqual(
            (rows[0]["start"], rows[0]["end"], rows[0]["imported"]),
            ("1990-01-01", "1990-01-31", "0"),
        )


if __name__ == "__main__":
    unittest.main()
