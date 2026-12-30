"""The six import/form bugs against fixtures/import-bugs/ byte-exact files."""

import hashlib
import pathlib
import unittest

from labelward.importers import decode_content, parse_csv
from labelward.store import Store, StoreError

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]
COLUMNS = {
    "id": "task_id",
    "text": "text",
    "image": "image",
    "label": "existing_label",
    "annotator": "labeler_id",
    "date": "received_date",
}
NAMES = {"11": "سارة", "12": "عمر"}


def fixture_bytes(name: str) -> bytes:
    return (FIXTURES / "import-bugs" / name).read_bytes()


class Windows1256FixtureTest(unittest.TestCase):
    def test_fixture_hashes_are_byte_exact(self) -> None:
        self.assertEqual(
            hashlib.sha256(fixture_bytes("tasks-windows1256.csv")).hexdigest(),
            "ec1270d47b72f8b51e286a057ad767733f2f4f94b66b40fac4c9973a9d2c92b0",
        )
        self.assertEqual(
            hashlib.sha256(fixture_bytes("tasks-semicolon.csv")).hexdigest(),
            "1ea42179dce1955a76f4f988e36b1aa7a0d645c80af0b73101e1a3ef00f018da",
        )

    def test_windows1256_choice_preserves_every_character(self) -> None:
        decoded = decode_content(fixture_bytes("tasks-windows1256.csv"), "windows-1256")
        expected = fixture_bytes("tasks-windows1256.expected-utf8.csv").decode("utf-8")
        self.assertEqual(decoded, expected)
        result = parse_csv(decoded, LABELS, columns=COLUMNS, annotator_map=NAMES)
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(result["items"]), 4)

    def test_utf8_choice_rejects_whole_file_zero_imported(self) -> None:
        with self.assertRaises(ValueError) as caught:
            decode_content(fixture_bytes("tasks-windows1256.csv"), "utf-8")
        self.assertIn("nothing was imported", str(caught.exception))


class SemicolonFixtureTest(unittest.TestCase):
    def test_semicolon_file_imports_with_texts_intact(self) -> None:
        content = decode_content(fixture_bytes("tasks-semicolon.csv"), "utf-8")
        result = parse_csv(content, LABELS, columns=COLUMNS, annotator_map=NAMES)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["delimiter"], ";")
        self.assertEqual(len(result["items"]), 4)
        texts = [item["text"] for item in result["items"]]
        self.assertTrue(any("," in t for t in texts))
        self.assertTrue(any(";" in t for t in texts))


class AllInvalidFixtureTest(unittest.TestCase):
    def test_zero_imported_five_errors(self) -> None:
        content = decode_content(fixture_bytes("tasks-all-invalid.csv"), "utf-8")
        result = parse_csv(content, LABELS, columns=COLUMNS, annotator_map=NAMES)
        self.assertEqual(result["records_read"], 5)
        self.assertEqual(result["items"], [])
        self.assertEqual(result["records_rejected"], 5)
        self.assertEqual(len(result["errors"]), 5)
        store = Store(":memory:")
        batch_id, report_id = store.create_batch_from_import(
            "All invalid", "classification", LABELS, "csv", result
        )
        self.assertIsNone(batch_id)
        self.assertEqual(store.get_import_report(report_id)["records_imported"], 0)
        store.close()


class EmptyCellsFixtureTest(unittest.TestCase):
    def test_two_valid_six_errors_with_line_numbers(self) -> None:
        content = decode_content(fixture_bytes("tasks-empty-cells.csv"), "utf-8")
        result = parse_csv(content, LABELS, columns=COLUMNS, annotator_map=NAMES)
        self.assertEqual(result["records_read"], 8)
        self.assertEqual([i["external_id"] for i in result["items"]], ["E-01", "E-08"])
        self.assertEqual(result["records_rejected"], 6)
        self.assertEqual(len(result["errors"]), 6)
        joined = "\n".join(result["errors"])
        for line in ("line 3", "line 4", "line 5", "line 6", "line 7", "line 9"):
            self.assertIn(line, joined)


class DuplicateFixtureTest(unittest.TestCase):
    def test_second_identical_file_rejected_counts_unchanged(self) -> None:
        store = Store(":memory:")
        first = fixture_bytes("tasks-duplicate-first.csv")
        second = fixture_bytes("tasks-duplicate-second.csv")
        self.assertEqual(first, second)
        digest = hashlib.sha256(first).hexdigest()
        result = parse_csv(
            decode_content(first, "utf-8"), LABELS, columns=COLUMNS, annotator_map=NAMES
        )
        batch_id, _ = store.create_batch_from_import(
            "Duplicate batch",
            "classification",
            LABELS,
            "csv",
            result,
            content_hash=digest,
        )
        self.assertEqual(store.get_batch(batch_id)["item_count"], 3)
        with self.assertRaises(StoreError):
            store.create_batch_from_import(
                "Same batch under another name",
                "classification",
                LABELS,
                "csv",
                result,
                content_hash=hashlib.sha256(second).hexdigest(),
            )
        self.assertEqual(len(store.list_batches()), 1)
        self.assertEqual(store.get_batch(batch_id)["item_count"], 3)
        store.close()


if __name__ == "__main__":
    unittest.main()
