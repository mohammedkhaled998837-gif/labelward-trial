"""One field-reading rule across the import formats, table-driven.

Every imported field is read the same way whichever file carries it:
absent and null stay absent, a present value must be the type the
format writes (text, whole number, finite number, boolean, list of
objects), blank text and control characters are refused naming the
field, and a clean value the batch does not store is set aside in
one named warning instead of dropped in silence. Each row below is
one field in one state; the hand count for every row is the same:
a refused row reads 1 record, imports 0, rejects 1, and names the
field; a clean row imports its 1 record with no error.
"""

import copy
import json
import unittest
from collections.abc import Callable

from labelward.import_common import ImportResult
from labelward.importers import parse_coco, parse_csv, parse_label_studio

LABELS = ["positive", "negative"]
NAMES = {"1": "Sara", "2": "Omar"}
ESC = "\x1b"


def ls_record() -> dict[str, object]:
    return {
        "id": 1,
        "data": {"text": "a task"},
        "annotations": [
            {
                "completed_by": 1,
                "result": [{"type": "choices", "value": {"choices": ["positive"]}}],
            }
        ],
    }


def ls_ann(record: dict[str, object]) -> dict[str, object]:
    annotations = record["annotations"]
    assert isinstance(annotations, list)
    ann = annotations[0]
    assert isinstance(ann, dict)
    return ann


def ls_result(record: dict[str, object]) -> dict[str, object]:
    results = ls_ann(record)["result"]
    assert isinstance(results, list)
    result = results[0]
    assert isinstance(result, dict)
    return result


def parse_ls(record: dict[str, object]) -> ImportResult:
    return parse_label_studio(json.dumps([record]), LABELS, annotator_map=NAMES)


def coco_file() -> dict[str, object]:
    return {
        "images": [{"id": 1, "file_name": "a.jpg", "width": 100, "height": 80}],
        "annotations": [
            {
                "id": 1,
                "image_id": 1,
                "category_id": 1,
                "bbox": [0, 0, 10, 10],
                "area": 100,
                "iscrowd": 0,
            }
        ],
        "categories": [{"id": 1, "name": "positive"}],
    }


def parse_coco_file(data: dict[str, object]) -> ImportResult:
    return parse_coco(json.dumps(data), ["positive"], existing_annotator="Sara")


# (name, mutate, error substring or None, warning substring or None)
LsRow = tuple[str, Callable[[dict[str, object]], None], str | None, str | None]
CocoRow = tuple[str, Callable[[dict[str, object]], None], str | None, str | None]


def set_ann(field: str, value: object) -> Callable[[dict[str, object]], None]:
    return lambda record: ls_ann(record).__setitem__(field, value)


def set_record(field: str, value: object) -> Callable[[dict[str, object]], None]:
    return lambda record: record.__setitem__(field, value)


def set_result(field: str, value: object) -> Callable[[dict[str, object]], None]:
    return lambda record: ls_result(record).__setitem__(field, value)


