"""Median repeated-error pattern size beside the error totals.

Hand-calculated first: Sara and Omar double-label 7 tasks.
Four Sara neutral -> final negative errors make one pattern of 4,
two Sara positive -> final negative errors make one pattern of 2,
and one Omar neutral -> final positive error makes one pattern
of 1. Ordered pattern sizes are 1, 2, 4, so the median pattern
size is 2.00 errors per pattern beside 7 total errors. One more
Omar positive -> final neutral error adds a pattern of 1; ordered
sizes 1, 1, 2, 4 give the even median (1 + 2) / 2 = 1.50.
No error pattern means undefined, never 0, and no typical
pattern size is imposed.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class ErrorsMedianPatternTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara4848")
        self.omar, _ = self.store.add_labeler("Omar4848")

    def tearDown(self) -> None:
        self.day.close()

    def add_batch(self, name: str, specs: list[tuple[str, str, str]]) -> None:
        lines = ["id,text"] + [
            f"{name}-{index},message {index}" for index in range(len(specs))
        ]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(
            batch_id, [self.sara["id"], self.omar["id"]], len(specs)
        )
        by_external = {f"{name}-{index}": spec for index, spec in enumerate(specs)}
        for labeler, position in ((self.sara, 0), (self.omar, 1)):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                spec = by_external.get(assignment["external_id"])
                if spec is not None:
                    self.store.submit(assignment["id"], [{"label": spec[position]}])
        items = {item["external_id"]: item for item in self.store.list_items(batch_id)}
        for index, spec in enumerate(specs):
            self.store.adjudicate(
                items[f"{name}-{index}"]["id"],
                [{"label": spec[2]}],
                "hand example",
                "QA lead",
            )

    def assert_median_everywhere(self, expected: str) -> None:
        for path in ("/errors", "/errors/print"):
            status, page = self.day.get(path)
            self.assertEqual(status, 200)
            self.assertIn(f"Median pattern size: {expected}", page)
            self.assertIn("middle pattern count", page)
            self.assertIn("NIST/SEMATECH e-Handbook", page)
            self.assertIn("1.3.5.1", page)
            self.assertIn("no typical pattern size", page)
        status, csv_text = self.day.get("/errors.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(csv_text)))
        self.assertTrue(rows)
        self.assertEqual(
            [row["median_pattern_errors"] for row in rows],
            [expected] * len(rows),
        )

    def test_median_pattern_size_screen_print_and_csv(self) -> None:
        self.add_batch(
            "median4848-a",
            [("neutral", "negative", "negative")] * 4
            + [("positive", "negative", "negative")] * 2
            + [("positive", "neutral", "positive")],
        )
        result = self.store.error_patterns()
        self.assertEqual(result["total_errors"], 7)
        self.assertEqual(
            sorted(pattern["count"] for pattern in result["patterns"]),
            [1, 2, 4],
        )
        self.assert_median_everywhere("2.00")

        self.add_batch("median4848-b", [("neutral", "positive", "neutral")])
        result = self.store.error_patterns()
        self.assertEqual(result["total_errors"], 8)
        self.assertEqual(
            sorted(pattern["count"] for pattern in result["patterns"]),
            [1, 1, 2, 4],
        )
        self.assert_median_everywhere("1.50")

    def test_no_pattern_median_is_undefined(self) -> None:
        day = HttpDay()
        try:
            for path in ("/errors", "/errors/print"):
                status, page = day.get(path)
                self.assertEqual(status, 200)
                self.assertIn("Median pattern size: undefined", page)
            status, csv_text = day.get("/errors.csv")
            self.assertEqual(status, 200)
            reader = csv.DictReader(io.StringIO(csv_text))
            self.assertIn("median_pattern_errors", reader.fieldnames or [])
            self.assertEqual(list(reader), [])
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
