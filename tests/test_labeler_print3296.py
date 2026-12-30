"""Printable labeler report, hand-calculated first.

Labeler =Mona; batch =alpha 4 tasks all hers, batch beta 2 tasks
all hers; she submits 3 in alpha and 1 in beta.
Total 6, submitted 4, pending 2, open 2, submitted share 66.7%.
alpha: assigned 4, submitted 3, pending 1, share 75.0%.
beta: assigned 2, submitted 1, pending 1, share 50.0%.
Empty labeler Nadia: total 0, share undefined, never 0.
CSV: header + summary + 2 batch rows; '=Mona and '=alpha escaped.
After Mona is recorded as left, the printed page says left with
the reason and the counts do not move. Unknown id: 404 page+CSV.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class LabelerPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.store.add_labeler("=Mona", joined_date="2026-01-01")
        self.store.add_labeler("Nadia")
        self.labelers = {e["name"]: e["id"] for e in self.store.list_labelers()}
        self.mona = self.labelers["=Mona"]
        for name, count, submit in (("=alpha", 4, 3), ("beta", 2, 1)):
            rows = "".join(f"{name[0]}{i},task {i}\n" for i in range(count))
            result = parse_csv("id,text\n" + rows, LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = self.store.create_batch_from_import(
                name, "classification", LABELS, "csv", result
            )
            assert batch_id is not None
            self.store.assign_batch(batch_id, [self.mona], 0)
            queue = [
                a
                for a in self.store.assignments_for_labeler(self.mona)
                if a["batch_id"] == batch_id
            ]
            self.assertEqual(len(queue), count)
            for assignment in queue[:submit]:
                status, _, loc = self.day.post_form(
                    f"/assignment/{assignment['id']}/submit",
                    {"label": "positive"},
                )
                self.assertEqual(status, 303, loc)
                self.assertNotIn("err=", loc or "")

    def tearDown(self) -> None:
        self.day.close()

    def test_print_page_and_csv_match_hand_calc(self) -> None:
        status, queue_page = self.day.get(f"/labeler/{self.mona}")
        self.assertEqual(status, 200)
        self.assertIn(f"/labeler/{self.mona}/print", queue_page)
        status, page = self.day.get(f"/labeler/{self.mona}/print")
        self.assertEqual(status, 200)
        self.assertIn("Labeler report: =Mona", page)
        self.assertIn("<td>Assignments</td><td>6</td>", page)
        self.assertIn("<td>Submitted</td><td>4</td>", page)
        self.assertIn("<td>Pending</td><td>2</td>", page)
        self.assertIn("<td>Open (pending + rework)</td><td>2</td>", page)
        self.assertIn("66.7%", page)
        self.assertIn("<td>=alpha</td><td>4</td><td>3</td><td>1</td>", page)
        self.assertIn("75.0%", page)
        self.assertIn("<td>beta</td><td>2</td><td>1</td><td>1</td>", page)
        self.assertIn("50.0%", page)
        for tag in ("<form", "<input", "<button", "<select", "<nav"):
            self.assertNotIn(tag, page)
        status, raw, _ = self.day.request("GET", f"/labeler/{self.mona}/print.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(len(rows), 4)  # header + summary + 2 batches
        self.assertEqual(rows[1][0], "summary")
        self.assertEqual(rows[1][1], "'=Mona")
        self.assertEqual(rows[1][3:7], ["6", "4", "2", "0"])
        self.assertEqual(rows[1][8], "66.7")
        by_batch = {row[2]: row for row in rows[2:]}
        self.assertEqual(by_batch["'=alpha"][3:7], ["4", "3", "1", "0"])
        self.assertEqual(by_batch["'=alpha"][8], "75.0")
        self.assertEqual(by_batch["beta"][3:7], ["2", "1", "1", "0"])
        self.assertEqual(by_batch["beta"][8], "50.0")

    def test_empty_left_and_unknown(self) -> None:
        nadia = self.labelers["Nadia"]
        status, page = self.day.get(f"/labeler/{nadia}/print")
        self.assertEqual(status, 200)
        self.assertIn("undefined", page)
        self.assertIn("<td>Assignments</td><td>0</td>", page)
        status, raw, _ = self.day.request("GET", f"/labeler/{nadia}/print.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][8], "")
        self.store.mark_labeler_left(self.mona, "moved away", "QA lead", "2027-01-15")
        status, page = self.day.get(f"/labeler/{self.mona}/print")
        self.assertEqual(status, 200)
        self.assertIn("left", page)
        self.assertIn("moved away", page)
        self.assertIn("<td>Assignments</td><td>6</td>", page)
        self.assertIn("66.7%", page)
        status, _ = self.day.get("/labeler/999999/print")
        self.assertEqual(status, 404)
        status, _, _ = self.day.request("GET", "/labeler/999999/print.csv")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
