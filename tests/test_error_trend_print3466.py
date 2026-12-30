"""Printable error-cause trend sheet (sheet 3466).

Hand-calculated first: Mona/Piotr, labels cat/dog/bird, 5 tasks.
A1 Mona cat / Piotr dog, final dog 2027-02-01 (Mon, 2027-W05):
Mona error, cause "=markup <b>cause</b>" (pattern cat->dog).
A2 Mona cat / Piotr bird, final bird 2027-02-03 (W05): Mona error,
cause "rushed" (cat->bird). A3 Mona dog / Piotr cat, final cat
2027-02-08 (W06): Mona error, no cause recorded, uncategorised.
A4 both bird, agreed. A5 disagreement left unadjudicated.
Trend: W05 total 2 (markup 1, rushed 1, uncategorised 0);
W06 total 1 (uncategorised 1). Total errors 3, uncategorised 1,
not dated 0; cause totals 1 each.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["cat", "dog", "bird"]
TASKS = {
    "A1": ("cat", "dog", "dog", "2027-02-01"),
    "A2": ("cat", "bird", "bird", "2027-02-03"),
    "A3": ("dog", "cat", "cat", "2027-02-08"),
    "A4": ("bird", "bird", None, None),
    "A5": ("cat", "dog", None, None),
}
MARKUP = "=markup <b>cause</b>"


class ErrorTrendPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        mona, _ = self.store.add_labeler("Mona")
        piotr, _ = self.store.add_labeler("Piotr")
        lines = ["id,text"] + [f"{ext},message {ext}" for ext in TASKS]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "trend-print-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [mona["id"], piotr["id"]], 5)
        by_key = {}
        for labeler in (mona, piotr):
            for a in self.store.assignments_for_labeler(labeler["id"]):
                by_key[(a["external_id"], labeler["name"])] = a
        items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        for ext, (mona_label, piotr_label, final, when) in TASKS.items():
            for name, label in (("Mona", mona_label), ("Piotr", piotr_label)):
                self.store.submit(
                    by_key[(ext, name)]["id"],
                    [{"label": label, "bbox": None, "coord": None}],
                )
            if final is not None and when is not None:
                self.store.adjudicate(
                    items[ext]["id"],
                    [{"label": final, "bbox": None, "coord": None}],
                    "lead decision",
                    "QA lead",
                )
                with self.store.db:
                    self.store.db.execute(
                        "UPDATE adjudications SET created_at = ? WHERE item_id = ?",
                        (f"{when}T09:00:00+00:00", items[ext]["id"]),
                    )
        markup = self.store.add_cause_category(MARKUP, "QA lead")
        rushed = self.store.add_cause_category("rushed", "QA lead")
        self.store.set_pattern_cause(
            mona["id"], "cat", "dog", None, markup["id"], "QA lead"
        )
        self.store.set_pattern_cause(
            mona["id"], "cat", "bird", None, rushed["id"], "QA lead"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_same_numbers_no_form(self) -> None:
        day, batch_id = self.day, self.batch_id
        status, screen = day.get(f"/batch/{batch_id}/error-trend")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/error-trend/print", screen)

        status, page = day.get(f"/batch/{batch_id}/error-trend/print")
        self.assertEqual(status, 200)
        for text in (
            "Printable error-cause trend",
            "trend-print-batch",
            "2027-W05",
            "2027-02-01",
            "2027-W06",
            "2027-02-08",
            "rushed",
            "uncategorised",
            "3 adjudicated errors in 2 weeks",
            "1 uncategorised",
            "0 with no adjudication date",
            "Prepared by / date",
            "Reviewed by / date",
            "@media print",
            f"/batch/{batch_id}/error-trend.csv",
        ):
            self.assertIn(text, page)
        # Pareto by hand: each cause 1 of 3 = 33.33; ranked by name
        # on the tie, cumulative 33.33 / 66.67 / 100.00.
        for text in ("Causes ranked (Pareto)", "33.33%", "66.67%", "100.00%"):
            self.assertIn(text, page)
        self.assertIn("=markup &lt;b&gt;cause&lt;/b&gt;", page)
        self.assertNotIn("<b>cause</b>", page)
        for tag in ("<form", "<input", "<button", "<select"):
            self.assertNotIn(tag, page)

        status, raw, _ = day.request("GET", f"/batch/{batch_id}/error-trend.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertEqual(len(rows), 4)
        self.assertIn(
            [
                "2027-W05",
                "2027-02-01",
                "'=markup <b>cause</b>",
                "1",
                "2",
                "1",
                "33.33",
                "33.33",
                "50.00",
                "0.3333",
                "1.50",
            ],
            rows,
        )
        self.assertIn(
            [
                "2027-W05",
                "2027-02-01",
                "rushed",
                "1",
                "2",
                "1",
                "33.33",
                "66.67",
                "50.00",
                "0.3333",
                "1.50",
            ],
            rows,
        )
        self.assertIn(
            [
                "2027-W06",
                "2027-02-08",
                "uncategorised",
                "1",
                "1",
                "1",
                "33.33",
                "100.00",
                "100.00",
                "0.3333",
                "1.50",
            ],
            rows,
        )

    def test_empty_unknown_detection(self) -> None:
        result = parse_csv("id,text\nT1,message\n", LABELS)
        empty_id, _ = self.store.create_batch_from_import(
            "empty-trend", "classification", LABELS, "csv", result
        )
        assert isinstance(empty_id, int)
        status, page = self.day.get(f"/batch/{empty_id}/error-trend/print")
        self.assertEqual(status, 200)
        self.assertIn("No adjudicated error yet.", page)
        self.assertIn("0 adjudicated errors in 0 weeks", page)

        status, _page = self.day.get("/batch/999999/error-trend/print")
        self.assertEqual(status, 404)

        result = parse_csv("id,text\nT1,message\n", LABELS)
        det_id, _ = self.store.create_batch_from_import(
            "boxes", "detection", LABELS, "csv", result
        )
        assert isinstance(det_id, int)
        status, page = self.day.get(f"/batch/{det_id}/error-trend/print")
        self.assertEqual(status, 400)
        self.assertIn("detection", page)


if __name__ == "__main__":
    unittest.main()
