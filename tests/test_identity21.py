"""Identity ignores every Unicode format character and whitespace spelling.

U+2060, U+00AD, and U+200F are category Cf just like the zero-width
characters already removed. NBSP, tab, and repeated spaces are likewise
one separator. Look-alikes must not split a label, task, or name.
"""

import unittest

from labelward.import_common import canonical_name as import_canonical_name
from labelward.import_common import identity_key as import_identity_key
from labelward.importers import parse_csv
from labelward.store import Store, StoreError
from labelward.store_common import canonical_name, identity_key


class Identity21Test(unittest.TestCase):
    def test_canonical_paths_agree_on_cf_and_whitespace(self) -> None:
        cases = {
            "Ye\u2060s21": "Yes21",
            "Ye\u00ads21": "Yes21",
            "Ye\u200fs21": "Yes21",
            "A\u00a0\u00a0B21": "A B21",
            "A\tB21": "A B21",
            "A  B21": "A B21",
            "  A \u2003 B21  ": "A B21",
        }
        for raw, expected in cases.items():
            with self.subTest(raw=repr(raw)):
                self.assertEqual(canonical_name(raw), expected)
                self.assertEqual(import_canonical_name(raw), expected)
                self.assertEqual(identity_key(raw), identity_key(expected))
                self.assertEqual(
                    import_identity_key(raw), import_identity_key(expected)
                )

    def test_labeler_lookalikes_are_one_person(self) -> None:
        store = Store(":memory:")
        self.addCleanup(store.close)
        first, created = store.add_labeler("Ana Maria21")
        self.assertTrue(created)
        for variant in (
            "Ana\u2060 Maria21",
            "Ana\u00ad Maria21",
            "Ana\u200f Maria21",
            "Ana\u00a0\u00a0Maria21",
            "Ana\tMaria21",
            "Ana  Maria21",
        ):
            labeler, created = store.add_labeler(variant)
            self.assertFalse(created, repr(variant))
            self.assertEqual(labeler["id"], first["id"], repr(variant))
        self.assertEqual(
            [entry["name"] for entry in store.list_labelers()], ["Ana Maria21"]
        )

    def test_import_task_and_label_lookalikes_do_not_split(self) -> None:
        content = (
            "id,text,label,annotator\n"
            "T 21,one,Yes 21,Nour21\n"
            "T\u00a0\u00a021,two,Yes\t21,Nour21\n"
            "U\u206021,three,Yes\u200f 21,Nour21\n"
            "U21,four,Yes 21,Nour21\n"
        )
        result = parse_csv(content, ["Yes 21", "No21"])
        self.assertEqual(
            [item["external_id"] for item in result["items"]], ["T 21", "U21"]
        )
        self.assertEqual(result["records_read"], 4)
        self.assertEqual(result["records_rejected"], 2)
        labels = [
            ann["label"] for item in result["items"] for ann in item["annotations"]
        ]
        self.assertEqual(labels, ["Yes 21", "Yes 21"])

    def test_instruction_label_lookalikes_refused(self) -> None:
        store = Store(":memory:")
        self.addCleanup(store.close)
        for labels in (
            ["Yes21", "Ye\u2060s21"],
            ["Yes 21", "Yes\u00a0\u00a021"],
        ):
            with self.subTest(labels=labels), self.assertRaises(StoreError):
                store.create_instruction_set("guide21", labels, "text21", "Lead21")


if __name__ == "__main__":
    unittest.main()
