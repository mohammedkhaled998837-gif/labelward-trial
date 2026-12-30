"""Client feedback cannot be addressed by a labeler after she left.

Hand expectation: Sara left 2026-12-15 (moved away). Feedback
received 2026-12-14 and addressed 2026-12-16 by Sara is refused
naming her and both dates, and nothing is saved -- she no longer
works there. Feedback she addressed before leaving (2026-12-14)
is history and still records, and Omar, still on the team, can
address feedback on 2026-12-16. Standing items: exactly 2,
addressed exactly 2.
"""

import unittest

from labelward.import_csv import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

LABELS = ["positive", "negative"]


class ClientFeedbackLeftAddresserTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        assert not result["errors"], result["errors"]
        batch_id, _ = self.store.create_batch_from_import(
            "feedback-left-batch", "classification", LABELS, "csv", result
        )
        assert batch_id is not None
        self.batch_id = int(batch_id)
        sara, _ = self.store.add_labeler("Sara", joined_date="2026-11-01")
        self.store.add_labeler("Omar")
        self.store.mark_labeler_left(
            int(sara["id"]), "moved away", "QA lead", left_date="2026-12-15"
        )

    def tearDown(self) -> None:
        self.store.close()

    def add(self, reference: str, addressed_date: str, addressed_by: str) -> int:
        return int(
            self.store.add_client_feedback(
                self.batch_id,
                reference,
                "2026-12-14",
                f"summary for {reference}",
                "major",
                "addressed",
                "QA lead",
                addressed_date=addressed_date,
                addressed_by=addressed_by,
                response="labels fixed and resent",
            )
        )

    def test_addressed_after_labeler_left_refused(self) -> None:
        with self.assertRaises(StoreError) as caught:
            self.add("CF-1", "2026-12-16", "Sara")
        message = str(caught.exception)
        self.assertIn("Sara", message)
        self.assertIn("2026-12-16", message)
        self.assertIn("2026-12-15", message)

        self.add("CF-2", "2026-12-14", "Sara")
        self.add("CF-3", "2026-12-16", "Omar")
        report = self.store.client_feedback(self.batch_id)
        self.assertEqual(report["standing"], 2)
        self.assertEqual(report["addressed"], 2)


if __name__ == "__main__":
    unittest.main()
