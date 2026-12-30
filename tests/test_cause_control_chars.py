"""Error-cause names and actors refuse control characters.

The cause doors used to canonicalise/strip the typed value only:
whitespace-like control characters (VT, FF, NEL) at either end
vanished and the clean spelling was stored silently, and an internal
one was stored invisibly in the lead's taxonomy or audit actor. The
raw value is refused by name, naming the field and the U+XXXX code,
and nothing changes. Tab stays allowed and Arabic passes whole.
"""

import unittest
from collections.abc import Callable
from functools import partial

from labelward.importers import parse_csv
from labelward.store import Store, StoreError

LABELS = ["positive", "negative", "neutral"]


class CauseControlCharsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        sara, _ = self.store.add_labeler("سارة")
        omar, _ = self.store.add_labeler("عمر")
        self.sara_id = sara["id"]
        result = parse_csv("id,text\n1,رسالة ساخرة\n", LABELS)
        self.assertEqual(result["errors"], [])
        batch_id, _ = self.store.create_batch_from_import(
            "Cause batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 1)
        answers = {"سارة": "neutral", "عمر": "negative"}
        for labeler in self.store.list_labelers():
            for assignment in self.store.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == batch_id:
                    self.store.submit(
                        assignment["id"],
                        [
                            {
                                "label": answers[labeler["name"]],
                                "bbox": None,
                                "coord": None,
                            }
                        ],
                    )
        item = self.store.list_items(batch_id)[0]
        self.store.adjudicate(
            item["id"],
            [{"label": "negative", "bbox": None, "coord": None}],
            "sarcasm is negative",
            "ليلى",
        )
        # Hand count: one error pattern, Sara neutral -> negative, count 1.
        patterns = self.store.error_patterns()["patterns"]
        self.assertEqual(len(patterns), 1)
        self.assertEqual(patterns[0]["count"], 1)
        self.assertIsNone(patterns[0]["cause"])

    def _refused(self, field: str, code: str, call: Callable[[], object]) -> None:
        with self.assertRaises(StoreError) as ctx:
            call()
        self.assertIn(field, str(ctx.exception))
        self.assertIn(code, str(ctx.exception))

    def test_add_refuses_control_chars(self) -> None:
        for name, code in [
            ("\x0bسخرية فاتت", "U+000B"),
            ("سخرية فاتت\x0c", "U+000C"),
            ("سخرية\x85فاتت", "U+0085"),
            ("سخرية\x01فاتت", "U+0001"),
        ]:
            with self.subTest(code=code):
                self._refused(
                    "cause category name",
                    code,
                    partial(self.store.add_cause_category, name, "ليلى"),
                )
                self.assertEqual(self.store.list_cause_categories(), [])
        for creator, code in [("ليلى\x0b", "U+000B"), ("\x85ليلى", "U+0085")]:
            with self.subTest(code=code):
                self._refused(
                    "who named the category",
                    code,
                    partial(self.store.add_cause_category, "سخرية فاتت", creator),
                )
                self.assertEqual(self.store.list_cause_categories(), [])

    def test_cause_doors_arabic_and_refusals(self) -> None:
        category = self.store.add_cause_category("سخرية فاتت", "ليلى\tالقائدة")
        self.assertEqual(category["name"], "سخرية فاتت")
        self.assertEqual(category["created_by"], "ليلى\tالقائدة")
        category_id = category["id"]

        self._refused(
            "who recorded the cause",
            "U+000B",
            lambda: self.store.set_pattern_cause(
                self.sara_id, "neutral", "negative", None, category_id, "ليلى\x0b"
            ),
        )
        self.assertIsNone(self.store.error_patterns()["patterns"][0]["cause"])

        self.store.set_pattern_cause(
            self.sara_id, "neutral", "negative", None, category_id, "ليلى\tالقائدة"
        )
        self.assertEqual(
            self.store.error_patterns()["patterns"][0]["cause"], "سخرية فاتت"
        )

        self._refused(
            "who cleared the cause",
            "U+0085",
            lambda: self.store.clear_pattern_cause(
                self.sara_id, "neutral", "negative", None, "\x85ليلى"
            ),
        )
        self.assertEqual(
            self.store.error_patterns()["patterns"][0]["cause"], "سخرية فاتت"
        )
        self.store.clear_pattern_cause(
            self.sara_id, "neutral", "negative", None, "ليلى"
        )
        self.assertIsNone(self.store.error_patterns()["patterns"][0]["cause"])

        self._refused(
            "cause category name",
            "U+000C",
            lambda: self.store.rename_cause_category(
                category_id, "\x0cسخرية ما اتشافتش", "ليلى"
            ),
        )
        self._refused(
            "who renamed the category",
            "U+000A",
            lambda: self.store.rename_cause_category(
                category_id, "سخرية ما اتشافتش", "ليلى\nالقائدة"
            ),
        )
        self.assertEqual(self.store.list_cause_categories()[0]["name"], "سخرية فاتت")
        renamed = self.store.rename_cause_category(
            category_id, "سخرية ما اتشافتش", "ليلى\tالقائدة"
        )
        self.assertEqual(renamed["name"], "سخرية ما اتشافتش")

        self._refused(
            "who removed the category",
            "U+007F",
            lambda: self.store.remove_cause_category(category_id, "ليلى\x7f"),
        )
        self.assertEqual(len(self.store.list_cause_categories()), 1)
        self.store.remove_cause_category(category_id, "ليلى")
        self.assertEqual(self.store.list_cause_categories(), [])


if __name__ == "__main__":
    unittest.main()
