"""Median finals per label for the chosen period.

Hand-calculated first: April 2027 finals positive 2, negative 1,
neutral 0 sort to 0/1/2, so the median finals per label is 1.00
beside imported 3 on the Periods screen, the printable periods
sheet, and the periods CSV period row
(median_period_finals_per_label). Even label counts 10/6/4/0 sort
to 0/4/6/10, median (4+6)/2 = 5.00. No label counts is undefined,
never 0; labels all at zero give a real 0.00. The median reads
the same per_label_final counts printed beside it; no typical
finals-per-label count is invented.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.import_csv import parse_csv
from labelward.pages.periods_types import median_period_finals_per_label
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class PeriodMedianFinalsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.sara, _ = self.store.add_labeler("Sara")
        self.omar, _ = self.store.add_labeler("Omar")
        lines = ["id,text"] + [f"t-{i},message {i}" for i in range(1, 4)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "Apr batch",
            "classification",
            LABELS,
            "csv",
            result,
            recorded_date="2027-04-10",
        )
        assert isinstance(batch_id, int)
        self.store.db.execute(
            "UPDATE batches SET created_at = ? WHERE id = ?",
            ("2027-04-10T09:00:00Z", batch_id),
        )
        self.store.db.commit()
        self.store.assign_batch(batch_id, [self.sara["id"], self.omar["id"]], 3)
        answers = {
            (self.sara["id"], "t-1"): "positive",
            (self.omar["id"], "t-1"): "positive",
            (self.sara["id"], "t-2"): "positive",
            (self.omar["id"], "t-2"): "positive",
            (self.sara["id"], "t-3"): "positive",
            (self.omar["id"], "t-3"): "negative",
        }
        for labeler in (self.sara, self.omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                self.store.submit(
                    assignment["id"],
                    [{"label": answers[(labeler["id"], assignment["external_id"])]}],
                )
        items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        self.store.adjudicate(
            items["t-3"]["id"], [{"label": "negative"}], "clear", "QA lead"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_helper_hand_values(self) -> None:
        self.assertEqual(
            median_period_finals_per_label(
                {"positive": 2, "negative": 1, "neutral": 0}
            ),
            Decimal("1"),
        )
        self.assertEqual(
            median_period_finals_per_label({"a": 10, "b": 6, "c": 4, "d": 0}),
            Decimal("5"),
        )
        self.assertIsNone(median_period_finals_per_label({}))
        self.assertEqual(median_period_finals_per_label({"a": 0, "b": 0}), Decimal("0"))

    def test_screen_print_csv_same_median(self) -> None:
        view = self.store.period_view("month", "2027-04")
        self.assertEqual(
            view["now"]["per_label_final"],
            {"positive": 2, "negative": 1, "neutral": 0},
        )
        status, page = self.day.get("/periods?level=month&period=2027-04")
        self.assertEqual(status, 200)
        self.assertIn("Median finals per label: 1.00", page)
        status, sheet = self.day.get("/periods/print?level=month&period=2027-04")
        self.assertEqual(status, 200)
        self.assertIn("Median finals per label: 1.00", sheet)
        status, raw = self.day.get("/periods.csv?level=month&period=2027-04")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        period_rows = [r for r in rows if r["section"] == "period"]
        self.assertEqual(len(period_rows), 1)
        self.assertEqual(period_rows[0]["median_period_finals_per_label"], "1.00")

    def test_empty_period_undefined_not_zero(self) -> None:
        status, page = self.day.get("/periods?level=month&period=2027-05")
        self.assertEqual(status, 200)
        self.assertIn("Median finals per label: undefined", page)
        status, raw = self.day.get("/periods.csv?level=month&period=2027-05")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        period_rows = [r for r in rows if r["section"] == "period"]
        self.assertEqual(len(period_rows), 1)
        self.assertEqual(period_rows[0]["median_period_finals_per_label"], "")
