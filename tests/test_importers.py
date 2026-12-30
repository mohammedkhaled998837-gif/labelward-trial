import json
import pathlib
import unittest

from labelward.importers import parse_coco, parse_csv, parse_label_studio, read_date

LABELS = ["positive", "negative", "neutral"]
NAMES = {"11": "سارة", "12": "عمر"}
FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"


def fixture(path: str) -> str:
    return (FIXTURES / path).read_text(encoding="utf-8")


class DateReadingTest(unittest.TestCase):
    def test_iso_and_unambiguous_slash_dates(self) -> None:
        self.assertEqual(read_date("2026-12-20"), ("2026-12-20", "YYYY-MM-DD"))
        self.assertEqual(read_date("20/12/2026"), ("2026-12-20", "DD/MM/YYYY"))
        self.assertEqual(read_date("12/20/2026"), ("2026-12-20", "MM/DD/YYYY"))

    def test_ambiguous_slash_date_is_not_guessed(self) -> None:
        with self.assertRaises(ValueError):
            read_date("05/06/2026")
        iso, _ = read_date("05/06/2026", "day_first")
        self.assertEqual(iso, "2026-06-05")

    def test_impossible_date(self) -> None:
        with self.assertRaises(ValueError):
            read_date("2026-13-40")


class LabelStudioFixtureTest(unittest.TestCase):
    def test_clean_fixture(self) -> None:
        result = parse_label_studio(
            fixture("clean/label-studio-export.json"),
            LABELS,
            annotator_map=NAMES,
            date_field="received_date",
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["records_read"], 12)
        self.assertEqual(len(result["items"]), 12)
        self.assertEqual(result["annotations_imported"], 22)
        self.assertEqual(result["annotations_cancelled"], 1)
        task12 = result["items"][11]
        cancelled = [a for a in task12["annotations"] if a["cancelled"]]
        self.assertEqual(len(cancelled), 1)
        self.assertEqual(cancelled[0]["annotator"], "سارة")
        # Both date formats normalized, originals kept.
        self.assertEqual(result["items"][0]["metadata"]["received_date"], "2026-12-20")
        self.assertEqual(result["items"][1]["metadata"]["received_date"], "20/12/2026")
        self.assertEqual(
            result["items"][1]["metadata"]["received_date_iso"], "2026-12-20"
        )

    def test_dirty_fixture_every_error_at_once(self) -> None:
        result = parse_label_studio(
            fixture("dirty/label-studio-dirty.json"),
            LABELS,
            annotator_map=NAMES,
            date_field="received_date",
        )
        self.assertEqual(result["records_read"], 10)
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(result["records_rejected"], 8)
        self.assertEqual(len(result["errors"]), 8)
        joined = "\n".join(result["errors"])
        for fragment in (
            "record 2",
            "duplicate task id",
            "record 3",
            "no text",
            "record 4",
            "'angry' is not in the batch label set",
            "record 5",
            "missing completed_by",
            "record 6",
            "missing task id",
            "record 7",
            "choices is empty",
            "record 8",
            "record 9",
            "not a user ID number",
        ):
            self.assertIn(fragment, joined)

    def test_unnamed_labeler_id_is_an_error_not_an_invented_name(self) -> None:
        content = json.dumps(
            [
                {
                    "id": 1,
                    "data": {"text": "hello"},
                    "annotations": [
                        {
                            "completed_by": 99,
                            "result": [
                                {"type": "choices", "value": {"choices": ["positive"]}}
                            ],
                        }
                    ],
                }
            ]
        )
        result = parse_label_studio(content, LABELS, annotator_map=NAMES)
        self.assertEqual(result["items"], [])
        self.assertIn("completed_by 99 has no name", result["errors"][0])

    def test_empty_broken_and_wrong_shape(self) -> None:
        for path in ("dirty/empty.json", "dirty/broken.json"):
            result = parse_label_studio(fixture(path), LABELS, annotator_map=NAMES)
            self.assertEqual(result["items"], [], path)
            self.assertTrue(result["errors"], path)
            self.assertIn("nothing was imported", " ".join(result["errors"]))
        result = parse_label_studio("", LABELS)
        self.assertEqual(result["items"], [])
        self.assertTrue(result["errors"])

    def test_rectanglelabels_percent_box(self) -> None:
        content = json.dumps(
            [
                {
                    "id": 9,
                    "data": {"image": "cat.jpg"},
                    "annotations": [
                        {
                            "completed_by": 11,
                            "result": [
                                {
                                    "type": "rectanglelabels",
                                    "original_width": 800,
                                    "original_height": 600,
                                    "value": {
                                        "x": 10,
                                        "y": 20,
                                        "width": 30,
                                        "height": 40,
                                        "rectanglelabels": ["cat"],
                                    },
                                }
                            ],
                        }
                    ],
                }
            ]
        )
        result = parse_label_studio(
            content, ["cat", "dog"], "detection", annotator_map=NAMES
        )
        self.assertEqual(result["errors"], [])
        ann = result["items"][0]["annotations"][0]
        self.assertEqual(ann["bbox"], [10.0, 20.0, 30.0, 40.0])
        self.assertEqual(ann["coord"], "percent")
        self.assertEqual(ann["annotator"], "سارة")


