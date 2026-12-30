"""Each selected statement's share of the selected pay.

Hand-calculated first: statement A pays Sara 10h x 100 = 1000.00
plus Omar 5h x 60 = 300.00, total 1300.00. Statement B pays Sara
2h x 100 = 200.00. Selected together the total is 1500.00, so
A's share is 1300/1500 = 86.666...% -> 86.67% and B's share is
200/1500 = 13.333...% -> 13.33% (Decimal, half-up to 2 places,
exact pays beside them). A statement with no entries pays 0.00;
selected alone its share of a zero selected total is undefined,
never an invented 0% or 100%.
"""

import csv
import io
import json
import unittest

from tests.http_helper import HttpDay


def batch_file() -> bytes:
    tasks = []
    for no in range(1, 9):
        labels = ["positive", "positive"] if no <= 6 else ["positive", "negative"]
        if no == 8:
            labels = []
        tasks.append(
            {
                "id": f"S{no}",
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
                    for who, label in zip((11, 12), labels, strict=False)
                ],
                "predictions": [],
            }
        )
    return json.dumps(tasks).encode()


class CostShareTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "share-batch",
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
        labelers = {row["name"]: row["id"] for row in self.store.list_labelers()}
        self.statement_a = self.store.create_wage_statement(
            "2026-12-21", "2026-12-27", "EGP", "2", created_by="QA lead"
        )
        self.store.add_wage_entry(
            self.statement_a, labelers["Sara"], "10", "100", recorded_by="QA lead"
        )
        self.store.add_wage_entry(
            self.statement_a, labelers["Omar"], "5", "60", recorded_by="QA lead"
        )
        self.statement_b = self.store.create_wage_statement(
            "2026-12-28", "2027-01-03", "EGP", "2", created_by="QA lead"
        )
        self.store.add_wage_entry(
            self.statement_b, labelers["Sara"], "2", "100", recorded_by="QA lead"
        )
        self.statement_empty = self.store.create_wage_statement(
            "2027-01-04", "2027-01-10", "EGP", "2", created_by="QA lead"
        )

    def tearDown(self) -> None:
        self.day.close()

    def test_shares_on_screen_print_and_csv(self) -> None:
        both = f"statement={self.statement_a}&statement={self.statement_b}"
        report = self.store.cost_per_task(
            self.batch_id, [self.statement_a, self.statement_b]
        )
        shares = {
            row["statement_id"]: str(row["share_percent"])
            for row in report["statements"]
        }
        self.assertEqual(shares, {self.statement_a: "86.67", self.statement_b: "13.33"})

        status, page = self.day.get(f"/batch/{self.batch_id}/cost-per-task?{both}")
        self.assertEqual(status, 200)
        self.assertIn("86.67% of selected pay", page)
        self.assertIn("13.33% of selected pay", page)

        status, page = self.day.get(
            f"/batch/{self.batch_id}/cost-per-task/print?{both}"
        )
        self.assertEqual(status, 200)
        self.assertIn("Share of selected pay", page)
        self.assertIn("86.67%", page)
        self.assertIn("13.33%", page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/cost-per-task.csv?{both}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(
            {row["statement_id"]: row["share_of_selected_pay_percent"] for row in rows},
            {str(self.statement_a): "86.67", str(self.statement_b): "13.33"},
        )

    def test_zero_selected_total_share_is_undefined(self) -> None:
        report = self.store.cost_per_task(self.batch_id, [self.statement_empty])
        self.assertEqual(str(report["total_pay"]), "0.00")
        self.assertIsNone(report["statements"][0]["share_percent"])

        only = f"statement={self.statement_empty}"
        status, page = self.day.get(f"/batch/{self.batch_id}/cost-per-task?{only}")
        self.assertEqual(status, 200)
        self.assertIn("undefined (selected pay is zero)", page)

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/cost-per-task.csv?{only}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(rows[0]["share_of_selected_pay_percent"], "undefined")


if __name__ == "__main__":
    unittest.main()
