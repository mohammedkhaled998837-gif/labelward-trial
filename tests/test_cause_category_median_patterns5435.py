"""Median error patterns per named cause category.

Hand-calculated first: Sara's categorised error patterns are
three patterns under category A (6 errors), one pattern under B
(2 errors), and two patterns under C (2 errors); D is named but
not used yet. Per-category pattern counts are 3, 1, 2, and 0,
ordered 0, 1, 2, 3, so the median is (1 + 2) / 2 = 1.50
patterns per named category beside 4 categories and 6
categorised patterns. This is distinct from the median
categorised errors on the same register: error counts 6, 2, 2,
and 0 have median 2.00. Four Omar error patterns under a fifth
category E give pattern counts 3, 1, 2, 0, and 4, ordered
0, 1, 2, 3, 4, so the median is 2.00 beside 5 categories and
10 categorised patterns. No named category means undefined,
never 0; one unused named category is a real 0.00. No typical
category pattern count is imposed.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.cause_categories_print import median_category_patterns
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class CauseCategoryMedianPatternsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara5435")
        self.omar, _ = self.store.add_labeler("Omar5435")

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
                f"Median error patterns per named category: {expected}",
                page,
            )
            self.assertIn("middle per-category pattern count", page)
            self.assertIn("NIST/SEMATECH e-Handbook", page)
            self.assertIn("1.3.5.1", page)
            self.assertIn("no typical category pattern count", page)
        status, csv_text = self.day.get("/errors/categories.csv")
        self.assertEqual(status, 200)
        reader = csv.DictReader(io.StringIO(csv_text))
        self.assertEqual(
            reader.fieldnames,
            [
                "category",
                "name",
                "standing",
                "patterns",
                "errors",
                "named_by",
                "created_at",
                "median_category_errors",
                "median_category_patterns",
            ],
        )
        rows = list(reader)
        self.assertTrue(rows)
        self.assertEqual(
            [row["median_category_patterns"] for row in rows],
            [expected] * len(rows),
        )

    def test_median_category_patterns_screen_print_and_csv(self) -> None:
        self.add_batch(
            "median5435-a",
            [("neutral", "negative", "negative")] * 4
            + [
                ("neutral", "positive", "positive"),
                ("positive", "negative", "negative"),
            ]
            + [("positive", "neutral", "neutral")] * 2
            + [
                ("negative", "positive", "positive"),
                ("negative", "neutral", "neutral"),
            ],
        )
        categories = {
            name: self.store.add_cause_category(f"Category {name}5435", "QA lead")
            for name in "ABCD"
        }
        for chose, final, name in (
            ("neutral", "negative", "A"),
            ("neutral", "positive", "A"),
            ("positive", "negative", "A"),
            ("positive", "neutral", "B"),
            ("negative", "positive", "C"),
            ("negative", "neutral", "C"),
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
        self.assertEqual(result["total_errors"], 10)
        self.assertEqual(result["uncategorised"], 0)
        self.assertEqual(len(result["patterns"]), 6)
        self.assert_median_everywhere("1.50")
        status, sheet = self.day.get("/errors/categories/print")
        self.assertEqual(status, 200)
        self.assertIn("Categories 4", sheet)
        self.assertIn("Categorised errors 10", sheet)
        self.assertIn("Median categorised errors per named category: 2.00", sheet)

        self.add_batch(
            "median5435-b",
            [
                ("negative", "neutral", "negative"),
                ("positive", "neutral", "positive"),
                ("negative", "positive", "negative"),
                ("neutral", "positive", "neutral"),
            ],
        )
        category_e = self.store.add_cause_category("Category E5435", "QA lead")
        for chose, final in (
            ("neutral", "negative"),
            ("neutral", "positive"),
            ("positive", "negative"),
            ("positive", "neutral"),
        ):
            self.store.set_pattern_cause(
                self.omar["id"],
                chose,
                final,
                None,
                category_e["id"],
                "QA lead",
            )
        result = self.store.error_patterns()
        self.assertEqual(result["total_errors"], 14)
        self.assertEqual(result["uncategorised"], 0)
        self.assertEqual(len(result["patterns"]), 10)
        self.assert_median_everywhere("2.00")
        status, sheet = self.day.get("/errors/categories/print")
        self.assertEqual(status, 200)
        self.assertIn("Categories 5", sheet)

    def test_no_category_median_is_undefined(self) -> None:
        for path in ("/errors", "/errors/categories/print"):
            status, page = self.day.get(path)
            self.assertEqual(status, 200)
            self.assertIn(
                "Median error patterns per named category: undefined",
                page,
            )
        status, csv_text = self.day.get("/errors/categories.csv")
        self.assertEqual(status, 200)
        reader = csv.DictReader(io.StringIO(csv_text))
        self.assertEqual((reader.fieldnames or [])[-1], "median_category_patterns")
        self.assertEqual(list(reader), [])

    def test_unused_category_median_is_real_zero(self) -> None:
        self.store.add_cause_category("Unused5435", "QA lead")
        self.assert_median_everywhere("0.00")

    def test_median_category_patterns_unit(self) -> None:
        self.assertIsNone(median_category_patterns([]))
        self.assertEqual(median_category_patterns([5]), Fraction(5))
        self.assertEqual(median_category_patterns([2, 9, 4]), Fraction(4))
        self.assertEqual(median_category_patterns([3, 4]), Fraction(7, 2))
        self.assertEqual(median_category_patterns([7, 1, 7, 12]), Fraction(7))


if __name__ == "__main__":
    unittest.main()