LS_ROWS: list[LsRow] = [
    ("lead_time absent", lambda r: None, None, None),
    ("lead_time null", set_ann("lead_time", None), None, None),
    ("lead_time clean", set_ann("lead_time", 12.5), None, None),
    ("lead_time negative", set_ann("lead_time", -1), "lead_time", None),
    ("lead_time text", set_ann("lead_time", "12"), "lead_time", None),
    ("lead_time boolean", set_ann("lead_time", True), "lead_time", None),
    ("created_at clean", set_record("created_at", "2026-12-01"), None, None),
    ("created_at number", set_record("created_at", 42), "created_at", None),
    ("created_at blank", set_record("created_at", "  "), "created_at is blank", None),
    (
        "created_at control",
        set_record("created_at", f"2026{ESC}"),
        "U+001B",
        None,
    ),
    ("project number", set_record("project", 7), None, None),
    ("project text", set_record("project", "p1"), None, None),
    ("project boolean", set_record("project", True), "project", None),
    ("project blank", set_record("project", " "), "project is blank", None),
    ("project float", set_record("project", 1.5), "project", None),
    (
        "ground_truth text",
        set_ann("ground_truth", "yes"),
        "ground_truth",
        None,
    ),
    (
        "predictions not list",
        set_record("predictions", "x"),
        "predictions is not a list",
        None,
    ),
    (
        "predictions entry not object",
        set_record("predictions", [42]),
        "predictions entry 1",
        None,
    ),
    (
        "predictions clean set aside",
        set_record("predictions", [{"model": "m"}]),
        None,
        "1 model prediction(s)",
    ),
    ("predictions null", set_record("predictions", None), None, None),
    (
        "drafts entry not object",
        set_record("drafts", ["x"]),
        "drafts entry 1",
        None,
    ),
    (
        "drafts clean set aside",
        set_record("drafts", [{"result": []}]),
        None,
        "1 draft(s)",
    ),
    ("result source clean", set_result("source", "manual"), None, None),
    ("result source number", set_result("source", 42), "result source", None),
    (
        "result source blank",
        set_result("source", " "),
        "result source is blank",
        None,
    ),
    (
        "result source control",
        set_result("source", f"man{ESC}ual"),
        "U+001B",
        None,
    ),
    ("from_name clean", set_result("from_name", "label"), None, None),
    ("from_name number", set_result("from_name", 42), "from_name", None),
    ("from_name blank", set_result("from_name", ""), "from_name is blank", None),
    ("annotation id text", set_ann("id", "a1"), None, None),
    ("annotation id float", set_ann("id", 1.5), "annotation id", None),
    ("annotation id blank", set_ann("id", " "), "annotation id is blank", None),
    (
        "annotation extra clean set aside",
        set_ann("parent_prediction", 41),
        None,
        "1 annotation(s) carried extra fields",
    ),
    ("annotation extra null quiet", set_ann("parent_prediction", None), None, None),
    (
        "annotation extra control",
        set_ann("note", f"bad{ESC}note"),
        "note",
        None,
    ),
    (
        "annotation extra nested control",
        set_ann("tags", ["ok", "bad\x7f"]),
        "tags[2]",
        None,
    ),
]


def coco_section(
    section: str, field: str, value: object
) -> Callable[[dict[str, object]], None]:
    def mutate(data: dict[str, object]) -> None:
        entries = data[section]
        assert isinstance(entries, list)
        entry = entries[0]
        assert isinstance(entry, dict)
        if value is _DELETE:
            entry.pop(field, None)
        else:
            entry[field] = value

    return mutate


class _Delete:
    pass


_DELETE = _Delete()


def _no_dimensions(data: dict[str, object]) -> None:
    coco_section("images", "width", _DELETE)(data)
    coco_section("images", "height", _DELETE)(data)


COCO_ROWS: list[CocoRow] = [
    ("clean", lambda d: None, None, None),
    (
        "supercategory clean set aside",
        coco_section("categories", "supercategory", "thing"),
        None,
        "supercategorie(s)",
    ),
    (
        "supercategory blank quiet",
        coco_section("categories", "supercategory", ""),
        None,
        None,
    ),
    (
        "supercategory number",
        coco_section("categories", "supercategory", 42),
        "supercategory",
        None,
    ),
    (
        "supercategory control",
        coco_section("categories", "supercategory", f"th{ESC}ing"),
        "U+001B",
        None,
    ),
    (
        "category name control",
        coco_section("categories", "name", f"pos{ESC}itive"),
        "category name",
        None,
    ),
    (
        "file_name control",
        coco_section("images", "file_name", f"a{ESC}.jpg"),
        "file_name",
        None,
    ),
    (
        "file_name blank",
        coco_section("images", "file_name", "  "),
        "file_name is blank",
        None,
    ),
    (
        "width text",
        coco_section("images", "width", "100"),
        "width",
        None,
    ),
    (
        "width zero",
        coco_section("images", "width", 0),
        "width",
        None,
    ),
    (
        "lone width",
        coco_section("images", "height", _DELETE),
        "has no height",
        None,
    ),
    ("no dimensions", _no_dimensions, None, None),
    ("license clean", coco_section("images", "license", 1), None, None),
    (
        "license text",
        coco_section("images", "license", "1"),
        "license",
        None,
    ),
    (
        "date_captured blank",
        coco_section("images", "date_captured", " "),
        "date_captured is blank",
        None,
    ),
    (
        "date_captured number",
        coco_section("images", "date_captured", 42),
        "date_captured",
        None,
    ),
    (
        "iscrowd text",
        coco_section("annotations", "iscrowd", "0"),
        "iscrowd",
        None,
    ),
    (
        "iscrowd two",
        coco_section("annotations", "iscrowd", 2),
        "iscrowd",
        None,
    ),
    (
        "iscrowd one warns",
        coco_section("annotations", "iscrowd", 1),
        None,
        "crowd annotation",
    ),
    (
        "area negative",
        coco_section("annotations", "area", -5),
        "area",
        None,
    ),
    (
        "area text",
        coco_section("annotations", "area", "100"),
        "area",
        None,
    ),
    (
        "annotation extra clean set aside",
        coco_section("annotations", "score", 0.9),
        None,
        "extra fields that were set aside",
    ),
    (
        "annotation extra control",
        coco_section("annotations", "note", f"bad{ESC}"),
        "note",
        None,
    ),
    (
        "info clean set aside",
        lambda d: d.__setitem__("info", {"description": "x"}),
        None,
        "info section",
    ),
    (
        "info not object",
        lambda d: d.__setitem__("info", []),
        "info",
        None,
    ),
    (
        "licenses clean set aside",
        lambda d: d.__setitem__("licenses", [{"id": 1, "name": "x"}]),
        None,
        "1 license",
    ),
    (
        "licenses entry not object",
        lambda d: d.__setitem__("licenses", [42]),
        "licenses[1]",
        None,
    ),
    (
        "licenses not list",
        lambda d: d.__setitem__("licenses", {}),
        "licenses",
        None,
    ),
]

