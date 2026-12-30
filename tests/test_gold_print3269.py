"""Printable gold report, hand-calculated first.

Labels positive / negative / =neutral / mixed; batch =gold-print;
labelers Lina, Yara, Omar. Gold P1, P2 expected positive; N1
negative; U1 =neutral; all assigned to all 3.
Answers: Lina P1/P2/N1/U1 all right; Yara P1 right, N1 positive,
U1 positive; Omar P1 negative, N1 right. U1 then withdrawn, so
its answers leave every count.
Summary: active 3, withdrawn 1, assigned 9, answered 7, correct
5, overall 71.4%; labels covered 2/4 = 50.0%, uncovered
=neutral and mixed.
Labelers (assigned 3 each): Lina 3/3 = 100.0%, Omar 1/2 = 50.0%,
Yara 1/2 = 50.0%.
Tasks hardest first: N1 2/3 = 66.7% (wrong positive x1), P1 2/3
= 66.7% (wrong negative x1), P2 1/1 = 100.0%.
Coverage gaps first: =neutral uncovered (active 0, withdrawn 1,
share 0.0%, rate undefined), mixed uncovered, negative share
33.3% rate 66.7%, positive share 66.7% rate 75.0%.
CSV: header + 11 rows (summary + 3 labeler + 3 task + 4 label),
formula cells escaped, undefined rate blank.
Restore U1: active 4, withdrawn 0, answered 9, correct 6,
overall 66.7%, covered 3/4, uncovered mixed only.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "=neutral", "mixed"]
LABELERS = ("Lina", "Yara", "Omar")
GOLD_CSV = (
    b"external_id,text,expected_label\n"
    b"P1,gold p1,positive\n"
    b"P2,gold p2,positive\n"
    b"N1,gold n1,negative\n"
    b"U1,gold u1,=neutral\n"
)
ANSWERS = {
    "Lina": {"P1": "positive", "P2": "positive", "N1": "negative", "U1": "=neutral"},
    "Yara": {"P1": "positive", "N1": "positive", "U1": "positive"},
    "Omar": {"P1": "negative", "N1": "negative"},
}


class GoldPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        for name in LABELERS:
            self.store.add_labeler(name)
        result = parse_csv("id,text\nR1,real one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "=gold-print", "classification", LABELS, "csv", result
        )
        assert batch_id is not None
        self.batch_id = batch_id
        self.labelers = {e["name"]: e["id"] for e in self.store.list_labelers()}
        added = self.store.import_gold_csv(self.batch_id, GOLD_CSV, "QA lead")
        self.assertEqual(added["added"], 4)
        created = self.store.assign_gold(
            self.batch_id, [self.labelers[name] for name in LABELERS], "QA lead"
        )
        self.assertEqual(created, 12)
        for name, by_ext in ANSWERS.items():
            queue = {
                a["external_id"]: a
                for a in self.store.assignments_for_labeler(self.labelers[name])
            }
            for ext, label in by_ext.items():
                status, _, loc = self.day.post_form(
                    f"/assignment/{queue[ext]['id']}/submit", {"label": label}
                )
                self.assertEqual(status, 303, loc)
                self.assertNotIn("err=", loc or "")
        self.u1_item = next(
            g["item_id"]
            for g in self.store.list_gold(self.batch_id)
            if g["external_id"] == "U1"
        )
        self.store.set_gold_status(
            self.batch_id, self.u1_item, "withdrawn", "QA lead", "answer disputed"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_print_page_hand_calc_no_controls(self) -> None:
        status, gold_page = self.day.get(f"/batch/{self.batch_id}/gold")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.batch_id}/gold-print", gold_page)
        status, page = self.day.get(f"/batch/{self.batch_id}/gold-print")
        self.assertEqual(status, 200)
        # Summary.
        self.assertIn("=gold-print", page)
        self.assertIn("Active gold tasks</td><td>3</td>", page)
        self.assertIn("Withdrawn gold tasks</td><td>1</td>", page)
        self.assertIn("5 correct of 7 answered", page)
        self.assertIn("71.4%", page)
        self.assertIn("2 of 4 (50.0%)", page)
        self.assertIn("=neutral, mixed", page)
        # Labelers.
        self.assertIn("<td>Lina</td><td>3</td><td>3</td><td>3/3</td>", page)
        self.assertIn("100.0%", page)
        self.assertIn("<td>Omar</td><td>3</td><td>2</td><td>1/2</td>", page)
        self.assertIn("<td>Yara</td><td>3</td><td>2</td><td>1/2</td>", page)
        self.assertIn("50.0%", page)
        # Tasks hardest first: N1 before P1 before P2.
        self.assertLess(page.index("<td>N1</td>"), page.index("<td>P1</td>"))
        self.assertLess(page.index("<td>P1</td>"), page.index("<td>P2</td>"))
        self.assertIn("66.7%", page)
        self.assertIn("positive ×1", page)
        self.assertIn("negative ×1", page)
        # Coverage gaps first, undefined never 0.
        coverage_section = page.split("Gold coverage per label", 1)[1]
        self.assertLess(
            coverage_section.index("<td>=neutral</td>"),
            coverage_section.index("<td>mixed</td>"),
        )
        self.assertLess(
            coverage_section.index("<td>mixed</td>"),
            coverage_section.index("<td>negative</td>"),
        )
        self.assertIn("uncovered", page)
        self.assertIn("undefined (nothing answered yet)", page)
        self.assertIn("75.0%", page)
        # Clean print page: no controls or navigation, print CSS,
        # signature lines, no-print links only.
        for banned in ("<form", "<input", "<button", "<select", "<nav"):
            self.assertNotIn(banned, page)
        self.assertIn("@media print", page)
        self.assertIn("no-print", page)
        self.assertIn("Prepared by / date", page)
        self.assertIn("Reviewed by / date", page)
        self.assertIn(f"/batch/{self.batch_id}/gold-print.csv", page)

    def test_combined_csv_same_numbers_escaped(self) -> None:
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/gold-print.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(
            rows[0],
            [
                "section",
                "batch",
                "name",
                "detail",
                "assigned",
                "answered",
                "correct",
                "wrong",
                "rate_percent",
                "median_labeler_score_percent",
            ],
        )
        self.assertEqual(len(rows), 12)
        self.assertTrue(all(row[1] == "'=gold-print" for row in rows[1:]))
        summary = rows[1]
        self.assertEqual(summary[0], "summary")
        self.assertEqual(summary[4:9], ["9", "7", "5", "2", "71.4"])
        self.assertIn("active 3", summary[3])
        self.assertIn("withdrawn 1", summary[3])
        self.assertIn("labels covered 2 of 4", summary[3])
        labelers = {row[2]: row for row in rows if row[0] == "labeler"}
        self.assertEqual(labelers["Lina"][4:9], ["3", "3", "3", "0", "100.0"])
        self.assertEqual(labelers["Omar"][4:9], ["3", "2", "1", "1", "50.0"])
        self.assertEqual(labelers["Yara"][4:9], ["3", "2", "1", "1", "50.0"])
        tasks = [row for row in rows if row[0] == "task"]
        self.assertEqual([row[2] for row in tasks], ["N1", "P1", "P2"])
        self.assertEqual(tasks[0][4:9], ["3", "3", "2", "1", "66.7"])
        self.assertIn("expected negative", tasks[0][3])
        self.assertIn("positive=1", tasks[0][3])
        labels = {row[2]: row for row in rows if row[0] == "label"}
        self.assertIn("'=neutral", labels)
        neutral = labels["'=neutral"]
        self.assertIn("uncovered", neutral[3])
        self.assertIn("active 0", neutral[3])
        self.assertIn("withdrawn 1", neutral[3])
        self.assertEqual(neutral[8], "")
        self.assertEqual(labels["positive"][8], "75.0")

    def test_restore_moves_print_and_empty_and_unknown(self) -> None:
        self.store.set_gold_status(
            self.batch_id, self.u1_item, "active", "QA lead", "answer settled"
        )
        status, page = self.day.get(f"/batch/{self.batch_id}/gold-print")
        self.assertEqual(status, 200)
        self.assertIn("Active gold tasks</td><td>4</td>", page)
        self.assertIn("Withdrawn gold tasks</td><td>0</td>", page)
        self.assertIn("6 correct of 9 answered", page)
        self.assertIn("66.7%", page)
        self.assertIn("3 of 4 (75.0%)", page)
        self.assertIn("Uncovered labels</td><td>mixed</td>", page)
        # Empty batch: prints honestly, nothing invented.
        result = parse_csv("id,text\nR1,real one\n", ["positive", "negative"])
        empty_id, _ = self.store.create_batch_from_import(
            "empty-gold", "classification", ["positive", "negative"], "csv", result
        )
        assert empty_id is not None
        status, page = self.day.get(f"/batch/{empty_id}/gold-print")
        self.assertEqual(status, 200)
        self.assertIn("No gold tasks yet", page)
        self.assertIn("0 of 2 (0.0%)", page)
        self.assertIn("undefined (nothing answered yet)", page)
        status, raw, _ = self.day.request("GET", f"/batch/{empty_id}/gold-print.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[1][4:9], ["0", "0", "0", "0", ""])
        # Unknown batch.
        status, _ = self.day.get("/batch/999999/gold-print")
        self.assertEqual(status, 404)
        status, raw, _ = self.day.request("GET", "/batch/999999/gold-print.csv")
        self.assertEqual(status, 400)
        self.assertIn("batch 999999 not found", raw.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
