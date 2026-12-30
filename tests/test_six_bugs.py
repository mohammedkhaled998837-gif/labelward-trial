"""The six import/form bugs that must not exist.

1. Windows-1256 Arabic CSV from Excel: explicit encoding choice, strict
   decoding, no character lost.
2. The same batch file applied twice is rejected; counts do not change.
3. An empty required field is an error with its line/record number,
   never filled by a program value.
4. Foreign Origin/Host POSTs are rejected; every form carries a CSRF
   token validated server-side.
5. An all-invalid file reports 0 imported, never success.
6. A semicolon-delimited CSV imports with the delimiter shown, or is
   rejected saying the delimiter is wrong.
"""

import hashlib
import pathlib
import unittest

from labelward.importers import parse_csv, parse_label_studio
from labelward.store import Store, StoreError

LABELS = ["positive", "negative", "neutral"]
FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
CSV_COLUMNS = {
    "id": "task_id",
    "text": "text",
    "image": "image",
    "label": "existing_label",
    "annotator": "labeler_id",
    "date": "received_date",
}


class Bug1Windows1256Test(unittest.TestCase):
    def test_windows_1256_arabic_csv_decodes_exactly(self) -> None:
        from labelward.importers import decode_content

        text = (
            "task_id,text,received_date,existing_label,labeler_id\n"
            "W-01,الخدمة ممتازة والموظف محترم,2026-12-20,positive,سارة\n"
            "W-02,لسه المشكلة موجودة,20/12/2026,negative,عمر\n"
        )
        raw = text.encode("cp1256")
        decoded = decode_content(raw, "windows-1256")
        self.assertEqual(decoded, text)
        result = parse_csv(decoded, LABELS, columns=CSV_COLUMNS)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["items"][0]["text"], "الخدمة ممتازة والموظف محترم")
        self.assertEqual(result["items"][0]["annotations"][0]["annotator"], "سارة")

    def test_wrong_encoding_choice_is_rejected_not_mangled(self) -> None:
        from labelward.importers import decode_content

        raw = "task_id,text\nW-01,الخدمة ممتازة\n".encode("cp1256")
        with self.assertRaises(ValueError) as caught:
            decode_content(raw, "utf-8")
        message = str(caught.exception)
        self.assertIn("UTF-8", message)
        self.assertIn("Windows-1256", message)

    def test_no_encoding_choice_is_an_error(self) -> None:
        from labelward.importers import decode_content

        with self.assertRaises(ValueError):
            decode_content(b"task_id,text\nW-01,hello\n", "")


class Bug2SameFileTwiceTest(unittest.TestCase):
    def test_same_file_content_rejected_counts_unchanged(self) -> None:
        store = Store(":memory:")
        content = (FIXTURES / "clean/tasks.csv").read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        result = parse_csv(
            content.decode("utf-8"),
            LABELS,
            columns=CSV_COLUMNS,
            annotator_map={"11": "سارة", "12": "عمر"},
        )
        batch_id, _ = store.create_batch_from_import(
            "December support",
            "classification",
            LABELS,
            "csv",
            result,
            content_hash=digest,
        )
        items_before = store.get_batch(batch_id)["item_count"]
        batches_before = len(store.list_batches())
        with self.assertRaises(StoreError) as caught:
            store.create_batch_from_import(
                "December support again",
                "classification",
                LABELS,
                "csv",
                result,
                content_hash=digest,
            )
        self.assertIn("already imported", str(caught.exception))
        self.assertEqual(len(store.list_batches()), batches_before)
        self.assertEqual(store.get_batch(batch_id)["item_count"], items_before)
        store.close()


class Bug3EmptyRequiredFieldTest(unittest.TestCase):
    def test_empty_csv_cells_are_errors_with_line_numbers(self) -> None:
        content = (
            "task_id,text,received_date,existing_label,labeler_id\n"
            ",no id on this row,2026-12-20,positive,11\n"
            "E-02,,2026-12-20,positive,11\n"
            "E-03,valid row,2026-12-20,positive,11\n"
        )
        result = parse_csv(
            content, LABELS, columns=CSV_COLUMNS, annotator_map={"11": "سارة"}
        )
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["records_rejected"], 2)
        joined = "\n".join(result["errors"])
        self.assertIn("line 2", joined)
        self.assertIn("line 3", joined)

    def test_empty_batch_name_and_label_set_are_not_filled_in(self) -> None:
        store = Store(":memory:")
        result = parse_csv(
            "task_id,text,received_date,existing_label,labeler_id\n"
            "E-01,hello,2026-12-20,,\n",
            LABELS,
            columns=CSV_COLUMNS,
        )
        with self.assertRaises(StoreError):
            store.create_batch_from_import("", "classification", LABELS, "csv", result)
        with self.assertRaises(StoreError):
            store.create_batch_from_import("Named", "classification", [], "csv", result)
        self.assertEqual(store.list_batches(), [])
        store.close()

    def test_empty_reason_overlap_and_labeler_name_are_errors(self) -> None:
        store = Store(":memory:")
        with self.assertRaises(StoreError):
            store.add_labeler("   ")
        content = (FIXTURES / "clean/label-studio-export.json").read_text(
            encoding="utf-8"
        )
        result = parse_label_studio(
            content, LABELS, annotator_map={"11": "سارة", "12": "عمر"}
        )
        batch_id, _ = store.create_batch_from_import(
            "Support", "classification", LABELS, "label_studio", result
        )
        item = store.list_items(batch_id)[4]
        with self.assertRaises(StoreError):
            store.adjudicate(
                item["id"],
                [{"label": "negative", "bbox": None, "coord": None}],
                "",
                "QA lead",
            )
        labelers = store.list_labelers()
        with self.assertRaises(StoreError):
            store.assign_batch(batch_id, [entry["id"] for entry in labelers], "")
        store.close()


