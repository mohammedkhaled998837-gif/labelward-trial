"""Cost per final task from wage statements the leader selects.

Hand-calculated first: statement A (EGP) Sara 10h x 100 = 1000.00
plus Omar 5h x 60 = 300.00, total 1300.00. Statement B (EGP)
Sara 2h x 100 = 200.00. The batch has 6 finals of 8 tasks (one
disagreement, one unanswered). A+B = 1500.00, so cost per final
task = 1500/6 = 250.0000 EGP. A alone: 1300/6 = 216.6667
(half-up, 4 places). A batch with no finals: undefined, never 0.
No selection: the screen asks and the CSV refuses (no default).
Unknown, duplicated, cancelled, or mixed-currency selections are
refused by name.
"""

import csv
import io
import json
import unittest

from labelward.store_common import StoreError
from tests.http_helper import HttpDay


def batch_file() -> bytes:
    tasks = []
    for no in range(1, 9):
        if no <= 6:
            labels = ["positive", "positive"]
        elif no == 7:
            labels = ["positive", "negative"]
        else:
            labels = []
        tasks.append(
            {
                "id": f"C{no}",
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


class CostPerTaskTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "cost-batch",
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
            "cost.json",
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

    def tearDown(self) -> None:
        self.day.close()

    def test_screen_asks_then_computes_and_exports(self) -> None:
        # No selection yet: ask, compute nothing, export refuses.
        status, page = self.day.get(f"/batch/{self.batch_id}/cost-per-task")
        self.assertEqual(status, 200)
        self.assertIn("no default", page)
        self.assertIn("6 final task(s)", page)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/cost-per-task.csv"
        )
        self.assertEqual(status, 400)
        self.assertIn("select", raw.decode())

        both = f"statement={self.statement_a}&statement={self.statement_b}"
        status, page = self.day.get(f"/batch/{self.batch_id}/cost-per-task?{both}")
        self.assertEqual(status, 200)
        self.assertIn("1500.00", page)
        self.assertIn("250.0000", page)
        self.assertIn("EGP", page)

        report = self.store.cost_per_task(
            self.batch_id, [self.statement_a, self.statement_b]
        )
        self.assertEqual(report["final_total"], 6)
        self.assertEqual(str(report["total_pay"]), "1500.00")
        self.assertEqual(str(report["cost_per_final_task"]), "250.0000")
        only_a = self.store.cost_per_task(self.batch_id, [self.statement_a])
        self.assertEqual(str(only_a["cost_per_final_task"]), "216.6667")

        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/cost-per-task.csv?{both}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 2)
        self.assertEqual({row["cost_per_final_task"] for row in rows}, {"250.0000"})
        self.assertEqual({row["final_total"] for row in rows}, {"6"})
        self.assertEqual(
            sorted(row["statement_total_pay"] for row in rows),
            ["1300.00", "200.00"],
        )

    def test_refusals_by_name(self) -> None:
        with self.assertRaisesRegex(StoreError, "999.*does not exist"):
            self.store.cost_per_task(self.batch_id, [999])
        with self.assertRaisesRegex(StoreError, "twice"):
            self.store.cost_per_task(
                self.batch_id, [self.statement_a, self.statement_a]
            )
        usd = self.store.create_wage_statement(
            "2027-01-04", "2027-01-10", "USD", "2", created_by="QA lead"
        )
        with self.assertRaisesRegex(StoreError, "currenc"):
            self.store.cost_per_task(self.batch_id, [self.statement_a, usd])
        self.store.cancel_wage_statement(
            self.statement_b, reason="wrong period", actor="QA lead"
        )
        with self.assertRaisesRegex(StoreError, "cancelled"):
            self.store.cost_per_task(self.batch_id, [self.statement_b])
        status, raw, _ = self.day.request(
            "GET",
            f"/batch/{self.batch_id}/cost-per-task.csv?statement={self.statement_b}",
        )
        self.assertEqual(status, 400)
        self.assertIn("cancelled", raw.decode())
        # A statement value int() cannot read (superscript two is
        # isdigit() but not a number) or an absurdly long digit
        # string is refused by name, never a 500.
        for bad in ("%C2%B2", "9" * 5000):
            status, raw, _ = self.day.request(
                "GET",
                f"/batch/{self.batch_id}/cost-per-task.csv?statement={bad}",
            )
            self.assertEqual(status, 400, bad[:20])
            self.assertIn("not a statement number", raw.decode())

    def test_no_finals_is_undefined(self) -> None:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "empty-batch",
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
            "empty.json",
            json.dumps(
                [
                    {
                        "id": "E1",
                        "data": {"text": "x"},
                        "annotations": [],
                        "predictions": [],
                    }
                ]
            ).encode(),
        )
        self.assertEqual(status, 303, location)
        empty_id = self.store.list_batches()[0]["id"]
        report = self.store.cost_per_task(empty_id, [self.statement_a])
        self.assertEqual(report["final_total"], 0)
        self.assertIsNone(report["cost_per_final_task"])
        status, page = self.day.get(
            f"/batch/{empty_id}/cost-per-task?statement={self.statement_a}"
        )
        self.assertEqual(status, 200)
        self.assertIn("undefined", page)
        status, raw, _ = self.day.request(
            "GET", f"/batch/{empty_id}/cost-per-task.csv?statement={self.statement_a}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(rows[0]["cost_per_final_task"], "undefined")


if __name__ == "__main__":
    unittest.main()
