"""Printable month pooled-agreement sheet and CSV.

Hand-calculated first: two classification batches sharing one label
set (positive/negative), two tasks each, every task double-labeled
by "=Sara <3803>" and Omar3803. Batch one: both positive, then
Sara positive / Omar negative. Batch two: both negative, then Sara
negative / Omar positive. Pooled over the period, original and
current answers alike (no rework): double-labeled finished by both
4, raw agreement 2/4 = 0.5000, the one pair agreed 2 of 4 compared
with confusion positive vs negative x1 and negative vs positive x1,
Cohen's kappa 0.0000 (both marginals split 2/2, so expected
agreement equals observed), Krippendorff's alpha (nominal) 0.1250.
Markup escaped on the sheet, CSV formula cells escaped, period
dates on every CSV row. An empty period names Pairs 0 with the
undefined measures and header + 2 CSV rows (original and current),
and no chosen period is refused by name. Both read the same
store.month pooled rows as the Month screen pooled section; the
printable month sheet carries the pooled block inside the whole
month, not as its own sheet or CSV.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
PERIOD = "start=2000-01-01&end=2100-01-01"
SARA = "=Sara <3803>"
OMAR = "Omar3803"


class MonthPooledPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler(SARA)
        omar, _ = self.store.add_labeler(OMAR)
        self.labelers = {SARA: sara["id"], OMAR: omar["id"]}
        first = self.import_batch("Pooled one", 2)
        second = self.import_batch("Pooled two", 2)
        for batch_id in (first, second):
            self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 2)
        self.submit(first, "1", SARA, "positive")
        self.submit(first, "1", OMAR, "positive")
        self.submit(first, "2", SARA, "positive")
        self.submit(first, "2", OMAR, "negative")
        self.submit(second, "1", SARA, "negative")
        self.submit(second, "1", OMAR, "negative")
        self.submit(second, "2", SARA, "negative")
        self.submit(second, "2", OMAR, "positive")

    def tearDown(self) -> None:
        self.day.close()

    def import_batch(self, name: str, tasks: int) -> int:
        text = "id,text\n" + "".join(f"{n},task {n}\n" for n in range(1, tasks + 1))
        result = parse_csv(text, LABELS)
        self.assertEqual(result["errors"], [])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        self.assertIsNotNone(batch_id)
        return int(batch_id)

    def submit(self, batch_id: int, external_id: str, name: str, label: str) -> None:
        for assignment in self.store.assignments_for_labeler(self.labelers[name]):
            if (
                assignment["batch_id"] == batch_id
                and assignment["external_id"] == external_id
            ):
                self.store.submit(
                    assignment["id"],
                    [{"label": label, "bbox": None, "coord": None}],
                )
                return
        raise AssertionError(f"no assignment {batch_id} {external_id} {name}")

    def test_printable_month_pooled_same_rows_as_screen(self) -> None:
        day = self.day
        status, page = day.get(f"/month?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Pooled agreement — original answers", page)
        self.assertIn("2/4 = 0.5000", page)
        self.assertIn("/month/pooled/print", page)
        self.assertIn("/month/pooled.csv", page)

        status, sheet = day.get(f"/month/pooled/print?{PERIOD}")
        self.assertEqual(status, 200)
        self.assertIn("Printable month pooled agreement", sheet)
        for text in (
            "Pairs 1",
            "Pooled agreement — original answers",
            "Pooled agreement — current answers",
            "Double-labeled tasks finished by both: 4",
            "2/4 = 0.5000",
            "0.1250",
            "0.0000",
            "=Sara &lt;3803&gt;",
            "Omar3803",
            "positive vs negative x1",
            "negative vs positive x1",
        ):
            self.assertIn(text, sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, raw = day.get(f"/month/pooled.csv?{PERIOD}")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 3)
        header = rows[0]
        by_answers = {row[header.index("answers")]: row for row in rows[1:]}
        self.assertEqual(set(by_answers), {"original", "current"})
        for row in by_answers.values():
            self.assertEqual(row[header.index("start")], "2000-01-01")
            self.assertEqual(row[header.index("end")], "2100-01-01")
            self.assertEqual(row[header.index("double_finished")], "4")
            self.assertEqual(row[header.index("raw_agreed")], "2")
            self.assertEqual(row[header.index("raw_compared")], "4")
            self.assertEqual(row[header.index("alpha")], "0.1250")
            self.assertEqual(row[header.index("labeler_a")], "'=Sara <3803>")
            self.assertEqual(row[header.index("labeler_b")], "Omar3803")
            self.assertEqual(row[header.index("agreed")], "2")
            self.assertEqual(row[header.index("compared")], "4")
            self.assertEqual(row[header.index("kappa")], "0.0000")
            self.assertIn("positive vs negative x1", row[header.index("confusion")])
            self.assertIn("negative vs positive x1", row[header.index("confusion")])

    def test_empty_named_and_no_period_refused(self) -> None:
        day = self.day
        empty = "start=1990-01-01&end=1990-12-31"
        status, sheet = day.get(f"/month/pooled/print?{empty}")
        self.assertEqual(status, 200)
        self.assertIn("Pairs 0", sheet)
        self.assertIn("undefined", sheet)
        status, raw = day.get(f"/month/pooled.csv?{empty}")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 3)
        for path in ("/month/pooled/print", "/month/pooled.csv"):
            status, body = day.get(path)
            self.assertEqual(status, 400, path)
            self.assertIn("no period is assumed", body)


if __name__ == "__main__":
    unittest.main()
