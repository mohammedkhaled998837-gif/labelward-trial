"""Median share of the selected wage statements.

Hand-calculated first (sheet 4849): three selected statements pay
100.00, 300.00 and 600.00, total 1000.00, so their shares of the
selected pay are 10.00%, 30.00% and 60.00% and the median share
(the middle value, NIST/SEMATECH e-Handbook 1.3.5.1) is 30.00%.
Adding a fourth statement paying 1000.00 makes the total 2000.00
and the shares 5.00, 15.00, 30.00 and 50.00, so the even median
is (15.00 + 30.00) / 2 = 22.50%. A zero selected total has no
defined share, so its median is undefined, never 0; no typical
share is invented.
"""

import csv
import io
import unittest
from decimal import Decimal

from tests.http_helper import HttpDay
from tests.test_cost_share4675 import batch_file


class CostMedianShareTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "median-share-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Sara\n12=Omar",
                "date_order": "unambiguous",
            },
            "batch_file",
            "share.json",
            batch_file(),
        )
        self.assertEqual(status, 303, location)
        self.batch_id = self.store.list_batches()[0]["id"]
        sara = {row["name"]: row["id"] for row in self.store.list_labelers()}["Sara"]
        self.statements: list[int] = []
        for index, pay in enumerate(("100", "300", "600", "1000")):
            statement = self.store.create_wage_statement(
                f"2027-01-{4 + index * 7:02d}",
                f"2027-01-{10 + index * 7:02d}",
                "EGP",
                "2",
                created_by="QA lead",
            )
            self.store.add_wage_entry(statement, sara, "1", pay, recorded_by="QA lead")
            self.statements.append(statement)
        self.empty = self.store.create_wage_statement(
            "2027-02-01", "2027-02-07", "EGP", "2", created_by="QA lead"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_median_share_screen_print_csv(self) -> None:
        three = self.statements[:3]
        report = self.store.cost_per_task(self.batch_id, three)
        self.assertEqual(report["median_selected_share_percent"], Decimal("30.00"))

        query = "&".join(f"statement={i}" for i in three)
        status, page = self.day.get(f"/batch/{self.batch_id}/cost-per-task?{query}")
        self.assertEqual(status, 200)
        self.assertIn("median share 30.00%", page)

        status, page = self.day.get(
            f"/batch/{self.batch_id}/cost-per-task/print?{query}"
        )
        self.assertEqual(status, 200)
        self.assertIn("median share 30.00%", page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/cost-per-task.csv?{query}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(
            {row["median_selected_share_percent"] for row in rows}, {"30.00"}
        )

        report = self.store.cost_per_task(self.batch_id, self.statements)
        self.assertEqual(report["median_selected_share_percent"], Decimal("22.50"))

    def test_zero_selected_total_median_is_undefined(self) -> None:
        report = self.store.cost_per_task(self.batch_id, [self.empty])
        self.assertIsNone(report["median_selected_share_percent"])
        status, page = self.day.get(
            f"/batch/{self.batch_id}/cost-per-task?statement={self.empty}"
        )
        self.assertEqual(status, 200)
        self.assertIn("median share undefined", page)


if __name__ == "__main__":
    unittest.main()
