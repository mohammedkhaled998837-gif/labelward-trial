"""Agreed five after corrected reimport, hand-calculated first.

COCO v1: Sara car[0,0,10,10] on images 1,2. Omar submits
car[5,0,10,10] on 1 (IoU 50/150=1/3) and car[0,0,10,10] on 2 (1).
Threshold 0.3: matched 2, mean 2/3.
COCO corrected: Sara's image-1 box is [5,0,10,10]. Omar resubmits
the same two boxes: IoU 1 and 1, matched 2, mean 1, items still 2.
Reimporting the corrected file byte-for-byte imports nothing.

Label Studio v1 spans (Sara vs Omar, 4 spans each): exact 1,
credited 37/84 (see test_span_agreement2882 worked example).
Corrected: Omar's spans become neg[10,15] and pos[0,4], both exact;
pos[20,24] vs neg[20,24] still unmatched. Exact 3, partial 0,
unmatched 1/1, exact and credited rates 6/8 = 0.75. Choices agree
on both tasks; task 2's span disagreement blocks its final until
the lead adjudicates it negative, then 2 finals.
Gold on the corrected batch: Sara 2/2, Omar 1/2.
Review sample size 2 seed 7 over 2 finals (census): 1 error of 2
reviewed = 0.5000, exact, no interval.
Wages: Sara 10h x 100 = 1000.00, Omar 5h x 80 = 400.00, total
15h / 1400.00. Nothing counts twice after either reimport.
"""

import json
import unittest
from collections.abc import Mapping
from typing import Any

from tests.http_helper import FieldValue, HttpDay


def coco(sara_first_box: list[int]) -> bytes:
    return json.dumps(
        {
            "images": [
                {"id": 1, "file_name": "a.jpg", "width": 100, "height": 100},
                {"id": 2, "file_name": "b.jpg", "width": 100, "height": 100},
            ],
            "categories": [{"id": 1, "name": "car", "supercategory": "vehicle"}],
            "annotations": [
                {
                    "id": 1,
                    "image_id": 1,
                    "category_id": 1,
                    "bbox": sara_first_box,
                    "area": 100.0,
                    "iscrowd": 0,
                    "segmentation": [],
                },
                {
                    "id": 2,
                    "image_id": 2,
                    "category_id": 1,
                    "bbox": [0, 0, 10, 10],
                    "area": 100.0,
                    "iscrowd": 0,
                    "segmentation": [],
                },
            ],
        }
    ).encode()


def span(label: str, start: int, end: int) -> dict[str, Any]:
    return {
        "type": "labels",
        "value": {"labels": [label], "start": start, "end": end, "text": "x"},
    }


def choice(label: str) -> dict[str, Any]:
    return {
        "id": f"c-{label}",
        "from_name": "sentiment",
        "to_name": "text",
        "type": "choices",
        "value": {"choices": [label]},
    }


def ls_file(corrected: bool) -> bytes:
    omar_t1 = [
        span("positive", 0, 5),
        span("negative", 10 if corrected else 12, 15 if corrected else 17),
    ]
    omar_t2 = [
        span("positive", 0 if corrected else 2, 4 if corrected else 6),
        span("negative", 20, 24),
    ]
    tasks = [
        {
            "id": 1,
            "data": {"text": "0123456789abcdefghij"},
            "annotations": [
                {
                    "completed_by_name": "Sara",
                    "result": [
                        choice("positive"),
                        span("positive", 0, 5),
                        span("negative", 10, 15),
                    ],
                },
                {"completed_by_name": "Omar", "result": [choice("positive"), *omar_t1]},
            ],
        },
        {
            "id": 2,
            "data": {"text": "0123456789abcdefghijklmnop"},
            "annotations": [
                {
                    "completed_by_name": "Sara",
                    "result": [
                        choice("negative"),
                        span("positive", 0, 4),
                        span("positive", 20, 24),
                    ],
                },
                {"completed_by_name": "Omar", "result": [choice("negative"), *omar_t2]},
            ],
        },
    ]
    return json.dumps(tasks).encode()


class WeekFiveImportTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def post(
        self, path: str, fields: Mapping[str, FieldValue], referer: str = "/"
    ) -> str:
        status, _, location = self.day.post_form(path, fields, referer=referer)
        self.assertEqual(status, 303, path)
        self.assertNotIn("err=", location or "", f"{path} {location}")
        return location or ""

    def import_coco(self, name: str, raw: bytes) -> tuple[int, str | None]:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": name,
                "format": "coco",
                "task_type": "detection",
                "label_set": "",
                "encoding": "utf-8",
                "existing_annotator": "Sara",
                "box_coord": "pixels",
                "date_order": "unambiguous",
            },
            "batch_file",
            "coco.json",
            raw,
        )
        return status, location

    def import_ls(self, name: str, raw: bytes) -> tuple[int, str | None]:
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
                "label_from_name": "",
                "date_field": "",
                "annotator_map": "",
                "date_order": "unambiguous",
            },
            "batch_file",
            "ls.json",
            raw,
        )
        return status, location

    def batch(self, name: str) -> int:
        return int(
            next(b["id"] for b in self.store.list_batches() if b["name"] == name)
        )

    def labeler(self, name: str) -> int:
        return int(
            next(e["id"] for e in self.store.list_labelers() if e["name"] == name)
        )

    def omar_boxes(self, batch_id: int) -> None:
        self.post(
            f"/batch/{batch_id}/assign",
            {
                "labeler_id": [str(self.labeler("Sara")), str(self.labeler("Omar"))],
                "overlap_count": "2",
            },
            f"/batch/{batch_id}",
        )
        boxes = {
            "1": [{"label": "car", "bbox": [5, 0, 10, 10], "coord": "pixels"}],
            "2": [{"label": "car", "bbox": [0, 0, 10, 10], "coord": "pixels"}],
        }
        for assignment in self.store.assignments_for_labeler(self.labeler("Omar")):
            if assignment["batch_id"] == batch_id and assignment["status"] == "pending":
                self.store.submit(assignment["id"], boxes[assignment["external_id"]])

    def test_five_recompute_after_corrected_reimport(self) -> None:
        day, store = self.day, self.store
        self.post("/labelers", {"name": "Omar"}, "/labelers")

        # 1. IoU: original COCO, then corrected COCO.
        status, location = self.import_coco("coco-v1", coco([0, 0, 10, 10]))
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        v1 = self.batch("coco-v1")
        self.omar_boxes(v1)
        report = store.box_agreement(v1, 0.3)
        self.assertEqual(
            (report["matched"], report["missing"], report["extra"]), (2, 0, 0)
        )
        self.assertAlmostEqual(report["mean_iou"] or 0, 2 / 3)

        corrected = coco([5, 0, 10, 10])
        status, location = self.import_coco("coco-corrected", corrected)
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        fixed = self.batch("coco-corrected")
        self.assertEqual(len(store.list_items(fixed)), 2)
        self.omar_boxes(fixed)
        report = store.box_agreement(fixed, 0.3)
        self.assertEqual(
            (report["matched"], report["missing"], report["extra"]), (2, 0, 0)
        )
        self.assertEqual(report["mean_iou"], 1.0)
        status, page = day.get(f"/batch/{fixed}/boxes?iou=0.3")
        self.assertEqual(status, 200)
        self.assertIn("Matched boxes: 2", page)

        # Same corrected file again: nothing imported, counts unchanged.
        before = len(store.list_batches())
        status, location = self.import_coco("coco-again", corrected)
        self.assertEqual(status, 303, location)
        self.assertEqual(len(store.list_batches()), before)
        self.assertEqual(store.box_agreement(fixed, 0.3)["mean_iou"], 1.0)

        # 2. Spans: original LS, then corrected LS.
        status, location = self.import_ls("ls-v1", ls_file(False))
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        spans = store.quality(self.batch("ls-v1"))["original"]["span_agreement"]
        self.assertEqual(spans["pairs"][0]["exact"], 1)
        self.assertAlmostEqual(spans["pairs"][0]["credited_rate"] or 0, 37 / 84)

        status, location = self.import_ls("ls-corrected", ls_file(True))
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        ls_fixed = self.batch("ls-corrected")
        self.assertEqual(len(store.list_items(ls_fixed)), 2)
        spans = store.quality(ls_fixed)["original"]["span_agreement"]
        pair = spans["pairs"][0]
        self.assertEqual((pair["spans_a"], pair["spans_b"]), (4, 4))
        self.assertEqual((pair["exact"], pair["partial_pairs"]), (3, 0))
        self.assertEqual((pair["unmatched_a"], pair["unmatched_b"]), (1, 1))
        self.assertAlmostEqual(pair["exact_rate"] or 0, 0.75)
        self.assertAlmostEqual(pair["credited_rate"] or 0, 0.75)
        status, page = day.get(f"/batch/{ls_fixed}/disagreements")
        self.assertEqual(status, 200)
        self.assertIn("exact 3", page)
        self.assertIn("0.7500", page)

        # Same corrected LS file again imports nothing either.
        before = len(store.list_batches())
        status, location = self.import_ls("ls-again", ls_file(True))
        self.assertEqual(status, 303, location)
        self.assertEqual(len(store.list_batches()), before)
        self.assertEqual(len(store.list_items(ls_fixed)), 2)

        # 3. Gold on the corrected batch.
        result = store.import_gold_csv(
            ls_fixed,
            b"external_id,text,expected_label\n"
            b"G1,gold one,positive\nG2,gold two,negative\n",
            "QA lead",
        )
        self.assertEqual(result["added"], 2)
        store.assign_gold(
            ls_fixed, [self.labeler("Sara"), self.labeler("Omar")], "QA lead"
        )
        answers = {
            "Sara": {"G1": "positive", "G2": "negative"},
            "Omar": {"G1": "positive", "G2": "positive"},
        }
        for name, by_ext in answers.items():
            for assignment in store.assignments_for_labeler(self.labeler(name)):
                if (
                    assignment["batch_id"] == ls_fixed
                    and assignment["external_id"] in by_ext
                ):
                    self.post(
                        f"/assignment/{assignment['id']}/submit",
                        {"label": by_ext[assignment["external_id"]]},
                    )
        scores = {g["labeler_name"]: g for g in store.gold_scores(ls_fixed)}
        self.assertEqual(
            (scores["Sara"]["correct"], scores["Sara"]["answered"]), (2, 2)
        )
        self.assertEqual(
            (scores["Omar"]["correct"], scores["Omar"]["answered"]), (1, 2)
        )
        self.assertEqual(len(store.list_items(ls_fixed)), 2)

        # 4. Review sample over the corrected batch's 2 finals (census).
        task2 = next(i for i in store.list_items(ls_fixed) if i["external_id"] == "2")
        self.post(
            f"/item/{task2['id']}/adjudicate",
            {
                "final_label": "negative",
                "reason": "Span disagreement reviewed.",
                "adjudicator": "QA lead",
            },
            f"/item/{task2['id']}",
        )
        self.post(
            f"/batch/{ls_fixed}/review-sample",
            {"size": "2", "seed": "7", "confidence": "95", "drawn_by": "QA lead"},
            f"/batch/{ls_fixed}/review-sample",
        )
        sample = store.list_review_samples(ls_fixed)[-1]
        sample_id = sample["id"]
        full = store.get_review_sample(sample_id)
        assert full is not None
        self.assertEqual((full["population"], full["size"]), (2, 2))
        for index, row in enumerate(full["items"]):
            self.post(
                f"/batch/{ls_fixed}/review-sample/{sample_id}/verdict",
                {
                    "item_id": str(row["item_id"]),
                    "verdict": "error" if index == 0 else "correct",
                    "reviewer": "QA lead",
                    "note": "Wrong." if index == 0 else "",
                },
                f"/batch/{ls_fixed}/review-sample",
            )
        status, page = day.get(f"/batch/{ls_fixed}/review-sample")
        self.assertEqual(status, 200)
        self.assertIn("1/2 = 0.5000", page)

        # 5. Wages.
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
        for name, hours, rate in (("Sara", "10", "100"), ("Omar", "5", "80")):
            self.post(
                f"/wages/{statement_id}/entries",
                {
                    "labeler_id": str(self.labeler(name)),
                    "hours": hours,
                    "hourly_rate": rate,
                    "recorded_by": "QA lead",
                },
                f"/wages/{statement_id}",
            )
        status, page = day.get(f"/wages/{statement_id}")
        self.assertEqual(status, 200)
        self.assertIn("1000.00", page)
        self.assertIn("400.00", page)
        self.assertIn("1400.00", page)


if __name__ == "__main__":
    unittest.main()
