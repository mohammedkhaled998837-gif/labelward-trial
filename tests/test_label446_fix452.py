"""Import label and task identity guards.

1. Import label-set identity is canonical (NFC, zero-width removed,
   case-insensitive) like instruction-set labels and add/rename
   label: Yes452 / YES452 / Yes+ZWSP+452 in one label set are one
   label, refused naming the existing spelling, 0 imported. An
   annotation spelled as a look-alike of a set label resolves to the
   stored spelling, so agreement/finals never split by spelling.
2. External-id identity within one file is canonical the same way:
   T452 / t452 / T+ZWSP+452 are one task; the first imports, the
   look-alikes are rejected by line/record as duplicates naming the
   first spelling, never counted as extra tasks.
3. A label over 300 characters (the add/rename label limit) is
   refused naming its length and the limit, 0 imported; a label at
   exactly 300 is stored whole. COCO category names get the same
   identity and limit checks.
"""

import json
import unittest

from labelward.import_common import ImportResult
from labelward.importers import parse_coco, parse_csv, parse_label_studio
from labelward.store import Store, StoreError

ZW = "\u200b"


def csv_batch(
    store: Store, name: str, label_set: list[str], content: str
) -> tuple[tuple[int | None, int], ImportResult]:
    result = parse_csv(content, label_set)
    return store.create_batch_from_import(
        name, "classification", label_set, "csv", result
    ), result


class LabelIdentity452Test(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)

    def test_lookalike_labels_in_import_set_refused(self) -> None:
        content = "id,text,label,annotator\nA452,one,Yes452,Nour452\n"
        for label_set in (
            ["Yes452", "YES452", "No452"],
            ["Yes452", f"Yes{ZW}452", "No452"],
            ["Caf\u00e9452", "Cafe\u0301452", "No452"],
        ):
            with self.assertRaises(StoreError) as ctx:
                csv_batch(self.store, "identity452", label_set, content)
            self.assertIn(
                "Yes452" if "Yes452" in label_set else "Caf\u00e9452",
                str(ctx.exception),
            )
            self.assertIn("0 imported", str(ctx.exception))
        self.assertEqual(self.store.list_batches(), [])

    def test_annotation_lookalike_resolves_to_stored_label(self) -> None:
        content = (
            "id,text,label,annotator\n"
            "A452,one,YES452,Nour452\n"
            f"B452,two,Yes{ZW}452,Karim452\n"
            "C452,three,No452,Nour452\n"
        )
        (batch_id, _), result = csv_batch(
            self.store, "resolve452", ["Yes452", "No452"], content
        )
        self.assertEqual(result["errors"], [])
        batch = self.store.get_batch(batch_id)
        self.assertEqual(batch["label_set"], ["Yes452", "No452"])
        labels = [
            ann["label"] for item in result["items"] for ann in item["annotations"]
        ]
        self.assertEqual(labels, ["Yes452", "Yes452", "No452"])

    def test_huge_label_refused_named_and_limit_stored(self) -> None:
        huge = "L" + "x" * 100446
        content = f"id,text,label,annotator\nH452,one,{huge},Nour452\n"
        with self.assertRaises(StoreError) as ctx:
            csv_batch(self.store, "huge452", [huge, "No452"], content)
        self.assertIn(str(len(huge)), str(ctx.exception))
        self.assertIn("300", str(ctx.exception))
        self.assertEqual(self.store.list_batches(), [])
        at_limit = "y" * 300
        content = f"id,text,label,annotator\nH452,one,{at_limit},Nour452\n"
        (batch_id, _), _ = csv_batch(
            self.store, "limit452", [at_limit, "No452"], content
        )
        self.assertEqual(
            self.store.get_batch(batch_id)["label_set"], [at_limit, "No452"]
        )

    def test_instruction_set_huge_label_refused(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            self.store.create_instruction_set(
                "guide452", ["z" * 301, "No452"], "text452", "Lead452"
            )
        self.assertIn("301", str(ctx.exception))
        self.assertIn("300", str(ctx.exception))


class ExternalIdIdentity452Test(unittest.TestCase):
    def test_csv_lookalike_ids_one_task_rest_rejected_by_line(self) -> None:
        content = (
            "id,text,label,annotator\n"
            "T452,one,Yes452,Nour452\n"
            "t452,two,Yes452,Nour452\n"
            f"T{ZW}452,three,Yes452,Nour452\n"
            "U452,four,No452,Nour452\n"
        )
        result = parse_csv(content, ["Yes452", "No452"])
        self.assertEqual([i["external_id"] for i in result["items"]], ["T452", "U452"])
        self.assertEqual(result["records_read"], 4)
        self.assertEqual(result["records_rejected"], 2)
        joined = "\n".join(result["errors"])
        self.assertIn("line 3", joined)
        self.assertIn("line 4", joined)
        self.assertIn("T452", joined)

    def test_label_studio_lookalike_ids_rejected(self) -> None:
        def task(tid: str) -> dict[str, object]:
            return {"id": tid, "data": {"text": "x452"}, "annotations": []}

        content = json.dumps([task("T452"), task("t452"), task(f"T{ZW}452")])
        result = parse_label_studio(content, ["Yes452", "No452"])
        self.assertEqual([i["external_id"] for i in result["items"]], ["T452"])
        self.assertEqual(result["records_rejected"], 2)
        self.assertIn("T452", "\n".join(result["errors"]))

    def test_coco_lookalike_image_ids_and_categories(self) -> None:
        content = json.dumps(
            {
                "images": [
                    {"id": "T452", "file_name": "a452.jpg"},
                    {"id": "t452", "file_name": "b452.jpg"},
                ],
                "annotations": [],
                "categories": [
                    {"id": 1, "name": "Yes452"},
                    {"id": 2, "name": "YES452"},
                ],
            }
        )
        result = parse_coco(content)
        self.assertEqual([i["external_id"] for i in result["items"]], ["T452"])
        joined = "\n".join(result["errors"])
        self.assertIn("T452", joined)
        self.assertIn("Yes452", joined)
        self.assertEqual(result["labels_from_file"], ["Yes452"])

    def test_coco_huge_category_refused_named(self) -> None:
        huge = "c" * 301
        content = json.dumps(
            {
                "images": [{"id": 1, "file_name": "a452.jpg"}],
                "annotations": [],
                "categories": [{"id": 1, "name": huge}],
            }
        )
        result = parse_coco(content)
        self.assertEqual(result["labels_from_file"], [])
        joined = "\n".join(result["errors"])
        self.assertIn("301", joined)
        self.assertIn("300", joined)


if __name__ == "__main__":
    unittest.main()