CSV_ROWS: list[tuple[str, str, str | None]] = [
    ("clean", "id,text,label,annotator\n1,hello,positive,Sara\n", None),
    ("semicolon", "id;text;label;annotator\n1;hello;positive;Sara\n", None),
    (
        "blank header",
        "id,text,,annotator\n1,hello,positive,Sara\n",
        "blank header name",
    ),
    (
        "control header",
        f"id,te{ESC}xt,label,annotator\n1,hello,positive,Sara\n",
        "U+001B",
    ),
    (
        "label cell control",
        f"id,text,label,annotator\n1,hello,pos{ESC}itive,Sara\n",
        "label contains control",
    ),
    (
        "text cell control",
        f"id,text,label,annotator\n1,hel{ESC}lo,positive,Sara\n",
        "text cell carries control",
    ),
    (
        "id cell control",
        f"id,text,label,annotator\n1{ESC},hello,positive,Sara\n",
        "id cell carries control",
    ),
    (
        "metadata cell control",
        f"id,text,label,annotator,note\n1,hello,positive,Sara,bad{ESC}\n",
        "note cell carries control",
    ),
    (
        "short row",
        "id,text,label,annotator\n1,hello\n",
        "row has 2 fields",
    ),
    (
        "extra fields row",
        "id,text,label,annotator\n1,hello,positive,Sara,extra\n",
        "row has 5 fields",
    ),
    (
        "written empty trailing cells",
        "id,text,label,annotator\n1,hello,,\n",
        None,
    ),
]


class FieldRuleTableTest(unittest.TestCase):
    def check(
        self,
        result: ImportResult,
        error: str | None,
        warning: str | None,
    ) -> None:
        if error is None:
            self.assertEqual(result["errors"], [])
            self.assertEqual(len(result["items"]), 1)
        else:
            # A refused field rejects its record (Label Studio, CSV)
            # or its annotation (COCO keeps the image); either way
            # no annotation from the row is imported.
            self.assertEqual(result["annotations_imported"], 0)
            self.assertIn(error, " ".join(result["errors"]))
        if warning is not None:
            self.assertTrue(
                any(warning in w for w in result["warnings"]),
                result["warnings"],
            )

    def test_label_studio_rows(self) -> None:
        for name, mutate, error, warning in LS_ROWS:
            with self.subTest(row=name):
                record = copy.deepcopy(ls_record())
                mutate(record)
                self.check(parse_ls(record), error, warning)

    def test_coco_rows(self) -> None:
        for name, mutate, error, warning in COCO_ROWS:
            with self.subTest(row=name):
                data = copy.deepcopy(coco_file())
                mutate(data)
                self.check(parse_coco_file(data), error, warning)

    def test_csv_rows(self) -> None:
        for name, content, error in CSV_ROWS:
            with self.subTest(row=name):
                self.check(parse_csv(content, LABELS), error, None)


if __name__ == "__main__":
    unittest.main()
