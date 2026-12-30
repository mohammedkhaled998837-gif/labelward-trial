"""Printable batch summary, hand-calculated first.

Batch =summary-print, labels positive/negative/=neutral, tasks
T1..T4, labelers Lina/Yara, overlap 2. The overlap subset spreads
to T1 and T3; assignment by least load gives Lina T1/T2/T3 and
Yara T1/T3/T4 (3 each).
Answers: Lina T1 positive, T2 negative, T3 positive; Yara T1
positive, T3 negative, T4 =neutral. T3 is adjudicated positive;
T2's single label is accepted; T4's single label is not.
Finals: 3 of 4 = 75.0% (agreed 1, adjudicated 1, single-labeled
1); final labels positive 2, negative 1, =neutral 0; 1 task has
no final. Agreement: 1 agreed of 2 compared = 50.0%.
Per labeler: assigned 3, submitted 3, pending 0, rework 0,
cancelled 0. Open rework 0; no delivery, no instructions, no
quality bar, no project, not archived.
CSV: same numbers, formula cells escaped ('=summary-print,
'=neutral). A one-task unassigned batch: finals 0 of 1 = 0.0%,
agreement undefined, never 0. Unknown batch: 404 page and CSV.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "=neutral"]
ANSWERS = {
    "Lina": {"T1": "positive", "T2": "negative", "T3": "positive"},
    "Yara": {"T1": "positive", "T3": "negative", "T4": "=neutral"},
}


class BatchSummaryPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        for name in ANSWERS:
            self.store.add_labeler(name)
        result = parse_csv("id,text\nT1,one\nT2,two\nT3,three\nT4,four\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "=summary-print", "classification", LABELS, "csv", result
        )
        assert batch_id is not None
        self.batch_id = batch_id
        self.labelers = {e["name"]: e["id"] for e in self.store.list_labelers()}
        outcome = self.store.assign_batch(
            self.batch_id, [self.labelers[name] for name in ANSWERS], 2
        )
        self.assertEqual(outcome["created"], 6)
        self.assertEqual(outcome["overlap_items"], ["T1", "T3"])
        for name, by_ext in ANSWERS.items():
            queue = {
                a["external_id"]: a
                for a in self.store.assignments_for_labeler(self.labelers[name])
            }
            self.assertEqual(sorted(queue), sorted(by_ext))
            for ext, label in by_ext.items():
                status, _, loc = self.day.post_form(
                    f"/assignment/{queue[ext]['id']}/submit", {"label": label}
                )
                self.assertEqual(status, 303, loc)
                self.assertNotIn("err=", loc or "")
        items = {i["external_id"]: i for i in self.store.list_items(self.batch_id)}
        status, _, loc = self.day.post_form(
            f"/item/{items['T3']['id']}/adjudicate",
            {
                "final_label": "positive",
                "reason": "Text is positive.",
                "adjudicator": "QA lead",
            },
        )
        self.assertEqual(status, 303, loc)
        status, _, loc = self.day.post_form(
            f"/item/{items['T2']['id']}/accept-single",
            {"accepted_by": "QA lead", "reason": "Single accepted."},
        )
        self.assertEqual(status, 303, loc)

    def tearDown(self) -> None:
        self.day.close()

    def test_print_page_matches_worked_example(self) -> None:
        status, batch_page = self.day.get(f"/batch/{self.batch_id}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.batch_id}/summary-print", batch_page)
        status, page = self.day.get(f"/batch/{self.batch_id}/summary-print")
        self.assertEqual(status, 200)
        self.assertIn("Batch summary: =summary-print", page)
        self.assertIn("<td>Tasks</td><td>4</td>", page)
        self.assertIn("<td>Final labels</td><td>3 of 4 (75.0%)</td>", page)
        self.assertIn("agreed 1, adjudicated 1, single-labeled 1", page)
        self.assertIn(
            "<td>Tasks with no final</td><td>1 (single label not accepted: 1)</td>",
            page,
        )
        self.assertIn("1 agreed of 2 compared (50.0%)", page)
        self.assertIn("<td>Open rework</td><td>0</td>", page)
        self.assertIn("<td>positive</td><td>2</td>", page)
        self.assertIn("<td>negative</td><td>1</td>", page)
        self.assertIn("<td>=neutral</td><td>0</td>", page)
        self.assertIn("<tr><td>Lina</td><td>3</td><td>3</td><td>0</td>", page)
        self.assertIn("<tr><td>Yara</td><td>3</td><td>3</td><td>0</td>", page)
        self.assertIn("Overlap chosen</td><td>2</td>", page)
        self.assertIn("Not archived", page)
        self.assertIn("No delivery yet", page)
        self.assertIn("No instructions recorded", page)
        self.assertIn("none set", page)
        self.assertNotIn("<form", page)
        self.assertNotIn("<input", page)
        self.assertNotIn("<button", page)
        self.assertIn("@media print", page)
        self.assertIn("Prepared by / date", page)

    def test_csv_matches_page_and_escapes_formulas(self) -> None:
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/summary-print.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(rows[0], ["section", "batch", "name", "value", "detail"])
        self.assertTrue(all(row[1] == "'=summary-print" for row in rows[1:]))
        summary = {row[2]: row for row in rows if row[0] == "summary"}
        self.assertEqual(summary["tasks"][3], "4")
        self.assertEqual(summary["final_labels"][3], "3")
        self.assertIn("75.0%", summary["final_labels"][4])
        self.assertIn("agreed 1", summary["final_labels"][4])
        self.assertEqual(summary["agreement"][3], "1/2")
        self.assertIn("50.0%", summary["agreement"][4])
        self.assertEqual(summary["open_rework"][3], "0")
        labels = {row[2]: row for row in rows if row[0] == "label"}
        self.assertEqual(labels["positive"][3], "2")
        self.assertEqual(labels["negative"][3], "1")
        self.assertEqual(labels["'=neutral"][3], "0")
        labelers = {row[2]: row for row in rows if row[0] == "labeler"}
        self.assertIn("assigned 3", labelers["Lina"][4])
        self.assertIn("submitted 3", labelers["Yara"][4])
        self.assertIn("pending 0", labelers["Lina"][4])

    def test_unassigned_and_unknown(self) -> None:
        result = parse_csv("id,text\nR1,real one\n", ["positive", "negative"])
        empty_id, _ = self.store.create_batch_from_import(
            "fresh-batch", "classification", ["positive", "negative"], "csv", result
        )
        assert empty_id is not None
        status, page = self.day.get(f"/batch/{empty_id}/summary-print")
        self.assertEqual(status, 200)
        self.assertIn("<td>Final labels</td><td>0 of 1 (0.0%)</td>", page)
        self.assertIn("undefined (nothing compared yet)", page)
        self.assertIn("not chosen yet", page)
        self.assertIn("No assignments yet", page)
        status, _ = self.day.get("/batch/999999/summary-print")
        self.assertEqual(status, 404)
        status, _raw, _ = self.day.request("GET", "/batch/999999/summary-print.csv")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
