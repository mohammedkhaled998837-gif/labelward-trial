"""Undo paths of gold, review sample and wages, from the screen.

Worked example, written before running anything. Four finals
(pos, pos, neg, neg, both labelers agreeing).

Gold G1=positive, G2=negative, G3=positive: Sara answers
pos/neg/neg = 2/3, Omar pos/pos/neg = 1/3. Withdrawing G3 (both
wrong on it) leaves Sara 2/2 and Omar 1/2; restoring returns
2/3 and 1/3 exactly.

Review sample size 4 over the 4 finals: 1 error + 3 correct
= 1/4 = 0.2500. Changing the error verdict to correct gives
0/4; clearing one verdict gives 0/3 reviewed; judging that
task error returns 1/4. Cancelling the sample and restoring
it brings the same 1/4 back, nothing double counted.

Wages: Sara 10 h x 50 = 500.00, Omar 8 h x 40 = 320.00;
total 18 hours, 820.00 EGP. Correcting Sara to 12 h gives
600.00 and 20 h / 920.00. Cancelling Omar leaves 12 h /
600.00 and his line leaves the accountant CSV; restoring
him returns 20 h / 920.00. Correcting Sara back to 10 h
returns the first totals exactly: 18 h / 820.00.
"""

import csv
import io
import json
import unittest
from collections.abc import Mapping

from tests.http_helper import FieldValue, HttpDay
from tests.test_week_five3050 import choice


class WeekFiveUndoTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def post(self, path: str, fields: Mapping[str, FieldValue]) -> str:
        status, page, location = self.day.post_form(path, fields)
        self.assertEqual(status, 303, f"{path}: {page[:300]}")
        self.assertNotIn("err=", location or "", path)
        return location or ""

    def post_refused(self, path: str, fields: Mapping[str, FieldValue]) -> None:
        status, page, location = self.day.post_form(path, fields)
        self.assertEqual(status, 303, f"{path}: {page[:300]}")
        self.assertIn("err=", location or "", path)

    def test_undo_counts_return(self) -> None:
        day, store = self.day, self.store
        for name in ("Sara", "Omar"):
            self.post("/labelers", {"name": name})
        labelers = {e["name"]: e["id"] for e in store.list_labelers()}

        raw = json.dumps(
            [
                {
                    "id": ext,
                    "data": {"text": f"message {ext}"},
                    "annotations": [choice(11, label), choice(12, label)],
                }
                for ext, label in (
                    ("C1", "positive"),
                    ("C2", "positive"),
                    ("C3", "negative"),
                    ("C4", "negative"),
                )
            ]
        ).encode()
        status, page, location = day.post_multipart(
            "/import",
            {
                "batch_name": "undo-week",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Sara\n12=Omar",
                "existing_annotator": "Sara",
                "date_order": "unambiguous",
                "box_coord": "pixels",
            },
            "batch_file",
            "undo-week.json",
            raw,
        )
        self.assertEqual(status, 303, page[:300])
        self.assertNotIn("err=", location or "")
        batch_id = int(store.list_batches()[0]["id"])
        self.assertEqual(store.quality(batch_id)["final_total"], 4)

        # --- gold: withdraw moves scores, restore returns them ---
        status, page, location = day.post_multipart(
            f"/batch/{batch_id}/gold/import",
            {"actor": "QA lead"},
            "gold_file",
            "gold.csv",
            b"external_id,text,expected_label\n"
            b"G1,gold one,positive\n"
            b"G2,gold two,negative\n"
            b"G3,gold three,positive\n",
        )
        self.assertEqual(status, 303, page[:300])
        self.post(
            f"/batch/{batch_id}/gold/assign",
            {
                "labeler_id": [str(labelers["Sara"]), str(labelers["Omar"])],
                "actor": "QA lead",
            },
        )

        def assignment(name: str, ext: str) -> int:
            rows = store.assignments_for_labeler(labelers[name])
            return int({a["external_id"]: a["id"] for a in rows}[ext])

        for name, answers in (
            ("Sara", {"G1": "positive", "G2": "negative", "G3": "negative"}),
            ("Omar", {"G1": "positive", "G2": "positive", "G3": "negative"}),
        ):
            for ext, label in answers.items():
                self.post(
                    f"/assignment/{assignment(name, ext)}/submit", {"label": label}
                )

        def gold_scores() -> dict[str, tuple[int, int]]:
            return {
                s["labeler_name"]: (s["correct"], s["answered"])
                for s in store.gold_scores(batch_id)
            }

        self.assertEqual(gold_scores(), {"Sara": (2, 3), "Omar": (1, 3)})
        gold = {g["external_id"]: g for g in store.list_gold(batch_id)}
        g3 = gold["G3"]["item_id"]
        self.post(
            f"/batch/{batch_id}/gold/{g3}/withdraw",
            {"actor": "QA lead", "reason": "answer disputed"},
        )
        self.assertEqual(gold_scores(), {"Sara": (2, 2), "Omar": (1, 2)})
        status, gold_page = day.get(f"/batch/{batch_id}/gold")
        self.assertEqual(status, 200)
        self.assertIn("2/2", gold_page)
        # Withdrawing again is refused and changes nothing.
        self.post_refused(
            f"/batch/{batch_id}/gold/{g3}/withdraw",
            {"actor": "QA lead", "reason": "again"},
        )
        self.assertEqual(gold_scores(), {"Sara": (2, 2), "Omar": (1, 2)})
        self.post(
            f"/batch/{batch_id}/gold/{g3}/restore",
            {"actor": "QA lead", "reason": "answer confirmed"},
        )
        self.assertEqual(gold_scores(), {"Sara": (2, 3), "Omar": (1, 3)})
        self.assertEqual(store.quality(batch_id)["items_total"], 4)

        # --- review sample: change, clear, cancel, restore ---
        self.post(
            f"/batch/{batch_id}/review-sample",
            {"size": "4", "seed": "3", "confidence": "95", "drawn_by": "QA lead"},
        )
        sample = store.list_review_samples(batch_id)[-1]
        self.assertEqual(sample["population"], 4)
        full = store.get_review_sample(sample["id"])
        assert full is not None
        items = full["items"]
        for index, row in enumerate(items):
            self.post(
                f"/batch/{batch_id}/review-sample/{sample['id']}/verdict",
                {
                    "item_id": str(row["item_id"]),
                    "verdict": "error" if index == 0 else "correct",
                    "reviewer": "QA lead",
                    "note": "",
                },
            )
        _, page = day.get(f"/batch/{batch_id}/review-sample")
        self.assertIn("1/4 = 0.2500", page)
        self.post(
            f"/batch/{batch_id}/review-sample/{sample['id']}/verdict",
            {
                "item_id": str(items[0]["item_id"]),
                "verdict": "correct",
                "reviewer": "QA lead",
                "note": "Re-read: it was right.",
            },
        )
        _, page = day.get(f"/batch/{batch_id}/review-sample")
        self.assertIn("0/4 = 0.0000", page)
        self.post(
            f"/batch/{batch_id}/review-sample/{sample['id']}/verdict/clear",
            {"item_id": str(items[1]["item_id"]), "actor": "QA lead"},
        )
        _, page = day.get(f"/batch/{batch_id}/review-sample")
        self.assertIn("3 of 4 reviewed", page)
        self.assertIn("0/3 = 0.0000", page)
        self.post(
            f"/batch/{batch_id}/review-sample/{sample['id']}/verdict",
            {
                "item_id": str(items[1]["item_id"]),
                "verdict": "error",
                "reviewer": "QA lead",
                "note": "Second look: wrong.",
            },
        )
        _, page = day.get(f"/batch/{batch_id}/review-sample")
        self.assertIn("1/4 = 0.2500", page)
        self.post(
            f"/batch/{batch_id}/review-sample/{sample['id']}/cancel",
            {"actor": "QA lead", "reason": "Wrong seed declared."},
        )
        self.assertEqual(store.list_review_samples(batch_id)[-1]["status"], "cancelled")
        self.post(
            f"/batch/{batch_id}/review-sample/{sample['id']}/restore",
            {"actor": "QA lead", "reason": "Seed was right after all."},
        )
        _, page = day.get(f"/batch/{batch_id}/review-sample")
        self.assertIn("4 of 4 reviewed", page)
        self.assertIn("1/4 = 0.2500", page)

        # --- wages: correct, cancel, restore, correct back ---
        self.post(
            "/wages",
            {
                "period_start": "2026-12-21",
                "period_end": "2026-12-27",
                "currency": "EGP",
                "decimal_places": "2",
                "created_by": "QA lead",
            },
        )
        statement_id = store.list_wage_statements()[0]["id"]
        for name, hours, rate in (("Sara", "10", "50"), ("Omar", "8", "40")):
            self.post(
                f"/wages/{statement_id}/entries",
                {
                    "labeler_id": str(labelers[name]),
                    "hours": hours,
                    "hourly_rate": rate,
                    "recorded_by": "QA lead",
                },
            )

        def totals() -> tuple[str, str]:
            statement = store.get_wage_statement(statement_id)
            assert statement is not None
            return statement["total_hours"], statement["total_pay"]

        self.assertEqual(totals(), ("18", "820.00"))
        statement = store.get_wage_statement(statement_id)
        assert statement is not None
        entries = {e["labeler_name"]: e for e in statement["entries"]}
        self.post(
            f"/wages/{statement_id}/entries/{entries['Sara']['id']}/correct",
            {
                "hours": "12",
                "hourly_rate": "50",
                "reason": "Timesheet said 12, not 10.",
                "actor": "QA lead",
            },
        )
        self.assertEqual(totals(), ("20", "920.00"))
        self.post(
            f"/wages/{statement_id}/entries/{entries['Omar']['id']}/cancel",
            {"reason": "Paid in the previous statement.", "actor": "QA lead"},
        )
        self.assertEqual(totals(), ("12", "600.00"))
        status, raw, _ = day.request("GET", f"/wages/{statement_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertIn(["Sara", "12", "50", "EGP", "600.00", "50"], rows)
        self.assertNotIn("Omar", [row[0] for row in rows if row])
        self.post(
            f"/wages/{statement_id}/entries/{entries['Omar']['id']}/restore",
            {"reason": "He was not paid before after all.", "actor": "QA lead"},
        )
        self.assertEqual(totals(), ("20", "920.00"))
        self.post(
            f"/wages/{statement_id}/entries/{entries['Sara']['id']}/correct",
            {
                "hours": "10",
                "hourly_rate": "50",
                "reason": "First timesheet was the right one.",
                "actor": "QA lead",
            },
        )
        self.assertEqual(totals(), ("18", "820.00"))
        history = store.wage_entry_history(entries["Sara"]["id"])
        self.assertEqual(
            [(h["old_hours"], h["new_hours"]) for h in history],
            [("10", "12"), ("12", "10")],
        )


if __name__ == "__main__":
    unittest.main()