class CocoFixtureTest(unittest.TestCase):
    def test_clean_fixture(self) -> None:
        result = parse_coco(fixture("clean/coco.json"), existing_annotator="سارة")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["labels_from_file"], ["person", "car", "bicycle"])
        self.assertEqual(len(result["items"]), 3)
        self.assertEqual(result["annotations_imported"], 5)
        self.assertEqual(result["items"][1]["image"], "شارع-002.jpg")
        self.assertEqual(
            result["items"][1]["metadata"]["date_captured_iso"], "2026-12-21"
        )

    def test_dirty_fixture_every_error_at_once(self) -> None:
        result = parse_coco(fixture("dirty/coco-dirty.json"), existing_annotator="سارة")
        self.assertEqual(result["records_read"], 4)
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(result["records_rejected"], 2)
        self.assertEqual(result["annotations_read"], 7)
        self.assertEqual(result["annotations_imported"], 1)
        self.assertEqual(result["annotations_rejected"], 6)
        self.assertEqual(len(result["errors"]), 8)
        joined = "\n".join(result["errors"])
        for fragment in (
            "duplicate image id",
            "missing file_name",
            "image_id 99",
            "category_id 77",
            "malformed box",
            "runs past the image edge",
            "missing bbox",
        ):
            self.assertIn(fragment, joined)

    def test_annotations_need_a_named_annotator(self) -> None:
        result = parse_coco(fixture("clean/coco.json"))
        self.assertEqual(result["annotations_imported"], 0)
        self.assertIn(
            "name who made the existing annotations", "\n".join(result["errors"])
        )


CSV_COLUMNS = {
    "id": "task_id",
    "text": "text",
    "image": "image",
    "label": "existing_label",
    "annotator": "labeler_id",
    "date": "received_date",
}


class CsvFixtureTest(unittest.TestCase):
    def test_clean_fixture(self) -> None:
        result = parse_csv(
            fixture("clean/tasks.csv"),
            LABELS,
            columns=CSV_COLUMNS,
            annotator_map=NAMES,
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(result["items"]), 6)
        self.assertEqual(result["annotations_imported"], 2)
        self.assertEqual(result["items"][0]["annotations"][0]["annotator"], "سارة")
        self.assertEqual(
            result["items"][1]["metadata"]["received_date_iso"], "2026-12-20"
        )
        self.assertIn("invoice is clear", result["items"][0]["text"])

    def test_dirty_fixture_every_error_at_once(self) -> None:
        result = parse_csv(
            fixture("dirty/tasks-dirty.csv"),
            LABELS,
            columns=CSV_COLUMNS,
            annotator_map=NAMES,
        )
        self.assertEqual(result["records_read"], 8)
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(result["records_rejected"], 6)
        self.assertEqual(len(result["errors"]), 6)
        joined = "\n".join(result["errors"])
        for fragment in (
            "line 3",
            "duplicate task id",
            "line 4",
            "missing text",
            "line 5",
            "'angry'",
            "line 6",
            "2026-13-40",
            "line 7",
            "missing task id",
            "line 8",
            "6 fields where the header has 5",
        ):
            self.assertIn(fragment, joined)

    def test_empty_csv(self) -> None:
        result = parse_csv(fixture("dirty/empty.csv"), LABELS, columns=CSV_COLUMNS)
        self.assertEqual(result["items"], [])
        self.assertIn("nothing was imported", " ".join(result["errors"]))

    def test_header_must_have_confirmed_columns(self) -> None:
        result = parse_csv("foo,bar\n1,2\n", LABELS)
        self.assertEqual(result["items"], [])
        self.assertIn("no id column", result["errors"][0])


if __name__ == "__main__":
    unittest.main()
