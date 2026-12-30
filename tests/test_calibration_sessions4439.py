"""Per-session calibration consensus beside the batch share.

Worked example first: CAL-1 discusses c-1 (consensus), c-2
(discussing) and c-3 (consensus), so 3 standing, 2 consensus,
1 discussing, share 2/3 = 66.67%. CAL-2 discusses only c-4, still
discussing, so 1 standing, 0 consensus, share 0.00% — a real zero,
not undefined. The batch share is 2/4 = 50.00%. Withdrawing c-3
leaves CAL-1 at 2 standing, 1 consensus, 50.00%, and the withdrawn
entry stays outside its session counts. No entries means no session
rows at all.
"""

import csv
import io
import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class CalibrationSessionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nc-1,one\nc-2,two\nc-3,three\nc-4,four\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "calibration-sessions-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }

    def tearDown(self) -> None:
        self.day.close()

    def add(self, external: str, outcome: str, ref: str, label: str = "") -> int:
        return int(
            self.store.add_calibration_entry(
                self.batch_id,
                ref,
                "2027-01-15",
                "Mona",
                self.items[external],
                outcome,
                label or None,
                f"discussed {external} against the guideline",
                "QA lead",
            )
        )

    def test_session_breakdown_screen_print_csv(self) -> None:
        store, day, batch_id = self.store, self.day, self.batch_id
        self.assertEqual(store.calibration(batch_id)["session_summaries"], [])

        self.add("c-1", "consensus", "CAL-1", "positive")
        self.add("c-2", "discussing", "CAL-1")
        c3 = self.add("c-3", "consensus", "CAL-1", "negative")
        self.add("c-4", "discussing", "CAL-2")

        report = store.calibration(batch_id)
        self.assertEqual(str(report["percent_consensus"]), "50.00")
        summaries = report["session_summaries"]
        self.assertEqual(
            [
                (
                    s["session_ref"],
                    s["standing"],
                    s["consensus"],
                    s["discussing"],
                    str(s["percent_consensus"]),
                )
                for s in summaries
            ],
            [("CAL-1", 3, 2, 1, "66.67"), ("CAL-2", 1, 0, 1, "0.00")],
        )

        status, page = day.get(f"/batch/{batch_id}/calibration")
        self.assertEqual(status, 200)
        self.assertIn("Consensus by session", page)
        self.assertIn("66.67%", page)
        self.assertIn("0.00%", page)
        status, printed = day.get(f"/batch/{batch_id}/calibration/print")
        self.assertEqual(status, 200)
        self.assertIn("Consensus by session", printed)
        self.assertIn("66.67%", printed)
        self.assertIn("0.00%", printed)

        status, raw = day.get(f"/batch/{batch_id}/calibration.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw)))
        by_item = {row["external_id"]: row for row in rows}
        self.assertEqual(by_item["c-1"]["session_standing"], "3")
        self.assertEqual(by_item["c-1"]["session_consensus"], "2")
        self.assertEqual(by_item["c-1"]["session_discussing"], "1")
        self.assertEqual(by_item["c-1"]["session_percent_consensus"], "66.67")
        self.assertEqual(by_item["c-4"]["session_standing"], "1")
        self.assertEqual(by_item["c-4"]["session_percent_consensus"], "0.00")

        store.withdraw_calibration_entry(batch_id, c3, "wrong session", "QA lead")
        summaries = store.calibration(batch_id)["session_summaries"]
        self.assertEqual(
            [
                (s["session_ref"], s["standing"], str(s["percent_consensus"]))
                for s in summaries
            ],
            [("CAL-1", 2, "50.00"), ("CAL-2", 1, "0.00")],
        )


if __name__ == "__main__":
    unittest.main()
