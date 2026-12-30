"""A calibration session cannot be facilitated by a labeler after she left.

Hand expectation: Sara left 2026-12-15 (moved away). A calibration
entry dated 2026-12-16 facilitated by Sara is refused naming her,
the session date and the left date, and nothing is saved -- she no
longer works there. A session she actually facilitated before
leaving (2026-12-10) is history and still records, and Omar, still
on the team, can facilitate on 2026-12-16. Standing entries:
exactly 2.
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative"]


class CalibrationLeftFacilitatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\n", LABELS)
        assert not result["errors"], result["errors"]
        batch_id, _ = self.store.create_batch_from_import(
            "calibration-left-batch", "classification", LABELS, "csv", result
        )
        assert batch_id is not None
        self.batch_id = int(batch_id)
        self.items = {
            row["external_id"]: row["id"]
            for row in self.store.list_items(self.batch_id)
        }
        sara, _ = self.store.add_labeler("Sara", joined_date="2026-11-01")
        self.store.add_labeler("Omar")
        self.store.mark_labeler_left(
            int(sara["id"]), "moved away", "QA lead", left_date="2026-12-15"
        )

    def tearDown(self) -> None:
        self.store.close()

    def add(self, external: str, session_date: str, facilitator: str) -> int:
        return int(
            self.store.add_calibration_entry(
                self.batch_id,
                "CAL-1",
                session_date,
                facilitator,
                self.items[external],
                "discussing",
                None,
                f"discussed {external} against the guideline",
                "QA lead",
            )
        )

    def test_session_after_facilitator_left_refused(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.add("t-1", "2026-12-16", "Sara")
        message = str(caught.exception)
        self.assertIn("Sara", message)
        self.assertIn("2026-12-16", message)
        self.assertIn("2026-12-15", message)

        self.add("t-2", "2026-12-10", "Sara")
        self.add("t-3", "2026-12-16", "Omar")
        report = self.store.calibration(self.batch_id)
        self.assertEqual(report["standing"], 2)


if __name__ == "__main__":
    unittest.main()
