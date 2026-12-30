"""Instructions cannot be put in force tomorrow (real-day).

Hand expectation: today is 2027-01-11. Version 1 is in force.
Version 2 put in force dated 2027-01-12 (the one-day typo) is
refused naming the date, because putting a version in force
happens now and supersedes version 1 at once: version 1 stays
in force and version 2 stays upcoming. The same version put in
force today 2027-01-11 records that date, version 2 in force
and version 1 superseded.
"""

import unittest
from datetime import date
from unittest import mock

from labelward import store_common
from labelward.store_common import StoreError
from tests.http_helper import HttpDay


class InstructionActivationFutureTest(unittest.TestCase):
    def test_activation_tomorrow_refused_today_records(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            iset = store.create_instruction_set(
                "Sentiment guide",
                ["positive", "negative"],
                "Mark the overall tone.",
                "Lead",
            )
            version2 = store.add_instruction_version(
                iset["id"],
                "Mark the overall tone; sarcasm is negative.",
                "sarcasm rule",
                "Lead",
            )
            with mock.patch.object(store_common, "today", lambda: date(2027, 1, 11)):
                with self.assertRaises(StoreError) as caught:
                    store.activate_instruction_version(
                        version2["id"], "Lead", "2027-01-12"
                    )
                self.assertIn("2027-01-12", str(caught.exception))
                versions = store.list_instruction_sets()[0]["versions"]
                self.assertEqual(
                    [v["status"] for v in versions], ["in-force", "upcoming"]
                )

                activated = store.activate_instruction_version(
                    version2["id"], "Lead", "2027-01-11"
                )
            self.assertEqual(activated["status"], "in-force")
            self.assertEqual(activated["activated_date"], "2027-01-11")
            versions = store.list_instruction_sets()[0]["versions"]
            self.assertEqual(
                [v["status"] for v in versions], ["superseded", "in-force"]
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
