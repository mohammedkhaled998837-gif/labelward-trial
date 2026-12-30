"""Published real files: Label Studio's own task
example and a verbatim COCO 2017 excerpt, plus derived-error copies.
Provenance and licenses: fixtures/real/README.md.
"""

import json
import pathlib
import unittest

from labelward import exporters
from labelward.import_common import ImportResult
from labelward.importers import parse_coco, parse_label_studio
from labelward.store import Store

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"


def read(name: str) -> str:
    return (FIXTURES / "real" / name).read_text(encoding="utf-8")


class RealLabelStudioTest(unittest.TestCase):
    def parse(self, name: str) -> ImportResult:
        return parse_label_studio(
            read(name),
            ["Moonwalker"],
            "detection",
            annotator_map={"10": "Sara"},
        )

    def test_published_single_task_example_imports_truthfully(self) -> None:
        result = self.parse("label-studio-task-format-example.json")
        self.assertEqual(result["errors"], [])
        self.assertEqual(
            (
                result["records_read"],
                result["records_rejected"],
                result["annotations_read"],
                result["annotations_imported"],
                result["annotations_rejected"],
            ),
            (1, 0, 1, 1, 0),
        )
        item = result["items"][0]
        ann = item["annotations"][0]
        self.assertEqual(ann["label"], "Moonwalker")
        self.assertEqual(ann["coord"], "percent")
        self.assertEqual(
            ann["bbox"],
            [50.8, 5.869797225186766, 12.4, 10.458911419423693],
        )
        # String annotation id carried as given, never coerced or dropped.
        self.assertEqual(ann["extra"]["source_annotation_id"], "1001")
        self.assertEqual(ann["extra"]["source"], "$image")
        self.assertEqual(ann["extra"]["rotation"], 0)
        # No original dimensions in the file: none invented.
        self.assertIsNone(item["width"])
        self.assertIsNone(item["height"])
        # result_count says 0 with one result present: distrusted, named.
        self.assertTrue(
            any("result_count" in w and "actual" in w for w in result["warnings"]),
            result["warnings"],
        )
        # Two predictions without id/completed_by: set aside, counted.
        self.assertTrue(
            any("2 model prediction(s)" in w for w in result["warnings"]),
            result["warnings"],
        )

    def test_percent_over_100_rejected_by_name_never_clamped(self) -> None:
        result = self.parse("label-studio-example-derived-error.json")
        self.assertEqual(result["items"], [])
        self.assertEqual(result["annotations_imported"], 0)
        self.assertEqual(result["records_rejected"], 1)
        joined = " ".join(result["errors"])
        self.assertIn("150.8", joined)
        self.assertIn("percent", joined)
        self.assertIn("record rejected", joined)


class RealCocoTest(unittest.TestCase):
    def parse(self, name: str) -> ImportResult:
        return parse_coco(read(name), None, "detection", existing_annotator="COCO")

    def test_published_excerpt_imports_whole(self) -> None:
        result = self.parse("coco-instances-val2017-excerpt.json")
        self.assertEqual(result["errors"], [])
        self.assertEqual(
            (
                result["records_read"],
                result["records_rejected"],
                result["annotations_read"],
                result["annotations_imported"],
                result["annotations_rejected"],
            ),
            (5, 0, 69, 69, 0),
        )
        self.assertEqual(len(result["labels_from_file"]), 80)
        first = result["items"][0]
        self.assertEqual(
            first["metadata"]["coco_url"],
            "http://images.cocodataset.org/val2017/000000397133.jpg",
        )
        self.assertIn("flickr_url", first["metadata"])
        # Datetime date_captured carried, date part read as YYYY-MM-DD.
        self.assertEqual(first["metadata"]["date_captured"], "2013-11-14 17:02:52")
        self.assertEqual(first["metadata"]["date_captured_iso"], "2013-11-14")
        anns = [a for item in result["items"] for a in item["annotations"]]
        rle = [a for a in anns if isinstance(a["extra"].get("segmentation"), dict)]
        self.assertTrue(rle)
        self.assertTrue(all(a["extra"]["iscrowd"] == 1 for a in rle))
        self.assertTrue(any("crowd annotation" in w for w in result["warnings"]))
        # Area carried as given (segmentation area), not width x height.
        by_id = {a["extra"]["source_annotation_id"]: a for a in anns}
        given = by_id[22328]
        self.assertEqual(given["extra"]["area"], 88.52115000000006)
        self.assertNotAlmostEqual(
            given["extra"]["area"], given["bbox"][2] * given["bbox"][3], places=2
        )

    def test_unknown_category_rejected_by_annotation_id_others_kept(self) -> None:
        result = self.parse("coco-excerpt-derived-error.json")
        self.assertEqual(result["annotations_read"], 69)
        self.assertEqual(result["annotations_imported"], 68)
        self.assertEqual(result["annotations_rejected"], 1)
        self.assertEqual(len(result["errors"]), 1)
        first_id = json.loads(read("coco-excerpt-derived-error.json"))["annotations"][
            0
        ]["id"]
        self.assertIn(str(first_id), result["errors"][0])
        self.assertIn("999999", result["errors"][0])

    def test_coco_delivery_carries_area_segmentation_iscrowd(self) -> None:
        result = self.parse("coco-instances-val2017-excerpt.json")
        store = Store(":memory:")
        batch_id, _ = store.create_batch_from_import(
            "COCO excerpt",
            "detection",
            None,
            "coco",
            result,
            box_coord="pixels",
        )
        # Accept every imported box set as final via adjudication of the
        # single existing annotator's work, then deliver COCO.
        quality = store.quality(batch_id)
        for state in quality["states"]:
            subs = state["all_submissions"]
            anns = subs[0]["annotations"] if subs else []
            self.assertTrue(anns)
            store.adjudicate(
                state["item"]["id"],
                anns,
                "Published boxes accepted as final for delivery check.",
                "QA lead",
            )
        delivery = exporters.make_delivery(
            store, batch_id, "coco", created_by="QA lead"
        )
        payload = json.loads(delivery["content"].decode("utf-8"))
        self.assertEqual(len(payload["annotations"]), 69)
        areas = {a["area"] for a in payload["annotations"]}
        self.assertIn(88.52115000000006, areas)
        self.assertTrue(
            any(
                isinstance(a["segmentation"], dict) and a["iscrowd"] == 1
                for a in payload["annotations"]
            )
        )
        self.assertTrue(
            any(
                a["segmentation"] and isinstance(a["segmentation"], list)
                for a in payload["annotations"]
            )
        )
        self.assertEqual(len(payload["categories"]), 80)
        store.close()


if __name__ == "__main__":
    unittest.main()
