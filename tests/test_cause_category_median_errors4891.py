"""Median categorised errors per named cause category.

Hand-calculated first: Sara and Omar double-label 7 tasks, and
Sara's answers differ from every adjudicated final. Four
neutral -> negative errors are recorded under category A, two
neutral -> positive errors under B, and one positive -> negative
error under C; D is named but not used yet. Per-category counts
are 4, 2, 1, and 0, ordered 0, 1, 2, 4, so the median is
(1 + 2) / 2 = 1.50 errors per named category beside 7
categorised errors. Three more positive -> neutral errors under
a fifth category E give counts 4, 2, 1, 0, and 3, ordered
0, 1, 2, 3, 4, so the median is 2.00. No named category means
undefined, never 0; one unused named category is a real 0.00.
No typical category size is imposed.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class CauseCategoryMedianErrorsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara4891")
        self.omar, _ = self.store.add_labeler("Omar4891")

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
        for path in ("/errors", "/errors/categories/print"):
            status, page = self.day.get(path)
            self.assertEqual(status, 200)
            self.assertIn(
                f"Median categorised errors per named category: {expected}",
                page,
            )
            self.assertIn("middle per-category count", page)
            self.assertIn("NIST/SEMATECH e-Handbook", page)
            self.assertIn("1.3.5.1", page)
            self.assertIn("no typical category size", page)
        status, csv_text = self.day.get("/errors/categories.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(csv_text)))
        self.assertTrue(rows)
        self.assertEqual(
            [row["median_category_errors"] for row in rows],
            [expected] * len(rows),
        )

    def test_median_category_errors_screen_print_and_csv(self) -> None:
        self.add_batch(
            "median4891-a",
            [("neutral", "negative", "negative")] * 4
            + [("neutral", "positive", "positive")] * 2
            + [("positive", "negative", "negative")],
        )
        categories = {
            name: self.store.add_cause_category(f"Category {name}4891", "QA lead")
            for name in "ABCD"
        }
        for chose, final, name in (
            ("neutral", "negative", "A"),
            ("neutral", "positive", "B"),
            ("positive", "negative", "C"),
        ):
            self.store.set_pattern_cause(
                self.sara["id"],
                chose,
                final,
                None,
                categories[name]["id"],
                "QA lead",
            )
        result = self.store.error_patterns()
        self.assertEqual(result["total_errors"], 7)
        self.assertEqual(result["uncategorised"], 0)
        self.assert_median_everywhere("1.50")

        self.add_batch(
            "median4891-b",
            [("positive", "neutral", "neutral")] * 3,
        )
        category_e = self.store.add_cause_category("Category E4891", "QA lead")
        self.store.set_pattern_cause(
            self.sara["id"],
            "positive",
            "neutral",
            None,
            category_e["id"],
            "QA lead",
        )
        result = self.store.error_patterns()
        self.assertEqual(result["total_errors"], 10)
        self.assertEqual(result["uncategorised"], 0)
        self.assert_median_everywhere("2.00")

    def test_no_category_median_is_undefined(self) -> None:
        for path in ("/errors", "/errors/categories/print"):
            status, page = self.day.get(path)
            self.assertEqual(status, 200)
            self.assertIn(
                "Median categorised errors per named category: undefined",
                page,
            )
        status, csv_text = self.day.get("/errors/categories.csv")
        self.assertEqual(status, 200)
        reader = csv.DictReader(io.StringIO(csv_text))
        self.assertIn("median_category_errors", reader.fieldnames or [])
        self.assertEqual(list(reader), [])

    def test_unused_category_median_is_real_zero(self) -> None:
        self.store.add_cause_category("Unused4891", "QA lead")
        self.assert_median_everywhere("0.00")


if __name__ == "__main__":
    unittest.main()
