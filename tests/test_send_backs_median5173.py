"""Median send-backs per actor beside the batch register.

Hand-calculated first: Alpha5173 sends back 3 submitted tasks,
Beta5173 sends back 1 and Gamma5173 sends back 2 in the same
batch. Counts sorted 1/2/3, so the median is 2.00 beside
Send-backs 6, on the printed register and every CSV row.
Adding Delta5173 with 4 send-backs makes counts 1/2/3/4 and
the even median (2+3)/2 = 2.50 beside Send-backs 10. A batch
with no send-back is undefined, never 0, CSV header only.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.importers import parse_csv
from labelward.pages.send_backs_print import median_send_backs_per_actor
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(day: HttpDay, name: str) -> int:
    rows = "\n".join(f"t-{n},task {n}" for n in range(1, 11))
    result = parse_csv(f"id,text\n{rows}\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = day.store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class SendBacksMedianTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.day, "Send-backs median main")
        self.empty = make_batch(self.day, "Send-backs median empty")
        sara, _ = self.store.add_labeler("Sara5173")
        omar, _ = self.store.add_labeler("Omar5173")
        outcome = self.store.assign_batch(self.main, [sara["id"], omar["id"]], 10)
        self.assertEqual(outcome["created"], 20)
        self.assignments = [
            assignment
            for assignment in self.store.assignments_for_labeler(sara["id"])
            if assignment["batch_id"] == self.main
        ]
        self.assertEqual(len(self.assignments), 10)
        for assignment in self.assignments:
            self.store.submit(
                assignment["id"],
                [{"label": "positive", "bbox": None, "coord": None}],
            )
        self.next_index = 0

    def tearDown(self) -> None:
        self.day.close()

    def _send_back(self, actor: str, count: int) -> None:
        for _ in range(count):
            assignment = self.assignments[self.next_index]
            self.next_index += 1
            self.store.request_rework(
                assignment["id"], f"fix it {self.next_index}", actor
            )

    def _csv_rows(self, batch_id: int) -> list[list[str]]:
        status, raw = self.day.get(f"/batch/{batch_id}/send-backs.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw)))

    def test_empty_undefined(self) -> None:
        status, sheet = self.day.get(f"/batch/{self.empty}/send-backs/print")
        self.assertEqual(status, 200)
        self.assertIn("Send-backs 0", sheet)
        self.assertIn("Median send-backs per actor: undefined", sheet)
        self.assertEqual(
            self._csv_rows(self.empty),
            [["detail", "sent_back_by", "when", "median_send_backs_per_actor"]],
        )

    def test_median_odd_then_even(self) -> None:
        self._send_back("Alpha5173", 3)
        self._send_back("Beta5173", 1)
        self._send_back("Gamma5173", 2)

        status, sheet = self.day.get(f"/batch/{self.main}/send-backs/print")
        self.assertEqual(status, 200)
        self.assertIn("Send-backs 6", sheet)
        self.assertIn("Median send-backs per actor: 2.00", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual(rows[0][-1], "median_send_backs_per_actor")
        self.assertEqual([r[-1] for r in rows[1:]], ["2.00"] * 6)

        self._send_back("Delta5173", 4)

        status, sheet = self.day.get(f"/batch/{self.main}/send-backs/print")
        self.assertEqual(status, 200)
        self.assertIn("Send-backs 10", sheet)
        self.assertIn("Median send-backs per actor: 2.50", sheet)
        rows = self._csv_rows(self.main)
        self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 10)

    def test_unit_unrecorded_actor_outside(self) -> None:
        def entry(actor: str | None) -> dict[str, object]:
            return {"actor": actor}

        self.assertIsNone(median_send_backs_per_actor([]))
        self.assertIsNone(median_send_backs_per_actor([entry(None), entry("  ")]))
        self.assertEqual(
            median_send_backs_per_actor(
                [entry("Alpha5173"), entry("Alpha5173"), entry(None)]
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
