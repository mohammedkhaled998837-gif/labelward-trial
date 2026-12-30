import json
import pathlib
import unittest
import urllib.parse

from labelward import exporters
from labelward.importers import parse_coco
from labelward.store import Store
from tests.http_helper import HttpDay

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"


class CocoDayTest(unittest.TestCase):
    def test_coco_import_double_label_adjudicate_deliver(self) -> None:
        store = Store(":memory:")
        content = (FIXTURES / "clean/coco.json").read_text(encoding="utf-8")
        result = parse_coco(content, existing_annotator="سارة")
        batch_id, _ = store.create_batch_from_import(
            "Street scenes",
            "detection",
            None,
            "coco",
            result,
            box_coord="pixels",
        )
        if batch_id is None:
            raise AssertionError("COCO import created no batch")
        sara, _ = store.add_labeler("سارة")
        omar, _ = store.add_labeler("عمر")
        # Double-label all 3 images; Sara's boxes arrived with the file.
        outcome = store.assign_batch(batch_id, [sara["id"], omar["id"]], 3)
        self.assertEqual(outcome["created"], 3)
        for assignment in store.assignments_for_labeler(omar["id"]):
            detail = store.get_assignment(assignment["id"])
            # Omar sees the image, never Sara's boxes.
            self.assertIsNone(detail["submission"])
            store.submit(
                assignment["id"],
                [
                    {"label": "person", "bbox": [100, 80, 60, 200], "coord": "pixels"},
                ],
            )
        quality = store.quality(batch_id)
        self.assertEqual(len(quality["disagreements"]), 3)
        # Adjudicate each image with Sara's box set as final.
        for state in quality["states"]:
            sara_sub = next(
                s for s in state["all_submissions"] if s["labeler_name"] == "سارة"
            )
            store.adjudicate(
                state["item"]["id"],
                sara_sub["annotations"],
                "Sara's boxes match the street scene; Omar missed boxes.",
                "QA lead",
            )
        delivery = exporters.make_delivery(
            store, batch_id, "coco", created_by="QA lead"
        )
        payload = json.loads(delivery["content"].decode("utf-8"))
        self.assertEqual(len(payload["images"]), 3)
        self.assertEqual(len(payload["annotations"]), 5)
        self.assertEqual(
            [c["name"] for c in payload["categories"]],
            ["person", "car", "bicycle"],
        )
        self.assertEqual(payload["annotations"][0]["bbox"], [100.0, 80.0, 60.0, 200.0])
        self.assertEqual(payload["images"][1]["file_name"], "شارع-002.jpg")
        store.close()


class HttpFileImportTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()

    def tearDown(self) -> None:
        self.day.close()

    def _import_csv(
        self,
        raw: bytes,
        encoding: str,
        batch_name: str = "Excel batch",
        delimiter: str = "auto",
    ) -> tuple[int, str, str | None]:
        return self.day.post_multipart(
            "/import",
            {
                "batch_name": batch_name,
                "format": "csv",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral",
                "encoding": encoding,
                "col_id": "task_id",
                "col_text": "text",
                "col_image": "image",
                "col_label": "existing_label",
                "col_annotator": "labeler_id",
                "col_date": "received_date",
                "delimiter": delimiter,
                "date_order": "unambiguous",
            },
            "batch_file",
            "tasks.csv",
            raw,
        )

    def test_windows_1256_upload_preserves_arabic_exactly(self) -> None:
        text = (
            "task_id,text,received_date,existing_label,labeler_id\n"
            "W-01,الخدمة ممتازة والموظف محترم,2026-12-20,positive,سارة\n"
        )
        status, _, location = self._import_csv(text.encode("cp1256"), "windows-1256")
        self.assertEqual(status, 303)
        _, report = self.day.follow(location)
        self.assertIn("1 records read, 1 imported, 0 rejected", report)
        self.assertIn("windows-1256", report)
        batch = self.day.store.list_batches()[0]
        item = self.day.store.list_items(batch["id"])[0]
        self.assertEqual(item["text"], "الخدمة ممتازة والموظف محترم")

    def test_wrong_encoding_upload_rejected_zero_imported(self) -> None:
        text = (
            "task_id,text,received_date,existing_label,labeler_id\n"
            "W-01,الخدمة ممتازة,2026-12-20,positive,سارة\n"
        )
        status, _, location = self._import_csv(text.encode("cp1256"), "utf-8")
        self.assertEqual(status, 303)
        if location is None:
            self.fail("wrong-encoding refusal returned no Location")
        self.assertIn("err=", location)
        self.assertIn("Windows-1256", urllib.parse.unquote_plus(location))
        self.assertEqual(self.day.store.list_batches(), [])

    def test_semicolon_upload_shows_delimiter(self) -> None:
        text = (
            "task_id;text;received_date;existing_label;labeler_id\n"
            "S-01;الخدمة ممتازة;2026-12-20;positive;سارة\n"
        )
        status, _, location = self._import_csv(
            text.encode("utf-8"), "utf-8", batch_name="Semicolon batch"
        )
        _, report = self.day.follow(location)
        self.assertIn("1 records read, 1 imported, 0 rejected", report)
        self.assertIn("semicolon", report)

    def test_same_file_twice_over_http_rejected_counts_unchanged(self) -> None:
        raw = (FIXTURES / "clean/tasks.csv").read_bytes()
        fields = {
            "batch_name": "First",
            "format": "csv",
            "task_type": "classification",
            "label_set": "positive\nnegative\nneutral",
            "encoding": "utf-8",
            "col_id": "task_id",
            "col_text": "text",
            "col_image": "image",
            "col_label": "existing_label",
            "col_annotator": "labeler_id",
            "col_date": "received_date",
            "annotator_map": "11=سارة\n12=عمر",
            "delimiter": "auto",
            "date_order": "unambiguous",
        }
        self.day.post_multipart("/import", fields, "batch_file", "tasks.csv", raw)
        self.assertEqual(len(self.day.store.list_batches()), 1)
        fields["batch_name"] = "Second attempt"
        status, _, location = self.day.post_multipart(
            "/import", fields, "batch_file", "tasks.csv", raw
        )
        if location is None:
            self.fail("same-file refusal returned no Location")
        self.assertIn("err=", location)
        self.assertIn("already imported", urllib.parse.unquote_plus(location))
        self.assertEqual(len(self.day.store.list_batches()), 1)
        self.assertEqual(self.day.store.list_batches()[0]["item_count"], 6)

    def test_all_invalid_upload_reports_zero_never_success(self) -> None:
        text = (
            "task_id,text,received_date,existing_label,labeler_id\n"
            ",missing id,2026-12-20,positive,سارة\n"
            "X-02,,2026-12-20,angry,سارة\n"
        )
        status, _, location = self._import_csv(
            text.encode("utf-8"), "utf-8", batch_name="All wrong"
        )
        _, report = self.day.follow(location)
        self.assertIn("0 imported", report)
        self.assertNotIn("Imported 2", report)
        self.assertEqual(self.day.store.list_batches(), [])


if __name__ == "__main__":
    unittest.main()