class Bug5AllInvalidFileTest(unittest.TestCase):
    def test_all_invalid_reports_zero_imported_and_creates_no_batch(self) -> None:
        store = Store(":memory:")
        content = (
            "task_id,text,received_date,existing_label,labeler_id\n"
            ",missing id,2026-12-20,positive,11\n"
            "X-02,,2026-12-20,angry,11\n"
        )
        result = parse_csv(
            content, LABELS, columns=CSV_COLUMNS, annotator_map={"11": "سارة"}
        )
        self.assertEqual(result["items"], [])
        batch_id, report_id = store.create_batch_from_import(
            "All wrong", "classification", LABELS, "csv", result
        )
        self.assertIsNone(batch_id)
        report = store.get_import_report(report_id)
        self.assertEqual(report["records_imported"], 0)
        self.assertEqual(report["records_rejected"], 2)
        self.assertEqual(store.list_batches(), [])
        store.close()


class Bug6SemicolonCsvTest(unittest.TestCase):
    def test_semicolon_csv_imports_and_shows_the_delimiter(self) -> None:
        content = (
            "task_id;text;received_date;existing_label;labeler_id\n"
            "S-01;الخدمة ممتازة;2026-12-20;positive;سارة\n"
            "S-02;Slow, and rude;20/12/2026;negative;عمر\n"
        )
        result = parse_csv(content, LABELS, columns=CSV_COLUMNS)
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(result["delimiter"], ";")
        self.assertEqual(result["items"][1]["text"], "Slow, and rude")

    def test_wrong_delimiter_is_named_in_the_error(self) -> None:
        content = "task_id|text|label\nS-01|hello|positive\n"
        result = parse_csv(content, LABELS, columns=CSV_COLUMNS)
        self.assertEqual(result["items"], [])
        self.assertIn("delimiter", " ".join(result["errors"]).lower())


class Bug4CsrfAndOriginTest(unittest.TestCase):
    """Exercised over HTTP against the real web screen."""

    def setUp(self) -> None:
        from labelward.web import make_server

        self.store = Store(":memory:")
        self.server = make_server(self.store, "127.0.0.1", 0)
        self.port = self.server.server_address[1]
        import threading

        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.store.close()

    def _request(
        self,
        method: str,
        path: str,
        body: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, str]:
        import http.client

        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request(method, path, body=body, headers=headers or {})
        response = conn.getresponse()
        text = response.read().decode("utf-8", "replace")
        conn.close()
        return response.status, text

    def _csrf_token(self) -> str:
        import re

        status, page = self._request("GET", "/labelers")
        self.assertEqual(status, 200)
        match = re.search(r'name="csrf_token" value="([^"]+)"', page)
        if match is None:
            self.fail("every form carries a CSRF token")
        return match.group(1)

    def test_cross_origin_post_is_rejected(self) -> None:
        token = self._csrf_token()
        status, _ = self._request(
            "POST",
            "/labelers",
            body=f"csrf_token={token}&name=Mallory",
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Origin": "https://evil.example",
                "Host": f"127.0.0.1:{self.port}",
            },
        )
        self.assertEqual(status, 403)
        self.assertEqual(self.store.list_labelers(), [])

    def test_foreign_host_post_is_rejected(self) -> None:
        token = self._csrf_token()
        status, _ = self._request(
            "POST",
            "/labelers",
            body=f"csrf_token={token}&name=Mallory",
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Host": "evil.example",
            },
        )
        self.assertEqual(status, 403)
        self.assertEqual(self.store.list_labelers(), [])

    def test_missing_csrf_token_is_rejected(self) -> None:
        self._csrf_token()
        status, _ = self._request(
            "POST",
            "/labelers",
            body="name=Mallory",
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Host": f"127.0.0.1:{self.port}",
            },
        )
        self.assertEqual(status, 403)
        self.assertEqual(self.store.list_labelers(), [])

    def test_same_origin_post_with_token_works(self) -> None:
        token = self._csrf_token()
        status, _ = self._request(
            "POST",
            "/labelers",
            body=f"csrf_token={token}&name=Sara",
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Origin": f"http://127.0.0.1:{self.port}",
                "Host": f"127.0.0.1:{self.port}",
            },
        )
        self.assertIn(status, (200, 303))
        self.assertEqual(
            [entry["name"] for entry in self.store.list_labelers()], ["Sara"]
        )


if __name__ == "__main__":
    unittest.main()
