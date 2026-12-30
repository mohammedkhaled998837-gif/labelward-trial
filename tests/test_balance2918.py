"""Final label distribution vs leader-entered target shares.

Hand-calculated first (sheet 2918): 10 agreed finals, positive 5,
negative 3, neutral 2, so shares 50/30/20%. Leader targets
40/40/20% give expected counts 4/4/2, count deltas +1/-1/0 and
percentage-point deltas +10/-10/0. Targets summing to 90 are
refused by name; export without targets is refused (no default).
"""

import csv
import io
import json
import unittest
import urllib.parse

from tests.http_helper import HttpDay

LABELS = ["positive"] * 5 + ["negative"] * 3 + ["neutral"] * 2


def balance_file() -> bytes:
    tasks = []
    for no, label in enumerate(LABELS, start=1):
        tasks.append(
            {
                "id": f"B{no}",
                "data": {"text": f"message {no}"},
                "annotations": [
                    {
                        "id": no * 100 + who,
                        "result": [
                            {
                                "id": f"r{no}-{who}",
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


class BalanceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "balance-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Lina\n12=Yara",
                "date_order": "unambiguous",
            },
            "batch_file",
            "balance.json",
            balance_file(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        self.batch_id = self.store.list_batches()[0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def test_distribution_targets_and_export(self) -> None:
        # No targets yet: distribution shown, no comparison invented.
        status, page = self.day.get(f"/batch/{self.batch_id}/balance")
        self.assertEqual(status, 200)
        self.assertIn("positive", page)
        self.assertIn("50.0000%", page)
        self.assertIn("no default", page)
        status, raw, _ = self.day.request("GET", f"/batch/{self.batch_id}/balance.csv")
        self.assertEqual(status, 400)
        self.assertIn("no default", raw.decode())

        targets = "positive=40\nnegative=40\nneutral=20"
        query = urllib.parse.urlencode({"targets": targets})
        status, page = self.day.get(f"/batch/{self.batch_id}/balance?{query}")
        self.assertEqual(status, 200)
        for text in ("+10.0000", "-10.0000", "expected 4", "expected 2"):
            self.assertIn(text, page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/balance.csv?{query}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        by_label = {row["label"]: row for row in rows}
        self.assertEqual(by_label["positive"]["final_count"], "5")
        self.assertEqual(by_label["positive"]["final_share_percent"], "50.0000")
        self.assertEqual(by_label["positive"]["target_percent"], "40")
        self.assertEqual(by_label["positive"]["expected_count"], "4.0000")
        self.assertEqual(by_label["positive"]["delta_count"], "1.0000")
        self.assertEqual(by_label["negative"]["delta_count"], "-1.0000")
        self.assertEqual(by_label["neutral"]["delta_percent_points"], "0.0000")

    def test_bad_targets_refused_by_name(self) -> None:
        for targets, named in (
            ("positive=40\nnegative=40\nneutral=10", "sum to 90"),
            ("positive=40\npositive=60", "twice"),
            ("positive=lots\nnegative=60", "positive"),
            ("positive=-10\nnegative=110", "positive"),
            # Hand sum: 60.0000000000000000000000000001 + 40 + 0 is
            # 100.0000000000000000000000000001, not 100, however many
            # digits the leader typed; it must be refused by name.
            (
                "positive=60.0000000000000000000000000001\nnegative=40\nneutral=0",
                "sum to 100.0000000000000000000000000001",
            ),
        ):
            query = urllib.parse.urlencode({"targets": targets})
            status, page = self.day.get(f"/batch/{self.batch_id}/balance?{query}")
            self.assertEqual(status, 200)
            self.assertIn("Refused:", page)
            self.assertIn(named, page)


if __name__ == "__main__":
    unittest.main()
