"""Task 539: JSON type coercion defects from breaker 532.

Label Studio id/text were str()-coerced unnamed: id true stored as
'True' and collided with id "True", id 532.0 and 532 split into two
tasks, id [532] stored '[532]', text 53231/true stored as strings.
completed_by and was_cancelled are already type-strict; id, text,
image, choice values, and completed_by_name must be too, and the
same str() pattern in COCO (image id, category name, file_name,
annotation references) must not silently coerce either. A task id
is a string or a whole number (Label Studio writes numbers, other
exports write strings; 539 and "539" are one task); anything else
is refused by record naming the value, and nothing is stored under
a spelling the file never wrote.
"""

import json
import unittest
from collections.abc import Iterable
from typing import TypedDict

from labelward.importers import parse_coco, parse_label_studio


class ChoiceValue(TypedDict):
    choices: object


class ResultEntry(TypedDict):
    from_name: str
    type: str
    value: ChoiceValue


class Annotation(TypedDict, total=False):
    id: int
    completed_by: int
    result: list[ResultEntry]
    completed_by_name: object


class TaskData(TypedDict, total=False):
    text: object
    image: object


class TaskRecord(TypedDict):
    id: object
    data: TaskData
    annotations: list[Annotation]


LABELS = ["up539", "down539"]
MAP = {"5391": "Nour539"}


def ls(records: list[TaskRecord]) -> str:
    return json.dumps(records)


def task(
    record_id: object = 53901,
    text: object = "one539",
    choices: Iterable[object] = ("up539",),
    completed_by_name: object = None,
) -> TaskRecord:
    ann: Annotation = {
        "id": 1,
        "completed_by": 5391,
        "result": [
            {
                "from_name": "state",
                "type": "choices",
                "value": {"choices": list(choices)},
            }
        ],
    }
    if completed_by_name is not None:
        ann["completed_by_name"] = completed_by_name
    return {"id": record_id, "data": {"text": text}, "annotations": [ann]}


