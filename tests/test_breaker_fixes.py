import pathlib
import unittest

from labelward import exporters
from labelward.importers import CSV_FIELD_LIMIT, parse_csv, parse_label_studio
from labelward.store import Store, StoreError
from labelward.store_common import Annotation
from tests.http_helper import HttpDay

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]


def seed(store: Store) -> int:
    content = (FIXTURES / "clean/label-studio-export.json").read_text(encoding="utf-8")
    result = parse_label_studio(
        content,
        LABELS,
        annotator_map={"11": "Sara", "12": "Omar"},
        date_field="received_date",
    )
    batch_id: int | None
    batch_id, _ = store.create_batch_from_import(
        "Support messages",
        "classification",
        LABELS,
        "label_studio",
        result,
        content_hash="breaker-seed",
    )
    if batch_id is None:
        raise AssertionError("seed import created no batch")
    return batch_id


class CsvBreakerTest(unittest.TestCase):
    def test_huge_field_imports_under_deliberate_limit(self) -> None:
        content = (FIXTURES / "breaker/huge-field.csv").read_text(encoding="utf-8")
        result = parse_csv(content, LABELS)
        self.assertEqual(result["errors"], [])
        # Fixture: row 1 is the 2M-char field, row 2 is "small".
        self.assertEqual(result["records_read"], 2)
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(len(result["items"][0]["text"]), 2_000_000)

    def test_field_over_limit_reported_by_line_counts_truthful(self) -> None:
        content = "id,text\n1," + ("x" * (CSV_FIELD_LIMIT + 1)) + "\n"
        result = parse_csv(content, LABELS)
        self.assertEqual(result["items"], [])
        self.assertTrue(
            any("line 2" in e and "field" in e.lower() for e in result["errors"]),
            result["errors"],
        )

    def test_nul_byte_warned_not_silent(self) -> None:
        content = (FIXTURES / "breaker/nul-byte.csv").read_bytes().decode("utf-8")
        result = parse_csv(content, LABELS)
        self.assertEqual(len(result["items"]), 2)
        self.assertTrue(any("NUL" in w for w in result["warnings"]), result["warnings"])

    def test_duplicate_file_refusal_says_delete_batch_to_retry(self) -> None:
        store = Store(":memory:")
        try:
            seed(store)
            with self.assertRaises(StoreError) as caught:
                seed(store)
            message = str(caught.exception)
            self.assertIn("already imported", message)
            self.assertIn("delete", message.lower())
            self.assertEqual(len(store.list_batches()), 1)
        finally:
            store.close()


class AdjudicationConcurrencyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.batch_id = seed(self.store)
        self.item = self.store.list_items(self.batch_id)[4]  # task 5

    def tearDown(self) -> None:
        self.store.close()

    def ann(self, label: str) -> list[Annotation]:
        return [{"label": label, "bbox": None, "coord": None}]

    def test_stale_page_adjudication_refused_naming_current(self) -> None:
        token = self.store.adjudication_token(self.item["id"])
        self.store.adjudicate(
            self.item["id"],
            self.ann("negative"),
            "First lead decision.",
            "Lead One",
            expected=token,
        )
        with self.assertRaises(StoreError) as caught:
            self.store.adjudicate(
                self.item["id"],
                self.ann("neutral"),
                "Second lead, stale page.",
                "Lead Two",
                expected=token,
            )
        message = str(caught.exception)
        self.assertIn("negative", message)
        self.assertIn("Lead One", message)
        state = self.store.item_state(self.item["id"])
        final = state["final"]
        if final is None:
            self.fail("adjudicated task has no final")
        self.assertEqual(final["label"], "negative")

    def test_double_submit_same_adjudication_already_done(self) -> None:
        first = self.store.adjudicate(
            self.item["id"], self.ann("negative"), "Same reason.", "Lead One"
        )
        second = self.store.adjudicate(
            self.item["id"], self.ann("negative"), "Same reason.", "Lead One"
        )
        self.assertEqual(first, "saved")
        self.assertEqual(second, "already_done")
        events = [
            e
            for e in self.store.list_events(self.batch_id)
            if e["kind"] == "adjudicated"
        ]
        self.assertEqual(len(events), 1)

    def test_double_delivery_identical_already_done(self) -> None:
        self.store.accept_all_singles(self.batch_id, "Lead", "Tail accepted.")
        for external in ("5", "6", "7", "8"):
            item = [
                i
                for i in self.store.list_items(self.batch_id)
                if i["external_id"] == external
            ][0]
            self.store.adjudicate(item["id"], self.ann("negative"), "Decided.", "Lead")
        first = exporters.make_delivery(
            self.store, self.batch_id, "csv", created_by="Lead"
        )
        second = exporters.make_delivery(
            self.store, self.batch_id, "csv", created_by="Lead"
        )
        self.assertEqual(second["id"], first["id"])
        self.assertTrue(second.get("already_done"))
        self.assertEqual(len(self.store.list_deliveries(self.batch_id)), 1)


class AlreadyDoneScreenTest(unittest.TestCase):
    def test_undo_twice_and_double_adjudicate_say_already_done(self) -> None:
        day = HttpDay()
        try:
            batch_id = seed(day.store)
            item = day.store.list_items(batch_id)[4]
            fields = {
                "final_label": "negative",
                "reason": "Decided.",
                "adjudicator": "Lead",
            }
            _, _, location = day.post_form(
                f"/item/{item['id']}/adjudicate", fields, referer=f"/item/{item['id']}"
            )
            _, page = day.follow(location)
            self.assertIn("Adjudication saved", page)
            _, _, location = day.post_form(
                f"/item/{item['id']}/adjudicate", fields, referer=f"/item/{item['id']}"
            )
            _, page = day.follow(location)
            self.assertIn("already done", page.lower())
            _, _, location = day.post_form(
                f"/item/{item['id']}/undo-adjudication",
                {"actor": "Lead"},
                referer=f"/item/{item['id']}",
            )
            _, page = day.follow(location)
            self.assertIn("Adjudication undone", page)
            _, _, location = day.post_form(
                f"/item/{item['id']}/undo-adjudication",
                {"actor": "Lead"},
                referer=f"/item/{item['id']}",
            )
            _, page = day.follow(location)
            self.assertIn("already done", page.lower())
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
