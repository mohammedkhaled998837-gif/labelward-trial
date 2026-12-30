"""Printable cost-per-final-task page.

Hand-calculated first: batch 7 finals of 9 tasks (one disagreement,
one unanswered). Statement A Sara 12h x 80 = 960.00 plus Omar
4h x 55 = 220.00, total 1180.00. Statement B Sara 3h x 80 = 240.00.
A+B = 1420.00 over 7 finals = 202.857142... -> 202.8571 (half-up,
4 places). No selection refuses printing by name like the CSV;
cancelled refuses; no finals is undefined, never 0.
"""

import csv
import io
import json
import unittest
from typing import cast

from tests.http_helper import HttpDay


def batch_file(finals: int, total: int) -> bytes:
    tasks = []
    for no in range(1, total + 1):
        if no <= finals:
            labels = ["positive", "positive"]
        elif no == finals + 1:
            labels = ["positive", "negative"]
        else:
            labels = []
        tasks.append(
            {
                "id": f"P{no}",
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


class CostPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.batch_id = self._import("=Cost<3518>", batch_file(7, 9))
        labelers = {row["name"]: row["id"] for row in self.store.list_labelers()}
        self.statement_a = self.store.create_wage_statement(
            "2027-02-01", "2027-02-07", "=EGP", "2", created_by="QA lead"
        )
        self.store.add_wage_entry(
            self.statement_a, labelers["Sara"], "12", "80", recorded_by="QA lead"
        )
        self.store.add_wage_entry(
            self.statement_a, labelers["Omar"], "4", "55", recorded_by="QA lead"
        )
        self.statement_b = self.store.create_wage_statement(
            "2027-02-08", "2027-02-14", "=EGP", "2", created_by="QA lead"
        )
        self.store.add_wage_entry(
            self.statement_b, labelers["Sara"], "3", "80", recorded_by="QA lead"
        )
        self.both = f"statement={self.statement_a}&statement={self.statement_b}"

    def _import(self, name: str, payload: bytes) -> int:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": name,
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
            payload,
        )
        self.assertEqual(status, 303, location)
        return cast(int, self.store.list_batches()[0]["id"])

    def tearDown(self) -> None:
        self.day.close()

    def test_print_sheet_matches_hand_calc(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/cost-per-task?{self.both}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.batch_id}/cost-per-task/print?{self.both}", page)
        status, sheet = self.day.get(
            f"/batch/{self.batch_id}/cost-per-task/print?{self.both}"
        )
        self.assertEqual(status, 200)
        self.assertIn("Printable cost per final task", sheet)
        self.assertIn("1420.00", sheet)
        self.assertIn("1180.00", sheet)
        self.assertIn("240.00", sheet)
        self.assertIn("202.8571", sheet)
        self.assertIn("7 final task", sheet)
        self.assertIn("=Cost&lt;3518&gt;", sheet)
        self.assertNotIn("<3518>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by", sheet)
        self.assertIn("Reviewed by", sheet)
        # Same numbers in the CSV, formula currency cell escaped.
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/cost-per-task.csv?{self.both}"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 2)
        self.assertEqual({row["cost_per_final_task"] for row in rows}, {"202.8571"})
        self.assertEqual({row["currency"] for row in rows}, {"'=EGP"})

    def test_refusals_undefined_archived_unknown(self) -> None:
        # No selection: no default invented, refused by name.
        status, raw, _ = self.day.request(
            "GET", f"/batch/{self.batch_id}/cost-per-task/print"
        )
        self.assertEqual(status, 400)
        self.assertIn("select", raw.decode())
        # Cancelled statement refuses printing until restored.
        self.store.cancel_wage_statement(
            self.statement_b, reason="wrong period", actor="QA lead"
        )
        status, raw, _ = self.day.request(
            "GET",
            f"/batch/{self.batch_id}/cost-per-task/print?statement={self.statement_b}",
        )
        self.assertEqual(status, 400)
        self.assertIn("cancelled", raw.decode())
        self.store.restore_wage_statement(
            self.statement_b, reason="period confirmed", actor="QA lead"
        )
        # Unknown batch 404.
        status, _ = self.day.get(
            f"/batch/999999/cost-per-task/print?statement={self.statement_a}"
        )
        self.assertEqual(status, 404)
        # No finals: undefined, never 0.
        empty_id = self._import("empty-3518", batch_file(0, 1))
        status, sheet = self.day.get(
            f"/batch/{empty_id}/cost-per-task/print?statement={self.statement_a}"
        )
        self.assertEqual(status, 200)
        self.assertIn("undefined", sheet)
        self.assertIn("1180.00", sheet)
        # Archived batch prints named as archived: 1180.00 over
        # 2 finals = 590.0000.
        done_id = self._import("done-3518", batch_file(2, 2))
        self.store.archive_batch(done_id, "QA lead", "finished and filed")
        status, sheet = self.day.get(
            f"/batch/{done_id}/cost-per-task/print?statement={self.statement_a}"
        )
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)
        self.assertIn("590.0000", sheet)


if __name__ == "__main__":
    unittest.main()
