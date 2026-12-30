"""Printable confusion matrices sheet (sheet 3445).

Hand-calculated first: labels alpha/beta/gamma/delta, 5 tasks.
Finals alpha,beta,beta,gamma,alpha.
Mona alpha,alpha,beta,gamma,beta: compared 5, correct 3,
accuracy 0.6000; matrix alpha[1,1,0,0] beta[1,1,0,0]
gamma[0,0,1,0] delta[0,0,0,0]; precision alpha 1/2=0.5000,
beta 0.5000, gamma 1.0000, delta undefined; recall alpha 0.5000,
beta 0.5000, gamma 1.0000, delta undefined.
Karl alpha,beta,beta,alpha,alpha: compared 5, correct 4,
accuracy 0.8000; precision alpha 2/3=0.6667, beta 1.0000,
gamma undefined (never predicted), delta undefined; recall
alpha 1.0000, beta 1.0000, gamma 0.0000, delta undefined.
Undefined is never 0. The print sheet reads the same report as
screen and CSV, carries no form, and detection is refused by name.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["alpha", "beta", "gamma", "delta"]
MONA = ["alpha", "alpha", "beta", "gamma", "beta"]
KARL = ["alpha", "beta", "beta", "alpha", "alpha"]
FINALS = ["alpha", "beta", "beta", "gamma", "alpha"]


class ConfusionPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        mona, _ = self.store.add_labeler("<b>=Mona</b>")
        karl, _ = self.store.add_labeler("Karl")
        lines = ["id,text"] + [f"T{i},message {i}" for i in range(1, 6)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "confusion-print-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [mona["id"], karl["id"]], 5)
        by_key = {}
        for labeler in (mona, karl):
            for a in self.store.assignments_for_labeler(labeler["id"]):
                by_key[(a["external_id"], labeler["name"])] = a
        for i in range(5):
            ext = f"T{i + 1}"
            for name, answers in (("<b>=Mona</b>", MONA), ("Karl", KARL)):
                self.store.submit(
                    by_key[(ext, name)]["id"],
                    [{"label": answers[i], "bbox": None, "coord": None}],
                )
        items = {i["external_id"]: i for i in self.store.list_items(batch_id)}
        for i, final in enumerate(FINALS):
            if MONA[i] != KARL[i]:
                self.store.adjudicate(
                    items[f"T{i + 1}"]["id"],
                    [{"label": final, "bbox": None, "coord": None}],
                    "Lead decision.",
                    "QA lead",
                )

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_same_numbers_no_form(self) -> None:
        day, batch_id = self.day, self.batch_id
        status, screen = day.get(f"/batch/{batch_id}/confusion")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/confusion/print", screen)

        status, page = day.get(f"/batch/{batch_id}/confusion/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable confusion matrices", page)
        self.assertIn("&lt;b&gt;=Mona&lt;/b&gt;", page)
        self.assertNotIn("<b>=Mona</b>", page)
        self.assertIn("Compared 5 task(s)", page)
        self.assertIn("accuracy 0.6000", page)
        self.assertIn("accuracy 0.8000", page)
        self.assertIn("0.5000", page)
        self.assertIn("0.6667", page)
        self.assertIn("1.0000", page)
        self.assertIn("0.0000", page)
        self.assertIn("undefined", page)
        self.assertIn("@media print", page)
        self.assertIn("Prepared by / date", page)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, page)

        status, raw, _ = day.request("GET", f"/batch/{batch_id}/confusion.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 8)
        mona_alpha = next(
            r for r in rows if r["label"] == "alpha" and r["accuracy"] == "0.6000"
        )
        self.assertEqual(mona_alpha["labeler"], "<b>=Mona</b>")
        self.assertEqual(mona_alpha["precision"], "0.5000")
        karl_gamma = next(
            r for r in rows if r["label"] == "gamma" and r["accuracy"] == "0.8000"
        )
        self.assertEqual(karl_gamma["precision"], "undefined")
        self.assertEqual(karl_gamma["recall"], "0.0000")

    def test_unknown_404_and_detection_refused(self) -> None:
        status, _ = self.day.get("/batch/999999/confusion/print")
        self.assertEqual(status, 404)
        result = parse_csv("id,text\nD1,one\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "boxes", "detection", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        status, raw, _ = self.day.request("GET", f"/batch/{batch_id}/confusion/print")
        self.assertEqual(status, 400)
        self.assertIn("detection", raw.decode())


if __name__ == "__main__":
    unittest.main()
