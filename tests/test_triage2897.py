"""Adjudication triage: leader-chosen order, blocking count, export.

Hand-calculated first (sheet 2897): T1 Mona/Sara positive/negative
known 2026-12-27, T2 Lina/Yara neutral/positive known 2026-12-26,
T3 Lina/Mona negative/positive known 2026-12-28, T4 Sara/Yara
negative/neutral known 2026-12-25. T5 agreed, T6 adjudicated and
T7 excluded are not blocking, so the blocking count is 4.
Oldest: T4,T2,T1,T3. Label pair: T4,T1,T3,T2.
Labeler pair: T3,T2,T1,T4.
"""

import csv
import io
import json
import re
import unittest
from collections.abc import Mapping

from tests.http_helper import FieldValue, HttpDay

ANSWERS = {
    "T1": ((13, "positive"), (14, "negative")),
    "T2": ((11, "neutral"), (12, "positive")),
    "T3": ((11, "negative"), (13, "positive")),
    "T4": ((14, "negative"), (12, "neutral")),
    "T5": ((11, "positive"), (14, "positive")),
    "T6": ((13, "positive"), (12, "negative")),
    "T7": ((11, "positive"), (12, "negative")),
}
KNOWN_AT = {
    "T1": "2026-12-27T09:00:00Z",
    "T2": "2026-12-26T09:00:00Z",
    "T3": "2026-12-28T09:00:00Z",
    "T4": "2026-12-25T09:00:00Z",
}
EXPECTED = {
    "oldest": ["T4", "T2", "T1", "T3"],
    "label": ["T4", "T1", "T3", "T2"],
    "pair": ["T3", "T2", "T1", "T4"],
}


def triage_file() -> bytes:
    tasks = []
    for no, (ext, answers) in enumerate(ANSWERS.items(), start=1):
        tasks.append(
            {
                "id": ext,
                "data": {
                    "text": "=triage formula" if ext == "T4" else f"message {ext}"
                },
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
                    for who, label in answers
                ],
                "predictions": [],
            }
        )
    return json.dumps(tasks).encode()


class TriageTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "triage-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Lina\n12=Yara\n13=Mona\n14=Sara",
                "date_order": "unambiguous",
            },
            "batch_file",
            "triage.json",
            triage_file(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        self.batch_id = self.store.list_batches()[0]["id"]
        self.items = {
            item["external_id"]: item for item in self.store.list_items(self.batch_id)
        }
        # The import stamps every answer now; set the known-at times
        # the worked example declares, on both answers of a task.
        for ext, stamp in KNOWN_AT.items():
            self.store.db.execute(
                "UPDATE submissions SET submitted_at = ? WHERE item_id = ?",
                (stamp, self.items[ext]["id"]),
            )
        self.store.db.commit()
        self.post(
            f"/item/{self.items['T6']['id']}/adjudicate",
            {
                "final_label": "positive",
                "reason": "Already decided.",
                "adjudicator": "QA lead",
            },
        )
        self.post(
            f"/item/{self.items['T7']['id']}/exclude",
            {"reason": "Duplicate.", "excluded_by": "QA lead"},
        )

    def tearDown(self) -> None:
        self.day.close()

    def post(self, path: str, fields: Mapping[str, FieldValue]) -> None:
        status, _, location = self.day.post_form(path, fields, referer=path)
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "", location)

    def screen_order(self, page: str) -> list[str]:
        return [
            ext
            for _rank, ext in re.findall(
                r'<td>(\d+)</td><td><a href="/item/\d+">(T\d)</a>', page
            )
        ]

    def test_no_criterion_no_order_and_each_criterion_orders(self) -> None:
        day, batch_id = self.day, self.batch_id
        _, disagreements = day.get(f"/batch/{batch_id}/disagreements")
        self.assertIn(f"/batch/{batch_id}/triage", disagreements)

        status, page = day.get(f"/batch/{batch_id}/triage")
        self.assertEqual(status, 200)
        self.assertIn("4 disagreement(s) blocking delivery", page)
        self.assertIn("no default", page)
        self.assertNotIn("checked", page)
        self.assertEqual(self.screen_order(page), [])
        self.assertNotIn(">T1<", page)

        status, raw, _ = day.request("GET", f"/batch/{batch_id}/triage.csv")
        self.assertEqual(status, 400)
        self.assertIn("choose", raw.decode().lower())

        status, page = day.get(f"/batch/{batch_id}/triage?order=priority")
        self.assertEqual(status, 200)
        self.assertIn("priority", page)
        self.assertIn("Refused", page)
        self.assertEqual(self.screen_order(page), [])

        for criterion, expected in EXPECTED.items():
            status, page = day.get(f"/batch/{batch_id}/triage?order={criterion}")
            self.assertEqual(status, 200, criterion)
            self.assertIn("4 disagreement(s) blocking delivery", page)
            self.assertEqual(self.screen_order(page), expected, criterion)
            self.assertIn(f"/batch/{batch_id}/triage.csv?order={criterion}", page)
            status, raw, _ = day.request(
                "GET", f"/batch/{batch_id}/triage.csv?order={criterion}"
            )
            self.assertEqual(status, 200, criterion)
            rows = list(csv.DictReader(io.StringIO(raw.decode())))
            self.assertEqual([row["external_id"] for row in rows], expected)
            self.assertEqual([row["rank"] for row in rows], ["1", "2", "3", "4"])
            self.assertEqual({row["criterion"] for row in rows}, {criterion})
            self.assertEqual({row["blocking_count"] for row in rows}, {"4"})
            self.assertNotIn("T5", [row["external_id"] for row in rows])
            self.assertNotIn("T6", [row["external_id"] for row in rows])
            self.assertNotIn("T7", [row["external_id"] for row in rows])
            if criterion == "oldest":
                self.assertIn("'=triage formula", raw.decode())
                self.assertEqual(rows[0]["disagreement_since"], "2026-12-25T09:00:00Z")
                self.assertEqual(rows[0]["label_pair"], "negative vs neutral")
                self.assertEqual(rows[0]["labeler_pair"], "Sara vs Yara")

    def test_adjudicating_first_task_drops_blocking_count(self) -> None:
        self.post(
            f"/item/{self.items['T4']['id']}/adjudicate",
            {
                "final_label": "negative",
                "reason": "Triage first.",
                "adjudicator": "QA lead",
            },
        )
        status, page = self.day.get(f"/batch/{self.batch_id}/triage?order=oldest")
        self.assertEqual(status, 200)
        self.assertIn("3 disagreement(s) blocking delivery", page)
        self.assertEqual(self.screen_order(page), ["T2", "T1", "T3"])


if __name__ == "__main__":
    unittest.main()
