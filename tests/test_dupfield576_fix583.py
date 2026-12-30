"""Duplicate single-value form fields must not silently first-win.

A POST that carries one field twice with different values is
ambiguous: which value did the lead mean? The screen refuses it,
naming every repeated field and its conflicting values, and saves
nothing. Repeating a field with the exact same value is not
ambiguous and still works. ``labeler_id`` on the assignment form is
legitimately multi-value (one checkbox per labeler) and stays so;
on forms where it is a single choice, a conflicting repeat is
refused like any other field. The same rule covers multipart: a
repeated text field, a repeated file part with different content,
or one name sent as both a field and a file.
"""

from __future__ import annotations

import unittest
from typing import TYPE_CHECKING

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

if TYPE_CHECKING:
    from labelward.store_batches_assign import LabelerQueueRow

LABELS = ["cedar583", "fern583"]


class DuplicateField583Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.addCleanup(self.day.close)
        self.store = self.day.store
        content = "id,text\n" + "".join(f"T583-{n},task583 {n}\n" for n in range(1, 5))
        result = parse_csv(content, LABELS)
        assert len(result["items"]) == 4, result
        self.batch_id, _ = self.store.create_batch_from_import(
            "Batch583", "classification", LABELS, "csv", result
        )
        self.ana, _ = self.store.add_labeler("Ana583")
        self.ben, _ = self.store.add_labeler("Ben583")

    def assignments(self) -> list[LabelerQueueRow]:
        rows: list[LabelerQueueRow] = []
        rows.extend(self.store.assignments_for_labeler(self.ana["id"]))
        rows.extend(self.store.assignments_for_labeler(self.ben["id"]))
        return rows

    def assign(self, overlap: str = "2") -> tuple[int, str, str | None]:
        return self.day.post_form(
            f"/batch/{self.batch_id}/assign",
            {
                "labeler_id": [str(self.ana["id"]), str(self.ben["id"])],
                "overlap_count": overlap,
            },
            referer=f"/batch/{self.batch_id}",
        )

    def test_duplicate_labeler_name_refused_all_named_nothing_saved(self) -> None:
        before = len(self.store.list_labelers())
        status, body, _ = self.day.post_form(
            "/labelers",
            {
                "name": ["Dup583A", "Dup583B"],
                "joined_date": ["2026-01-01", "2026-02-02"],
            },
        )
        self.assertEqual(status, 400)
        for named in (
            "name",
            "Dup583A",
            "Dup583B",
            "joined_date",
            "2026-01-01",
            "2026-02-02",
            "nothing was saved",
        ):
            self.assertIn(named, body)
        self.assertEqual(len(self.store.list_labelers()), before)

    def test_same_value_repeated_is_not_ambiguous(self) -> None:
        status, _, location = self.day.post_form(
            "/labelers",
            {
                "name": ["Same583", "Same583"],
            },
        )
        self.assertEqual(status, 303)
        if location is None:
            self.fail("expected a redirect location")
        self.assertNotIn("err=", location)
        names = [entry["name"] for entry in self.store.list_labelers()]
        self.assertEqual(names.count("Same583"), 1)

    def test_duplicate_overlap_refused_multi_labeler_id_kept(self) -> None:
        status, body, _ = self.day.post_form(
            f"/batch/{self.batch_id}/assign",
            {
                "labeler_id": [str(self.ana["id"]), str(self.ben["id"])],
                "overlap_count": ["2", "0"],
            },
            referer=f"/batch/{self.batch_id}",
        )
        self.assertEqual(status, 400)
        self.assertIn("overlap_count", body)
        self.assertEqual(self.assignments(), [])
        # The legitimate multi-value labeler_id checkboxes still work:
        # 4 tasks, overlap 2 -> 6 assignments.
        status, _, location = self.assign()
        self.assertEqual(status, 303)
        if location is None:
            self.fail("expected a redirect location")
        self.assertNotIn("err=", location)
        self.assertEqual(len(self.assignments()), 6)

    def test_duplicate_labeler_id_off_assign_form_refused(self) -> None:
        status, body, _ = self.day.post_form(
            "/labelers/remove",
            {
                "labeler_id": [str(self.ana["id"]), str(self.ben["id"])],
            },
        )
        self.assertEqual(status, 400)
        self.assertIn("labeler_id", body)
        self.assertEqual(len(self.store.list_labelers()), 2)

    def test_duplicate_submit_and_adjudicate_and_deliver_refused(self) -> None:
        self.assign()
        by_item: dict[int, list[LabelerQueueRow]] = {}
        for a in self.assignments():
            by_item.setdefault(a["item_id"], []).append(a)
        double = [v for v in by_item.values() if len(v) == 2]
        self.assertEqual(len(double), 2)
        first, second = double[0]
        # Duplicate label on submit: refused, nothing submitted.
        status, body, _ = self.day.post_form(
            f"/assignment/{first['id']}/submit",
            {"label": ["cedar583", "fern583"]},
            referer=f"/assignment/{first['id']}",
        )
        self.assertEqual(status, 400)
        self.assertIn("label", body)
        state = self.store.item_state(first["item_id"])
        self.assertEqual(state["active_submissions"], [])
        # A real disagreement, then a duplicate final_label.
        for assignment, label in ((first, "cedar583"), (second, "fern583")):
            status, _, location = self.day.post_form(
                f"/assignment/{assignment['id']}/submit",
                {"label": label},
                referer=f"/assignment/{assignment['id']}",
            )
            self.assertEqual(status, 303)
            if location is None:
                self.fail("expected a redirect location")
            self.assertNotIn("err=", location)
        status, body, _ = self.day.post_form(
            f"/item/{first['item_id']}/adjudicate",
            {
                "final_label": ["cedar583", "fern583"],
                "reason": "why583",
                "adjudicator": "Lead583",
            },
            referer=f"/item/{first['item_id']}",
        )
        self.assertEqual(status, 400)
        self.assertIn("final_label", body)
        state = self.store.item_state(first["item_id"])
        self.assertIsNone(state["adjudication"])
        # Duplicate delivery format: refused, no delivery created.
        status, body, _ = self.day.post_form(
            f"/batch/{self.batch_id}/deliver",
            {"format": ["csv", "report"]},
            referer=f"/batch/{self.batch_id}/deliver",
        )
        self.assertEqual(status, 400)
        self.assertIn("format", body)
        self.assertEqual(self.store.list_deliveries(self.batch_id), [])

    def post_multipart_parts(
        self, parts: list[tuple[str, str | None, str | bytes]]
    ) -> tuple[int, str]:
        boundary = "labelward-583-boundary"
        chunks: list[bytes] = []
        for name, filename, value in parts:
            disposition = f'form-data; name="{name}"'
            if filename is not None:
                disposition += f'; filename="{filename}"'
            chunks.append(
                f"--{boundary}\r\nContent-Disposition: {disposition}\r\n\r\n".encode()
                + (value if isinstance(value, bytes) else value.encode("utf-8"))
                + b"\r\n"
            )
        chunks.append(f"--{boundary}--\r\n".encode())
        headers = {
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Origin": f"http://127.0.0.1:{self.day.port}",
            "Host": f"127.0.0.1:{self.day.port}",
            "Referer": f"http://127.0.0.1:{self.day.port}/import",
        }
        status, raw, _ = self.day.request("POST", "/import", b"".join(chunks), headers)
        return status, raw.decode("utf-8")

    def import_parts(self) -> list[tuple[str, str | None, str | bytes]]:
        return [
            ("csrf_token", None, self.day.csrf("/import")),
            ("project_answer", None, "none"),
            ("format", None, "csv"),
            ("task_type", None, "classification"),
            ("label_set", None, "cedar583\nfern583"),
            ("encoding", None, "utf-8"),
        ]

    def test_multipart_duplicate_field_and_file_refused(self) -> None:
        # Repeated text field in a multipart import.
        parts = self.import_parts() + [
            ("batch_name", None, "Multi583A"),
            ("batch_name", None, "Multi583B"),
            ("batch_file", "tasks583.csv", b"id,text\nM583-1,hello583\n"),
        ]
        status, body = self.post_multipart_parts(parts)
        self.assertEqual(status, 400)
        self.assertIn("batch_name", body)
        self.assertEqual(len(self.store.list_batches()), 1)
        # Repeated file part with different content.
        parts = self.import_parts() + [
            ("batch_name", None, "Multi583"),
            ("batch_file", "a583.csv", b"id,text\nM583-1,hello583\n"),
            ("batch_file", "b583.csv", b"id,text\nM583-2,other583\n"),
        ]
        status, body = self.post_multipart_parts(parts)
        self.assertEqual(status, 400)
        self.assertIn("batch_file", body)
        self.assertEqual(len(self.store.list_batches()), 1)
        # One name sent as both a field and a file.
        parts = self.import_parts() + [
            ("batch_name", None, "Multi583"),
            ("batch_file", None, "not-a-file583"),
            ("batch_file", "a583.csv", b"id,text\nM583-1,hello583\n"),
        ]
        status, body = self.post_multipart_parts(parts)
        self.assertEqual(status, 400)
        self.assertIn("batch_file", body)
        self.assertEqual(len(self.store.list_batches()), 1)


if __name__ == "__main__":
    unittest.main()
