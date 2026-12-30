"""Revised share beside the revision timeline counts.

Four tasks, and only R2 carries a revised
answer (Sara answered it twice), so the revised share is
1 of 4 = 25.00%. Revising R1 as well makes it 2 of 4 =
50.00%. No tasks is undefined, never 0; no revised task among
tasks is a true 0.00.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.import_csv import parse_csv
from labelward.revisions import (
    revised_share_percent,
    revisions_csv,
    revisions_report,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


def answer(label: str) -> list[dict[str, object]]:
    return [{"label": label, "bbox": None, "coord": None}]


class RevisedShareTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("Sara4994")
        omar, _ = self.store.add_labeler("Omar4994")
        lines = ["id,text"] + [f"R{i},message {i}" for i in range(1, 5)]
        result = parse_csv("\n".join(lines) + "\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "revised-share-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 3)
        self.by_key = {}
        for labeler in (sara, omar):
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                self.by_key[(assignment["external_id"], labeler["name"])] = assignment
        submit = self.store.submit
        submit(self.by_key[("R1", "Sara4994")]["id"], answer("positive"))
        submit(self.by_key[("R1", "Omar4994")]["id"], answer("negative"))
        submit(self.by_key[("R2", "Sara4994")]["id"], answer("positive"))
        submit(self.by_key[("R2", "Omar4994")]["id"], answer("negative"))
        submit(self.by_key[("R2", "Sara4994")]["id"], answer("negative"))
        submit(self.by_key[("R3", "Sara4994")]["id"], answer("neutral"))
        submit(self.by_key[("R3", "Omar4994")]["id"], answer("neutral"))
        r4 = [
            assignment
            for (external_id, _), assignment in self.by_key.items()
            if external_id == "R4"
        ]
        self.assertEqual(len(r4), 1)
        submit(r4[0]["id"], answer("positive"))

    def tearDown(self) -> None:
        self.day.close()

    def test_revised_share_screen_print_and_csv(self) -> None:
        report = self.store.answer_revisions(self.batch_id)
        self.assertEqual(report["tasks"], 4)
        self.assertEqual(report["revised_tasks"], 1)
        self.assertEqual(report["revised_share_percent"], Decimal("25.00"))

        status, page = self.day.get(f"/batch/{self.batch_id}/revisions")
        self.assertEqual(status, 200)
        self.assertIn("revised share 25.00%", page)
        self.assertIn("Revised share", page)

        status, printed = self.day.get(f"/batch/{self.batch_id}/revisions/print")
        self.assertEqual(status, 200)
        self.assertIn("revised share 25.00%", printed)
        self.assertIn("Revised share", printed)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/revisions.csv"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertTrue(rows)
        self.assertEqual({row["revised_share_percent"] for row in rows}, {"25.00"})

        self.store.submit(self.by_key[("R1", "Sara4994")]["id"], answer("neutral"))
        report = self.store.answer_revisions(self.batch_id)
        self.assertEqual(report["revised_tasks"], 2)
        self.assertEqual(report["revised_share_percent"], Decimal("50.00"))
        status, page = self.day.get(f"/batch/{self.batch_id}/revisions")
        self.assertEqual(status, 200)
        self.assertIn("revised share 50.00%", page)

    def test_edges(self) -> None:
        self.assertIsNone(revised_share_percent(0, 0))
        self.assertEqual(revised_share_percent(0, 7), Decimal("0.00"))
        self.assertEqual(revised_share_percent(1, 160), Decimal("0.63"))
        self.assertEqual(revised_share_percent(2, 7), Decimal("28.57"))
        empty = revisions_report([], [], [])
        self.assertIsNone(empty["revised_share_percent"])
        reader = csv.DictReader(io.StringIO(revisions_csv(empty)))
        self.assertIn("revised_share_percent", reader.fieldnames or [])
        self.assertEqual(list(reader), [])


if __name__ == "__main__":
    unittest.main()
