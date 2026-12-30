"""Printable adjudication triage sheet: same report as screen/CSV.

Hand-calculated first (sheet 3510): P1 Mona positive/Sara negative
known 2027-01-03, P2 Lina neutral/Yara positive known 2027-01-02,
P3 Sara negative/Yara neutral known 2027-01-01, P4 agreed,
P5 adjudicated, P6 excluded. Blocking = 3. Oldest: P3,P2,P1.
Label pair: P3,P1,P2. No order refuses by name, like the CSV.
"""

import csv
import io
import json
import re
import unittest
from collections.abc import Mapping

from tests.http_helper import FieldValue, HttpDay

ANSWERS = {
    "P1": ((13, "positive"), (14, "negative")),
    "P2": ((11, "neutral"), (12, "positive")),
    "P3": ((14, "negative"), (12, "neutral")),
    "P4": ((11, "positive"), (14, "positive")),
    "P5": ((13, "positive"), (12, "negative")),
    "P6": ((11, "positive"), (12, "negative")),
}
KNOWN_AT = {
    "P1": "2027-01-03T09:00:00Z",
    "P2": "2027-01-02T09:00:00Z",
    "P3": "2027-01-01T09:00:00Z",
}


def triage_file() -> bytes:
    tasks = []
    for no, (ext, answers) in enumerate(ANSWERS.items(), start=1):
        tasks.append(
            {
                "id": ext,
                "data": {"text": "=<P3>" if ext == "P3" else f"message {ext}"},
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


class TriagePrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "triage-print-batch",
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
        for ext, stamp in KNOWN_AT.items():
            self.store.db.execute(
                "UPDATE submissions SET submitted_at = ? WHERE item_id = ?",
                (stamp, self.items[ext]["id"]),
            )
        self.store.db.commit()
        self.post(
            f"/item/{self.items['P5']['id']}/adjudicate",
            {
                "final_label": "positive",
                "reason": "Already decided.",
                "adjudicator": "QA lead",
            },
        )
        self.post(
            f"/item/{self.items['P6']['id']}/exclude",
            {"reason": "Duplicate.", "excluded_by": "QA lead"},
        )

    def tearDown(self) -> None:
        self.day.close()

    def post(self, path: str, fields: Mapping[str, FieldValue]) -> None:
        status, _, location = self.day.post_form(path, fields, referer=path)
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "", location)

    def print_order(self, page: str) -> list[str]:
        return [ext for _rank, ext in re.findall(r"<td>(\d+)</td><td>(P\d)</td>", page)]

    def test_printable_triage_sheet_same_report(self) -> None:
        day, batch_id = self.day, self.batch_id
        status, page = day.get(f"/batch/{batch_id}/triage?order=oldest")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{batch_id}/triage/print?order=oldest", page)

        status, sheet = day.get(f"/batch/{batch_id}/triage/print?order=oldest")
        self.assertEqual(status, 200)
        self.assertIn("Printable adjudication triage", sheet)
        self.assertIn("3 disagreement(s) blocking delivery", sheet)
        self.assertIn("Oldest disagreement first", sheet)
        self.assertEqual(self.print_order(sheet), ["P3", "P2", "P1"])
        self.assertIn("negative vs neutral", sheet)
        self.assertIn("2027-01-01T09:00:00Z", sheet)
        self.assertIn("=&lt;P3&gt;", sheet)
        self.assertNotIn("=<P3>", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        self.assertIn("@media print", sheet)
        self.assertIn("Prepared by / date", sheet)
        self.assertIn("Reviewed by / date", sheet)

        status, sheet = day.get(f"/batch/{batch_id}/triage/print?order=label")
        self.assertEqual(status, 200)
        self.assertEqual(self.print_order(sheet), ["P3", "P1", "P2"])

        # Same numbers in the CSV, formula cell escaped.
        status, raw, _ = day.request(
            "GET", f"/batch/{batch_id}/triage.csv?order=oldest"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual([row["external_id"] for row in rows], ["P3", "P2", "P1"])
        self.assertIn("'=<P3>", raw.decode())

    def test_print_refusals_and_archived(self) -> None:
        day, batch_id = self.day, self.batch_id
        status, raw, _ = day.request("GET", f"/batch/{batch_id}/triage/print")
        self.assertEqual(status, 400)
        self.assertIn("choose", raw.decode().lower())
        status, raw, _ = day.request(
            "GET", f"/batch/{batch_id}/triage/print?order=priority"
        )
        self.assertEqual(status, 400)
        self.assertIn("priority", raw.decode())
        status, _page = day.get("/batch/999999/triage/print?order=oldest")
        self.assertEqual(status, 404)

        for ext in ("P1", "P2", "P3"):
            self.post(
                f"/item/{self.items[ext]['id']}/adjudicate",
                {
                    "final_label": "positive",
                    "reason": "Decided.",
                    "adjudicator": "QA lead",
                },
            )
        self.post(
            f"/batch/{batch_id}/archive",
            {"reason": "Done.", "actor": "QA lead"},
        )
        status, sheet = day.get(f"/batch/{batch_id}/triage/print?order=oldest")
        self.assertEqual(status, 200)
        self.assertIn("archived", sheet)
        self.assertIn("0 disagreement(s) blocking delivery", sheet)
        self.assertIn("No disagreements blocking delivery.", sheet)
        self.assertEqual(self.print_order(sheet), [])


if __name__ == "__main__":
    unittest.main()
