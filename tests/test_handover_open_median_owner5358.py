"""Median open handover items per named owner beside the register.

Hand-calculated first: Alpha5358 owns 3 open items across two
standing handovers, Beta5358 owns 1 and Gamma5358 owns 2, sorted
1/2/3, so the median is 2.00 beside Open items 6 and Owners 3 on
the printed register and on every CSV row. A done item, a withdrawn
item and an open item of a withdrawn handover stay outside. Adding
Delta5358 with 4 open items makes the counts 1/2/3/4, so the even
median is (2+3)/2 = 2.50 beside Open items 10. The empty register
is undefined, never 0, and its CSV is the exact eight-column header
only. No typical open-item count is imposed.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.pages.handover_open_items_print import (
    median_open_items_per_owner,
)
from tests.http_helper import HttpDay

HEADER = [
    "shift",
    "from",
    "to",
    "item",
    "owner",
    "written_by",
    "written_at",
    "median_open_items_per_owner",
]


class HandoverOpenMedianOwner5358Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_median_open_items_per_owner_beside_register(self) -> None:
        day, store = self.day, self.store

        status, sheet = day.get("/handover/open-items/print")
        self.assertEqual(status, 200)
        self.assertIn("Open items 0", sheet)
        self.assertIn("Median open items per owner: undefined", sheet)
        status, raw = day.get("/handover/open-items.csv")
        self.assertEqual(status, 200)
        self.assertEqual(list(csv.reader(io.StringIO(raw))), [HEADER])

        night = store.create_handover(
            "Night5358",
            from_name="Lead5358",
            to_name="Alpha5358",
            note="night note",
            created_by="Lead5358",
        )
        for text, owner in (
            ("Alpha one5358", "Alpha5358"),
            ("Alpha two5358", "Alpha5358"),
            ("Beta one5358", "Beta5358"),
            ("Gamma one5358", "Gamma5358"),
        ):
            store.add_handover_item(night, text, owner=owner, created_by="Lead5358")
        done = store.add_handover_item(
            night, "Done5358", owner="Delta5358", created_by="Lead5358"
        )
        store.close_handover_item(night, done, actor="Delta5358")
        withdrawn = store.add_handover_item(
            night, "Withdrawn5358", owner="Epsilon5358", created_by="Lead5358"
        )
        store.withdraw_handover_item(night, withdrawn, "stale5358", "Lead5358")

        morning = store.create_handover(
            "Morning5358",
            from_name="Alpha5358",
            to_name="Gamma5358",
            note="morning note",
            created_by="Alpha5358",
        )
        store.add_handover_item(
            morning, "Alpha three5358", owner="Alpha5358", created_by="Alpha5358"
        )
        store.add_handover_item(
            morning, "Gamma two5358", owner="Gamma5358", created_by="Alpha5358"
        )

        gone = store.create_handover(
            "Gone5358",
            from_name="Lead5358",
            to_name="Zeta5358",
            note="gone note",
            created_by="Lead5358",
        )
        store.add_handover_item(
            gone, "Gone item5358", owner="Zeta5358", created_by="Lead5358"
        )
        store.withdraw_handover(gone, "duplicate5358", "Lead5358")

        status, sheet = day.get("/handover/open-items/print")
        self.assertEqual(status, 200)
        self.assertIn("Open items 6", sheet)
        self.assertIn("Owners 3", sheet)
        self.assertIn("Median open items per owner: 2.00", sheet)
        status, raw = day.get("/handover/open-items.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[0], HEADER)
        self.assertEqual(len(rows), 7)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.00"] * 6)

        for index in range(4):
            store.add_handover_item(
                morning,
                f"Delta item5358 {index}",
                owner="Delta5358",
                created_by="Alpha5358",
            )

        status, sheet = day.get("/handover/open-items/print")
        self.assertEqual(status, 200)
        self.assertIn("Open items 10", sheet)
        self.assertIn("Owners 4", sheet)
        self.assertIn("Median open items per owner: 2.50", sheet)
        status, raw = day.get("/handover/open-items.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[0], HEADER)
        self.assertEqual(len(rows), 11)
        self.assertEqual([row[-1] for row in rows[1:]], ["2.50"] * 10)

    def test_median_open_items_per_owner_unit(self) -> None:
        owners = (
            ["Alpha5358"] * 7
            + ["Beta5358"]
            + ["Gamma5358"] * 7
            + ["Delta5358"] * 12
            + ["", "   "]
        )
        self.assertEqual(median_open_items_per_owner(owners), Fraction(7))
        self.assertEqual(
            median_open_items_per_owner(["A5358", "A5358", "B5358", "C5358"] * 1),
            Fraction(1),
        )
        self.assertEqual(
            median_open_items_per_owner([" A5358 ", "A5358", "B5358"]),
            Fraction(3, 2),
        )
        self.assertEqual(median_open_items_per_owner(["Solo5358"] * 5), Fraction(5))
        self.assertIsNone(median_open_items_per_owner([]))
        self.assertIsNone(median_open_items_per_owner(["", "   "]))


if __name__ == "__main__":
    unittest.main()
