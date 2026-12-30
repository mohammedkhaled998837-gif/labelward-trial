"""The agreed five, reached from the batch screen, fresh database.

Hand-calculated first (sheet 3054), before any program output:
Classification batch, 4 tasks, Sara and Omar agree positive on all
4, so 4 finals. Two tasks carry the spans of sheet 2882: exact 1,
partial credit 16/21, credited rate 37/84 = 0.4405.
Gold G1 positive, G2 negative: Sara 2/2 = 100%, Omar 1/2 = 50%;
gold never enters the finals, which stay 4.
Review sample: population 4, size 2, seed 7, 95% confidence, one
error and one correct verdict: rate 1/2 = 0.5000, Wilson interval
[0.0945, 0.9055].
Wages: Sara 10 h x 50 = 500.00, Omar 7.5 h x 40 = 300.00, total
800.00 EGP over 17.5 hours.
Detection batch from the COCO fixture (sheet 2881): at IoU
threshold 0.5, matched 1, missing 4, extra 2, mean IoU 1.
From either batch screen the leader reaches all five: box IoU,
text spans, gold, review sample, hours and pay; every export
carries the same numbers as its screen.
"""

import csv
import io
import json
import pathlib
import unittest
from collections.abc import Mapping

from labelward.export_quality import quality_report
from labelward.importers import parse_coco
from tests.http_helper import FieldValue, HttpDay

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"

SPANS = {
    "T1": {
        "Sara": [("positive", 0, 5), ("negative", 10, 15)],
        "Omar": [("positive", 0, 5), ("negative", 12, 17)],
    },
    "T2": {
        "Sara": [("positive", 0, 4), ("positive", 20, 24)],
        "Omar": [("positive", 2, 6), ("negative", 20, 24)],
    },
}


def annotation(no: int, labeler: int, name: str, ext: str) -> dict[str, object]:
    result: list[dict[str, object]] = [
        {
            "id": f"r{no}-{labeler}",
            "from_name": "sentiment",
            "to_name": "text",
            "type": "choices",
            "value": {"choices": ["positive"]},
        }
    ]
    return {
        "id": no * 100 + labeler,
        "result": result,
        "was_cancelled": False,
        "completed_by": labeler,
    }


class WeekFiveNavTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def post(
        self, path: str, fields: Mapping[str, FieldValue], referer: str
    ) -> str | None:
        status, _, location = self.day.post_form(path, fields, referer=referer)
        self.assertEqual(status, 303, path)
        self.assertNotIn("err=", location or "", path)
        return str(location) if location is not None else None

    def assert_five_links(self, batch_id: int) -> None:
        status, page = self.day.get(f"/batch/{batch_id}")
        self.assertEqual(status, 200)
        for href, text in (
            (f"/batch/{batch_id}/boxes", "Box agreement (IoU)"),
            (f"/batch/{batch_id}/disagreements#span-agreement", "Text span"),
            (f"/batch/{batch_id}/gold", "Gold tasks"),
            (f"/batch/{batch_id}/review-sample", "Review sample"),
            ("/wages", "Hours and pay"),
        ):
            self.assertIn(f'href="{href}"', page, href)
            self.assertIn(text, page, text)

    def test_five_from_batch_screen_exports_match(self) -> None:
        day, store = self.day, self.store
        for name in ("Sara", "Omar"):
            self.post("/labelers", {"name": name}, "/labelers")
        tasks = [
            {
                "id": ext,
                "data": {
                    "text": "0123456789abcdefghijklmnop",
                    "received_date": "2026-12-20",
                },
                "annotations": [
                    annotation(no, 11, "Sara", ext),
                    annotation(no, 12, "Omar", ext),
                ],
                "predictions": [],
            }
            for no, ext in enumerate(("T1", "T2", "T3", "T4"), start=1)
        ]
        status, _, location = day.post_multipart(
            "/import",
            {
                "batch_name": "five-week",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "",
                "date_field": "received_date",
                "annotator_map": "11=Sara\n12=Omar",
                "date_order": "unambiguous",
            },
            "batch_file",
            "five.json",
            json.dumps(tasks).encode(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        batch_id = store.list_batches()[0]["id"]
        labelers = {e["name"]: e["id"] for e in store.list_labelers()}

        # Detection batch for IoU, same fresh database.
        content = (FIXTURES / "clean/coco.json").read_text(encoding="utf-8")
        result = parse_coco(content, existing_annotator="سارة")
        det_id, _ = store.create_batch_from_import(
            "Street scenes", "detection", None, "coco", result, box_coord="pixels"
        )
        assert det_id is not None
        sara_ar, _ = store.add_labeler("سارة")
        omar_ar, _ = store.add_labeler("عمر")
        store.assign_batch(det_id, [sara_ar["id"], omar_ar["id"]], 3)
        for assignment in store.assignments_for_labeler(omar_ar["id"]):
            store.submit(
                assignment["id"],
                [{"label": "person", "bbox": [100, 80, 60, 200], "coord": "pixels"}],
            )

        # Span batch: one task type per batch, as in real use.
        span_tasks = [
            {
                "id": no,
                "data": {"text": "0123456789abcdefghijklmnop"},
                "annotations": [
                    {
                        "completed_by_name": name,
                        "result": [
                            {
                                "type": "labels",
                                "value": {
                                    "labels": [label],
                                    "start": start,
                                    "end": end,
                                    "text": "x",
                                },
                            }
                            for label, start, end in SPANS[ext][name]
                        ],
                    }
                    for name in ("Sara", "Omar")
                ],
            }
            for no, ext in enumerate(("T1", "T2"), start=1)
        ]
        status, _, location = day.post_multipart(
            "/import",
            {
                "batch_name": "span-week",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "",
                "date_field": "received_date",
                "annotator_map": "",
                "date_order": "unambiguous",
            },
            "batch_file",
            "spans.json",
            json.dumps(span_tasks).encode(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        span_id = max(b["id"] for b in store.list_batches())

        # All five reachable from any batch screen.
        self.assert_five_links(batch_id)
        self.assert_five_links(det_id)
        self.assert_five_links(span_id)

        # 1. IoU screen and export agree with the worked example.
        status, page = day.get(f"/batch/{det_id}/boxes?iou=0.5")
        self.assertEqual(status, 200)
        for text in ("Matched boxes: 1", "Missing boxes: 4", "Extra boxes: 2"):
            self.assertIn(text, page)
        status, raw, _ = day.request("GET", f"/batch/{det_id}/boxes.csv?iou=0.5")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        outcomes = [row["outcome"] for row in rows]
        self.assertEqual(outcomes.count("matched"), 1)
        self.assertEqual(outcomes.count("missing"), 4)
        self.assertEqual(outcomes.count("extra"), 2)
        matched = [row for row in rows if row["outcome"] == "matched"]
        self.assertEqual(matched[0]["iou"], "1.0000")

        # 2. Spans on the agreement screen; quality export matches.
        status, page = day.get(f"/batch/{span_id}/disagreements")
        self.assertEqual(status, 200)
        self.assertIn('id="span-agreement"', page)
        self.assertIn("Text span agreement", page)
        self.assertIn("exact 1", page)
        self.assertIn("0.4405", page)
        report = quality_report(store, span_id).decode()
        self.assertIn("Text span agreement", report)
        self.assertIn("exact 1", report)
        self.assertIn("0.4405", report)

        # 3. Gold mixed in, scored per labeler, screen and CSV.
        gold = store.import_gold_csv(
            batch_id,
            b"external_id,text,expected_label\n"
            b"G1,gold one,positive\nG2,gold two,negative\n",
            "QA lead",
        )
        self.assertEqual(gold["added"], 2)
        store.assign_gold(batch_id, [labelers["Sara"], labelers["Omar"]], "QA lead")
        answers = {
            "Sara": {"G1": "positive", "G2": "negative"},
            "Omar": {"G1": "positive", "G2": "positive"},
        }
        for name, by_ext in answers.items():
            queue = {
                a["external_id"]: a
                for a in store.assignments_for_labeler(labelers[name])
            }
            for ext, label in by_ext.items():
                self.post(
                    f"/assignment/{queue[ext]['id']}/submit",
                    {"label": label},
                    f"/labeler/{labelers[name]}",
                )
        status, page = day.get(f"/batch/{batch_id}/gold")
        self.assertEqual(status, 200)
        self.assertIn("2/2", page)
        self.assertIn("1/2", page)
        status, raw, _ = day.request("GET", f"/batch/{batch_id}/gold.csv")
        self.assertEqual(status, 200)
        gold_rows = {r["labeler"]: r for r in csv.DictReader(io.StringIO(raw.decode()))}
        self.assertEqual(gold_rows["Sara"]["correct"], "2")
        self.assertEqual(gold_rows["Sara"]["score_percent"], "100.0")
        self.assertEqual(gold_rows["Omar"]["correct"], "1")
        self.assertEqual(gold_rows["Omar"]["score_percent"], "50.0")
        # Gold stayed out of the finals the sample draws from.
        self.assertEqual(store.get_batch(batch_id)["item_count"], 4)

        # 4. Review sample over the 4 finals, screen and CSV.
        self.post(
            f"/batch/{batch_id}/review-sample",
            {"size": "2", "seed": "7", "confidence": "95", "drawn_by": "QA lead"},
            f"/batch/{batch_id}/review-sample",
        )
        sample = store.list_review_samples(batch_id)[-1]
        detail = store.get_review_sample(sample["id"])
        assert detail is not None
        self.assertEqual(detail["population"], 4)
        for index, row in enumerate(detail["items"]):
            self.post(
                f"/batch/{batch_id}/review-sample/{sample['id']}/verdict",
                {
                    "item_id": str(row["item_id"]),
                    "verdict": "error" if index == 0 else "correct",
                    "reviewer": "QA lead",
                    "note": "Wrong tone." if index == 0 else "",
                },
                f"/batch/{batch_id}/review-sample",
            )
        status, page = day.get(f"/batch/{batch_id}/review-sample")
        self.assertEqual(status, 200)
        self.assertIn("1/2 = 0.5000", page)
        self.assertIn("0.0945", page)
        self.assertIn("0.9055", page)
        status, raw, _ = day.request(
            "GET", f"/batch/{batch_id}/review-sample/{sample['id']}.csv"
        )
        self.assertEqual(status, 200)
        flat = [cell for row in csv.reader(io.StringIO(raw.decode())) for cell in row]
        self.assertIn("0.5000", flat)
        self.assertIn("7", flat)

        # 5. Hours and pay, screen and accountant CSV.
        self.post(
            "/wages",
            {
                "period_start": "2026-12-21",
                "period_end": "2026-12-27",
                "currency": "EGP",
                "decimal_places": "2",
                "created_by": "QA lead",
            },
            "/wages",
        )
        statement_id = int(store.list_wage_statements()[0]["id"])
        for name, hours, rate in (("Sara", "10", "50"), ("Omar", "7.5", "40")):
            self.post(
                f"/wages/{statement_id}/entries",
                {
                    "labeler_id": str(labelers[name]),
                    "hours": hours,
                    "hourly_rate": rate,
                    "recorded_by": "QA lead",
                },
                f"/wages/{statement_id}",
            )
        status, page = day.get(f"/wages/{statement_id}")
        self.assertEqual(status, 200)
        for text in ("500.00", "300.00", "800.00", "EGP"):
            self.assertIn(text, page)
        status, raw, _ = day.request("GET", f"/wages/{statement_id}.csv")
        self.assertEqual(status, 200)
        wage_rows = list(csv.reader(io.StringIO(raw.decode())))
        self.assertIn(["Sara", "10", "50", "EGP", "500.00", "45"], wage_rows)
        self.assertIn(["Omar", "7.5", "40", "EGP", "300.00", "45"], wage_rows)
        self.assertIn(["Total", "17.5", "", "EGP", "800.00", "45"], wage_rows)


if __name__ == "__main__":
    unittest.main()
