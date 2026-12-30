"""Median finals per label in the batch summary.

Hand-calculated first: labels positive/negative/neutral/spam with
finals 6/3/1/0 sort to 0/1/3/6, so the median is (1 + 3) / 2 =
2.00 finals per label, beside 10 finals in total, on the batch
screen, the printable batch summary, and the summary CSV row
`median_finals_per_label`. Every label in the label set counts
once, including spam at a real 0. Odd counts 2/1/0 give median
1.00; no labels gives undefined, never 0; labels with no finals
give a real 0.00. Median definition: NIST/SEMATECH e-Handbook
1.3.5.1.
"""

import csv
import io
import unittest

from labelward.batch_summary_print import median_finals_per_label
from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral", "spam"]
FINALS = ["positive"] * 6 + ["negative"] * 3 + ["neutral"]


class MedianFinalsPerLabelTest(unittest.TestCase):
    def test_median_counts_every_label_in_set(self) -> None:
        median = median_finals_per_label(
            [("positive", 6), ("negative", 3), ("neutral", 1), ("spam", 0)]
        )
        self.assertIsNotNone(median)
        assert median is not None
        self.assertEqual(format(median, ".2f"), "2.00")
        odd = median_finals_per_label(
            [("positive", 2), ("negative", 1), ("neutral", 0)]
        )
        self.assertIsNotNone(odd)
        assert odd is not None
        self.assertEqual(format(odd, ".2f"), "1.00")
        self.assertIsNone(median_finals_per_label([]))
        zero = median_finals_per_label([("positive", 0), ("negative", 0)])
        self.assertIsNotNone(zero)
        assert zero is not None
        self.assertEqual(format(zero, ".2f"), "0.00")

    def test_screen_print_csv_agree_with_worked_example(self) -> None:
        day = HttpDay()
        try:
            for name in ("Lina4885", "Yara4885"):
                day.store.add_labeler(name)
            lines = ["id,text"] + [f"T{i},message {i}" for i in range(1, 11)]
            result = parse_csv("\n".join(lines) + "\n", LABELS)
            self.assertFalse(result["errors"])
            batch_id, _ = day.store.create_batch_from_import(
                "median-finals4885", "classification", LABELS, "csv", result
            )
            assert batch_id is not None
            labelers = {e["name"]: e["id"] for e in day.store.list_labelers()}
            outcome = day.store.assign_batch(
                batch_id, [labelers["Lina4885"], labelers["Yara4885"]], 10
            )
            self.assertEqual(outcome["created"], 20)
            for name in ("Lina4885", "Yara4885"):
                queue = {
                    a["external_id"]: a
                    for a in day.store.assignments_for_labeler(labelers[name])
                }
                self.assertEqual(len(queue), 10)
                for index, label in enumerate(FINALS, start=1):
                    status, _, loc = day.post_form(
                        f"/assignment/{queue[f'T{index}']['id']}/submit",
                        {"label": label},
                    )
                    self.assertEqual(status, 303, loc)
                    self.assertNotIn("err=", loc or "")
            status, page = day.get(f"/batch/{batch_id}")
            self.assertEqual(status, 200)
            self.assertIn("Median finals per label: 2.00", page)
            status, sheet = day.get(f"/batch/{batch_id}/summary-print")
            self.assertEqual(status, 200)
            self.assertIn("<td>Median finals per label</td><td>2.00</td>", sheet)
            status, raw, _ = day.request("GET", f"/batch/{batch_id}/summary-print.csv")
            self.assertEqual(status, 200)
            rows = list(csv.DictReader(io.StringIO(raw.decode())))
            median_rows = [
                row for row in rows if row["name"] == "median_finals_per_label"
            ]
            self.assertEqual(len(median_rows), 1)
            self.assertEqual(median_rows[0]["value"], "2.00")
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
