"""Label distribution drift between two batches the lead chooses.

Hand-calculated first (sheet 2941): batch A finals 10 = positive 5,
negative 3, neutral 2 (shares 50/30/20%). Batch B finals 10 =
positive 2, negative 5, neutral 2, spam 1 (shares 20/50/20/10%).
Delta percentage points (B - A): positive -30, negative +20,
neutral 0, spam +10 (spam absent from A stays visible). Total
variation distance = half of 30+20+0+10 = 30.0000 points. No other
batch chosen: screen asks and CSV refuses (no default). The same
batch, an unknown id, and a non-number are refused by name.
"""

import csv
import io
import json
import unittest
from decimal import Decimal

from labelward.balance import BalanceReport
from labelward.drift import drift_report
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

LABELS_A = ["positive"] * 5 + ["negative"] * 3 + ["neutral"] * 2
LABELS_B = ["positive"] * 2 + ["negative"] * 5 + ["neutral"] * 2 + ["spam"]


def batch_file(labels: list[str], prefix: str) -> bytes:
    tasks = []
    for no, label in enumerate(labels, start=1):
        tasks.append(
            {
                "id": f"{prefix}{no}",
                "data": {"text": f"message {prefix}{no}"},
                "annotations": [
                    {
                        "id": no * 100 + who,
                        "result": [
                            {
                                "id": f"r{prefix}{no}-{who}",
                                "from_name": "sentiment",
                                "to_name": "text",
                                "type": "choices",
                                "value": {"choices": [label]},
                            }
                        ],
                        "was_cancelled": False,
                        "completed_by": who,
                    }
                    for who in (11, 12)
                ],
                "predictions": [],
            }
        )
    return json.dumps(tasks).encode()


class DriftTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.batch_a = self._import("drift-a", LABELS_A, "A")
        self.batch_b = self._import("drift-b", LABELS_B, "B")

    def tearDown(self) -> None:
        self.day.close()

    def _import(self, name: str, labels: list[str], prefix: str) -> int:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": name,
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral\nspam",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Lina\n12=Yara",
                "date_order": "unambiguous",
            },
            "batch_file",
            f"{name}.json",
            batch_file(labels, prefix),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        return int(max(batch["id"] for batch in self.store.list_batches()))

    def test_drift_screen_and_export(self) -> None:
        # No other batch chosen yet: screen asks, nothing compared.
        status, page = self.day.get(f"/batch/{self.batch_a}/drift")
        self.assertEqual(status, 200)
        self.assertIn("no default", page)
        self.assertIn("drift-b", page)
        status, raw, _ = self.day.request("GET", f"/batch/{self.batch_a}/drift.csv")
        self.assertEqual(status, 400)
        self.assertIn("no default", raw.decode())

        status, page = self.day.get(f"/batch/{self.batch_a}/drift?other={self.batch_b}")
        self.assertEqual(status, 200)
        for text in ("-30.0000", "+20.0000", "+10.0000", "30.0000", "spam"):
            self.assertIn(text, page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_a}/drift.csv?other={self.batch_b}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        by_label = {row["label"]: row for row in rows}
        self.assertEqual(by_label["positive"]["count_a"], "5")
        self.assertEqual(by_label["positive"]["share_a_percent"], "50.0000")
        self.assertEqual(by_label["positive"]["count_b"], "2")
        self.assertEqual(by_label["positive"]["share_b_percent"], "20.0000")
        self.assertEqual(by_label["positive"]["delta_percent_points"], "-30.0000")
        self.assertEqual(by_label["negative"]["delta_percent_points"], "20.0000")
        self.assertEqual(by_label["neutral"]["delta_percent_points"], "0.0000")
        self.assertEqual(by_label["spam"]["count_a"], "0")
        self.assertEqual(by_label["spam"]["delta_percent_points"], "10.0000")
        for row in rows:
            self.assertEqual(row["batch_a"], "drift-a")
            self.assertEqual(row["batch_b"], "drift-b")
            self.assertEqual(row["total_variation_distance_percent_points"], "30.0000")

    def test_bad_other_batch_refused_by_name(self) -> None:
        for other, named in (
            (str(self.batch_a), "itself"),
            ("999999", "999999"),
            ("next-week", "next-week"),
        ):
            status, page = self.day.get(f"/batch/{self.batch_a}/drift?other={other}")
            self.assertEqual(status, 200)
            self.assertIn("Refused:", page)
            self.assertIn(named, page)
            status, raw, _ = self.day.request(
                "GET", f"/batch/{self.batch_a}/drift.csv?other={other}"
            )
            self.assertEqual(status, 400)
            self.assertIn(named, raw.decode())


def distribution(basis: str, counts: dict[str, int]) -> BalanceReport:
    return {
        "basis": basis,
        "final_total": sum(counts.values()),
        "targets_entered": False,
        "rows": [
            {
                "label": label,
                "final_count": count,
                "final_share_percent": Decimal(0),
                "target_percent": None,
                "expected_count": None,
                "delta_count": None,
                "delta_percent_points": None,
            }
            for label, count in counts.items()
        ],
    }


class DriftBasisTest(unittest.TestCase):
    def test_basis_mismatch_refused_and_empty_undefined(self) -> None:
        with self.assertRaises(StoreError) as caught:
            drift_report(
                "a",
                distribution("final labels", {"cat": 1}),
                "b",
                distribution("final boxes by label", {"cat": 1}),
            )
        self.assertIn("final boxes by label", str(caught.exception))
        report = drift_report(
            "a",
            distribution("final labels", {}),
            "b",
            distribution("final labels", {"cat": 2}),
        )
        self.assertIsNone(report["total_variation_distance_percent_points"])
        self.assertIsNone(report["rows"][0]["share_a_percent"])
        self.assertIsNone(report["rows"][0]["delta_percent_points"])


if __name__ == "__main__":
    unittest.main()
