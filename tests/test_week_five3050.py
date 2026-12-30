"""The agreed five together in one week, from the screen.

Worked example, written before running anything. Two labelers,
Sara and Omar, three batches in one week on a fresh database.

Classification: 6 real tasks C1..C6, both labelers on each:
pos/pos, pos/pos, neg/neg, neg/pos, pos/neg, neg/neg.
Raw agreement 4/6. Adjudicate C4=negative, C5=positive:
finals positive 3, negative 3; delivery 6 delivered + 0 excluded.
Gold G1=positive, G2=negative, G3=positive mixed into both queues
unmarked: Sara answers pos/neg/neg = 2/3, Omar pos/pos/neg = 1/3.
Gold stays out: items_total 6, agreement still 4/6, delivery file
has no G1..G3, review-sample population 6 (not 9).
Review sample size 3, seed 7, 95%: one error, two correct,
1/3 = 0.3333, Wilson interval about [0.0615, 0.7923].

Spans S1/S2: exact 1; partial credit 3/5 + 1/3 = 14/15;
same offsets with a different label never matches, unmatched 1
each side; spans 4 vs 4, exact rate 0.2500, credited 29/60 =
0.4833.

Boxes (COCO): D1 Sara car[0,0,10,10]+car[30,30,10,10],
Omar car[0,0,10,10]+car[35,30,10,10] (IoU 1 and 50/150 = 1/3);
D2 Sara dog[0,0,10,10], Omar dog[0,0,10,10]+cat[50,50,10,10]
(IoU 1, cat extra). Leader threshold 0.5: matched 2, mean 1,
missing 1, extra 2. Threshold 0.3: matched 3, mean 7/9 = 0.7778,
missing 0, extra 1.

Wages: Sara 12.5 h x 44 = 550.00, Omar 9.25 h x 40 = 370.00;
total 21.75 hours, 920.00 EGP.
"""

import csv
import io
import json
import unittest
from collections.abc import Mapping

from tests.http_helper import FieldValue, HttpDay


def choice(labeler: int, label: str) -> dict[str, object]:
    return {
        "completed_by": labeler,
        "was_cancelled": False,
        "result": [
            {
                "from_name": "sentiment",
                "to_name": "text",
                "type": "choices",
                "value": {"choices": [label]},
            }
        ],
    }


def span_ann(name: str, spans: list[tuple[str, int, int]]) -> dict[str, object]:
    return {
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
            for label, start, end in spans
        ],
    }


CLASS_TASKS = [
    ("C1", "positive", "positive"),
    ("C2", "positive", "positive"),
    ("C3", "negative", "negative"),
    ("C4", "negative", "positive"),
    ("C5", "positive", "negative"),
    ("C6", "negative", "negative"),
]

SPAN_TASKS = [
    {
        "id": "S1",
        "data": {"text": "0123456789abcdefghij"},
        "annotations": [
            span_ann("Sara", [("positive", 0, 4), ("negative", 10, 14)]),
            span_ann("Omar", [("positive", 0, 4), ("negative", 11, 15)]),
        ],
    },
    {
        "id": "S2",
        "data": {"text": "0123456789abcdefghijklmnop"},
        "annotations": [
            span_ann("Sara", [("positive", 0, 6), ("negative", 20, 24)]),
            span_ann("Omar", [("positive", 3, 9), ("positive", 20, 24)]),
        ],
    },
]

COCO = {
    "images": [
        {"id": 1, "file_name": "D1.jpg", "width": 100, "height": 100},
        {"id": 2, "file_name": "D2.jpg", "width": 100, "height": 100},
    ],
    "categories": [
        {"id": 1, "name": "car"},
        {"id": 2, "name": "dog"},
        {"id": 3, "name": "cat"},
    ],
    "annotations": [
        {"id": 1, "image_id": 1, "category_id": 1, "bbox": [0, 0, 10, 10]},
        {"id": 2, "image_id": 1, "category_id": 1, "bbox": [30, 30, 10, 10]},
        {"id": 3, "image_id": 2, "category_id": 2, "bbox": [0, 0, 10, 10]},
    ],
}


class WeekFiveTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def post(self, path: str, fields: Mapping[str, FieldValue]) -> str | None:
        status, page, location = self.day.post_form(path, fields)
        self.assertEqual(status, 303, f"{path}: {page[:300]}")
        self.assertNotIn("err=", location or "", path)
        return str(location) if location is not None else None

    def import_batch(
        self, name: str, fmt: str, task_type: str, raw: bytes, **extra: str
    ) -> int:
        fields = {
            "batch_name": name,
            "format": fmt,
            "task_type": task_type,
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
        }
        fields.update(extra)
        status, page, location = self.day.post_multipart(
            "/import", fields, "batch_file", f"{name}.json", raw
        )
        self.assertEqual(status, 303, page[:300])
        self.assertNotIn("err=", location or "")
        batches = {b["name"]: b["id"] for b in self.store.list_batches()}
        return int(batches[name])

    def test_the_five_together(self) -> None:
        day, store = self.day, self.store
        for name in ("Sara", "Omar"):
            self.post("/labelers", {"name": name})
        labelers = {e["name"]: e["id"] for e in store.list_labelers()}

        # --- classification batch with gold mixed in mid-week ---
        raw = json.dumps(
            [
                {
                    "id": ext,
                    "data": {"text": f"message {ext}"},
                    "annotations": [choice(11, sara), choice(12, omar)],
                }
                for ext, sara, omar in CLASS_TASKS
            ]
        ).encode()
        batch_id = self.import_batch(
            "week-class", "label_studio", "classification", raw
        )
        quality = store.quality(batch_id)
        self.assertEqual(quality["items_total"], 6)
        self.assertAlmostEqual(quality["raw_agreement"] or 0, 4 / 6, places=9)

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
        self.assertNotIn("err=", location or "")
        self.post(
            f"/batch/{batch_id}/gold/assign",
            {
                "labeler_id": [str(labelers["Sara"]), str(labelers["Omar"])],
                "actor": "QA lead",
            },
        )
        # Hidden in the queue: gold tasks show like any task, with no
        # expected answer and no known-answer mark.
        status, queue = day.get(f"/labeler/{labelers['Sara']}")
        self.assertEqual(status, 200)
        self.assertIn("G1", queue)
        self.assertNotIn("expected", queue.lower())
        self.assertNotIn("known-answer", queue.lower())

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
        scores = {s["labeler_name"]: s for s in store.gold_scores(batch_id)}
        self.assertEqual(
            (scores["Sara"]["correct"], scores["Sara"]["answered"]), (2, 3)
        )
        self.assertEqual(
            (scores["Omar"]["correct"], scores["Omar"]["answered"]), (1, 3)
        )
        status, gold_page = day.get(f"/batch/{batch_id}/gold")
        self.assertEqual(status, 200)
        self.assertIn("2/3", gold_page)
        self.assertIn("1/3", gold_page)
        # Gold never enters the real counts.
        quality = store.quality(batch_id)
        self.assertEqual(quality["items_total"], 6)
        self.assertAlmostEqual(quality["raw_agreement"] or 0, 4 / 6, places=9)

        items = {i["external_id"]: i for i in store.list_items(batch_id)}
        self.assertEqual(sorted(items), [f"C{n}" for n in range(1, 7)])
        for ext, label in (("C4", "negative"), ("C5", "positive")):
            self.post(
                f"/item/{items[ext]['id']}/adjudicate",
                {
                    "final_label": label,
                    "reason": "Week review.",
                    "adjudicator": "QA lead",
                },
            )
        quality = store.quality(batch_id)
        self.assertEqual(quality["final_total"], 6)
        self.assertEqual(quality["per_label_final"], {"positive": 3, "negative": 3})
        self.post(
            f"/batch/{batch_id}/deliver",
            {"format": "csv", "created_by": "QA lead"},
        )
        delivery = store.list_deliveries(batch_id)[-1]
        self.assertEqual(
            (delivery["delivered_count"], delivery["excluded_count"]), (6, 0)
        )
        content = store.get_delivery(delivery["id"])["content"].decode()
        for ext in ("G1", "G2", "G3"):
            self.assertNotIn(ext, content)

        # Review sample over the 6 finals only, gold excluded.
        self.post(
            f"/batch/{batch_id}/review-sample",
            {
                "size": "3",
                "seed": "7",
                "confidence": "95",
                "drawn_by": "QA lead",
            },
        )
        sample = store.list_review_samples(batch_id)[-1]
        self.assertEqual(sample["population"], 6)
        full = store.get_review_sample(sample["id"])
        assert full is not None
        self.assertEqual(len(full["items"]), 3)
        for index, row in enumerate(full["items"]):
            self.post(
                f"/batch/{batch_id}/review-sample/{sample['id']}/verdict",
                {
                    "item_id": str(row["item_id"]),
                    "verdict": "error" if index == 0 else "correct",
                    "reviewer": "QA lead",
                    "note": "",
                },
            )
        status, sample_page = day.get(f"/batch/{batch_id}/review-sample")
        self.assertEqual(status, 200)
        self.assertIn("1/3 = 0.3333", sample_page)
        self.assertIn("0.0615", sample_page)
        self.assertIn("0.7923", sample_page)

        # --- spans batch ---
        span_batch = self.import_batch(
            "week-spans",
            "label_studio",
            "classification",
            json.dumps(SPAN_TASKS).encode(),
            label_from_name="",
            annotator_map="",
        )
        spans = store.quality(span_batch)["original"]["span_agreement"]
        self.assertEqual(spans["tasks_compared"], 2)
        pair = spans["pairs"][0]
        self.assertEqual((pair["spans_a"], pair["spans_b"]), (4, 4))
        self.assertEqual(pair["exact"], 1)
        self.assertAlmostEqual(pair["partial_credit"], 14 / 15, places=9)
        self.assertEqual((pair["unmatched_a"], pair["unmatched_b"]), (1, 1))
        self.assertAlmostEqual(pair["exact_rate"] or 0, 0.25, places=9)
        self.assertAlmostEqual(pair["credited_rate"] or 0, 29 / 60, places=9)
        status, span_page = day.get(f"/batch/{span_batch}/disagreements")
        self.assertEqual(status, 200)
        self.assertIn("Text span agreement", span_page)
        self.assertIn("exact 1", span_page)
        self.assertIn("0.4833", span_page)

        # --- detection batch: IoU at the leader's threshold ---
        det_batch = self.import_batch(
            "week-boxes",
            "coco",
            "detection",
            json.dumps(COCO).encode(),
            label_set="",
        )
        self.post(
            f"/batch/{det_batch}/assign",
            {
                "labeler_id": [str(labelers["Sara"]), str(labelers["Omar"])],
                "overlap_count": "2",
            },
        )
        # COCO items carry the image id as external_id.
        omar_boxes = {
            "1": "car,0,0,10,10\ncar,35,30,10,10",
            "2": "dog,0,0,10,10\ncat,50,50,10,10",
        }
        pending = [
            a
            for a in store.assignments_for_labeler(labelers["Omar"])
            if a["batch_id"] == det_batch and a["status"] == "pending"
        ]
        self.assertEqual(len(pending), 2)
        for row in pending:
            self.post(
                f"/assignment/{row['id']}/submit",
                {"boxes": omar_boxes[row["external_id"]]},
            )
        report = store.box_agreement(det_batch, 0.5)
        self.assertEqual(
            (report["matched"], report["missing"], report["extra"]), (2, 1, 2)
        )
        self.assertAlmostEqual(report["mean_iou"] or 0, 1.0, places=9)
        report = store.box_agreement(det_batch, 0.3)
        self.assertEqual(
            (report["matched"], report["missing"], report["extra"]), (3, 0, 1)
        )
        self.assertAlmostEqual(report["mean_iou"] or 0, 7 / 9, places=9)
        status, boxes_page = day.get(f"/batch/{det_batch}/boxes?iou=0.5")
        self.assertEqual(status, 200)
        self.assertIn("Matched boxes: 2", boxes_page)
        self.assertIn("Missing boxes: 1", boxes_page)
        self.assertIn("Extra boxes: 2", boxes_page)
        status, boxes_csv = day.get(f"/batch/{det_batch}/boxes.csv?iou=0.3")
        self.assertEqual(status, 200)
        self.assertIn("matched", boxes_csv)

        # --- wages for the same two labelers, week's end ---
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
        for name, hours, rate in (("Sara", "12.5", "44"), ("Omar", "9.25", "40")):
            self.post(
                f"/wages/{statement_id}/entries",
                {
                    "labeler_id": str(labelers[name]),
                    "hours": hours,
                    "hourly_rate": rate,
                    "recorded_by": "QA lead",
                },
            )
        statement = store.get_wage_statement(statement_id)
        assert statement is not None
        self.assertEqual(statement["total_hours"], "21.75")
        self.assertEqual(statement["total_pay"], "920.00")
        status, raw, _ = day.request("GET", f"/wages/{statement_id}.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
        self.assertIn(["Sara", "12.5", "44", "EGP", "550.00", "42"], rows)
        self.assertIn(["Omar", "9.25", "40", "EGP", "370.00", "42"], rows)
        self.assertIn(["Total", "21.75", "", "EGP", "920.00", "42"], rows)


if __name__ == "__main__":
    unittest.main()