class LabelStudioIdTypeTest(unittest.TestCase):
    def test_bool_float_list_dict_ids_rejected_named(self) -> None:
        for bad in (True, 539.0, [539], {"a": 539}):
            result = parse_label_studio(
                ls([task(record_id=bad)]), LABELS, annotator_map=MAP
            )
            self.assertEqual(result["items"], [], bad)
            self.assertEqual(result["records_rejected"], 1, bad)
            self.assertTrue(
                any(
                    "record 1" in e and "id" in e and repr(bad) in e
                    for e in result["errors"]
                ),
                (bad, result["errors"]),
            )

    def test_bool_id_no_longer_collides_with_string_true(self) -> None:
        result = parse_label_studio(
            ls([task(record_id=True), task(record_id="True")]),
            LABELS,
            annotator_map=MAP,
        )
        self.assertEqual([i["external_id"] for i in result["items"]], ["True"])
        self.assertEqual(result["records_rejected"], 1)

    def test_int_and_string_ids_import_and_are_one_task(self) -> None:
        result = parse_label_studio(
            ls([task(record_id=539), task(record_id="T539")]), LABELS, annotator_map=MAP
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual([i["external_id"] for i in result["items"]], ["539", "T539"])
        duplicate = parse_label_studio(
            ls([task(record_id=539), task(record_id="539")]), LABELS, annotator_map=MAP
        )
        self.assertEqual(len(duplicate["items"]), 1)
        self.assertEqual(duplicate["records_rejected"], 1)
        self.assertTrue(
            any("duplicate" in e for e in duplicate["errors"]), duplicate["errors"]
        )


class LabelStudioFieldTypeTest(unittest.TestCase):
    def test_non_string_text_rejected_named(self) -> None:
        for bad in (53931, True, ["one539"]):
            result = parse_label_studio(ls([task(text=bad)]), LABELS, annotator_map=MAP)
            self.assertEqual(result["items"], [], bad)
            self.assertTrue(
                any("'text'" in e and repr(bad) in e for e in result["errors"]),
                (bad, result["errors"]),
            )

    def test_non_string_image_rejected_named(self) -> None:
        record = task()
        record["data"] = {"image": 539}
        result = parse_label_studio(ls([record]), LABELS, annotator_map=MAP)
        self.assertEqual(result["items"], [])
        self.assertTrue(
            any("'image'" in e and "539" in e for e in result["errors"]),
            result["errors"],
        )

    def test_non_string_choice_rejected_not_coerced(self) -> None:
        # Even when the label set literally contains "True", a JSON
        # boolean choice is not that label.
        result = parse_label_studio(
            ls([task(choices=(True,))]), ["True", "down539"], annotator_map=MAP
        )
        self.assertEqual(result["items"], [])
        self.assertTrue(
            any("True" in e and "choices" in e for e in result["errors"]),
            result["errors"],
        )

    def test_choices_string_is_not_iterated_by_character(self) -> None:
        record = task()
        record["annotations"][0]["result"][0]["value"]["choices"] = "up539"
        result = parse_label_studio(ls([record]), LABELS, annotator_map=MAP)
        self.assertEqual(result["items"], [])
        self.assertTrue(any("choices" in e for e in result["errors"]), result["errors"])

    def test_non_string_completed_by_name_rejected_named(self) -> None:
        result = parse_label_studio(
            ls([task(completed_by_name=539)]), LABELS, annotator_map=MAP
        )
        self.assertEqual(result["items"], [])
        self.assertTrue(
            any("completed_by_name" in e and "539" in e for e in result["errors"]),
            result["errors"],
        )


def coco(
    images: list[dict[str, object]],
    annotations: Iterable[dict[str, object]] = (),
    categories: Iterable[dict[str, object]] = (),
) -> str:
    return json.dumps(
        {
            "images": images,
            "annotations": list(annotations),
            "categories": list(categories),
        }
    )


class CocoTypeTest(unittest.TestCase):
    def test_bool_float_list_image_ids_rejected_named(self) -> None:
        for bad in (True, 539.0, [539]):
            result = parse_coco(coco([{"id": bad, "file_name": "a539.png"}]))
            self.assertEqual(result["items"], [], bad)
            self.assertTrue(
                any("image record 1" in e and repr(bad) in e for e in result["errors"]),
                (bad, result["errors"]),
            )

    def test_int_and_string_image_ids_import(self) -> None:
        result = parse_coco(
            coco(
                [
                    {"id": 539, "file_name": "a539.png"},
                    {"id": "T539", "file_name": "b539.png"},
                ]
            )
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual([i["external_id"] for i in result["items"]], ["539", "T539"])

    def test_non_string_file_name_rejected_named(self) -> None:
        result = parse_coco(coco([{"id": 539, "file_name": 539}]))
        self.assertEqual(result["items"], [])
        self.assertTrue(
            any("file_name" in e and "539" in e for e in result["errors"]),
            result["errors"],
        )

    def test_non_string_category_name_rejected_named(self) -> None:
        for bad in (True, 539):
            result = parse_coco(
                coco(
                    [{"id": 539, "file_name": "a539.png"}],
                    categories=[{"id": 1, "name": bad}],
                )
            )
            self.assertEqual(result["labels_from_file"], [], bad)
            self.assertTrue(
                any("category 1" in e and repr(bad) in e for e in result["errors"]),
                (bad, result["errors"]),
            )

    def test_bool_category_id_does_not_collide_with_one(self) -> None:
        result = parse_coco(
            coco(
                [{"id": 539, "file_name": "a539.png"}],
                categories=[{"id": True, "name": "up539"}],
            )
        )
        self.assertEqual(result["labels_from_file"], [])
        self.assertTrue(
            any("category 1" in e and "True" in e for e in result["errors"]),
            result["errors"],
        )

    def test_bool_and_float_annotation_references_rejected(self) -> None:
        base: dict[str, list[dict[str, object]]] = {
            "images": [{"id": 1, "file_name": "a539.png"}],
            "categories": [{"id": 1, "name": "up539"}],
        }
        for field, bad in (("image_id", True), ("category_id", 1.0), ("id", True)):
            ann: dict[str, object] = {
                "id": 9,
                "image_id": 1,
                "category_id": 1,
                "bbox": [0, 0, 5, 5],
            }
            ann[field] = bad
            result = parse_coco(
                coco(annotations=[ann], **base), existing_annotator="Nour539"
            )
            self.assertEqual(result["items"][0]["annotations"], [], (field, bad))
            self.assertTrue(
                any(field in e and repr(bad) in e for e in result["errors"]),
                (field, bad, result["errors"]),
            )


if __name__ == "__main__":
    unittest.main()
