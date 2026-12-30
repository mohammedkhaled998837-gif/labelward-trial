"""Look-alike labels resolve on submit and adjudicate, not only import.

Label identity ignores letter case, Unicode format characters, and
whitespace spelling, and an answer spelled as a look-alike is stored
under the set's spelling. That held at import but the submit and
adjudication doors checked exact membership, so the same spelling
was refused there. A label with no look-alike in the set is still
refused by name and nothing is saved.
"""

import unittest

from labelward.importers import parse_csv
from labelward.store import Store, StoreError

ZW = "\u200b"


class SubmitLabelLookalikeTest(unittest.TestCase):
    def test_submit_and_adjudicate_resolve_to_set_spelling(self) -> None:
        store = Store(":memory:")
        self.addCleanup(store.close)
        content = "id,text\nA2422,one\nB2422,two\n"
        result = parse_csv(content, ["positive", "negative"])
        batch_id, _ = store.create_batch_from_import(
            "lookalike2422", "classification", ["positive", "negative"], "csv", result
        )
        if batch_id is None:
            raise AssertionError("import created no batch")
        sara, _ = store.add_labeler("Sara2422")
        omar, _ = store.add_labeler("Omar2422")
        store.assign_batch(batch_id, [sara["id"], omar["id"]], 2)
        sara_queue = store.assignments_for_labeler(sara["id"])
        omar_queue = store.assignments_for_labeler(omar["id"])
        self.assertEqual(len(sara_queue), 2)
        self.assertEqual(len(omar_queue), 2)

        # Hand calc: task A Sara POSITIVE vs Omar negative = one
        # disagreement, compared 1, agreed 0; adjudicated final is
        # the set spelling "positive", provenance adjudicated.
        store.submit(sara_queue[0]["id"], [{"label": "POSITIVE"}])
        store.submit(omar_queue[0]["id"], [{"label": "negative"}])
        detail = store.get_assignment(sara_queue[0]["id"])
        if detail["submission"] is None:
            raise AssertionError("submission was not recorded")
        self.assertEqual(detail["submission"]["label"], "positive")
        quality = store.quality(batch_id)
        self.assertEqual(quality["raw_compared"], 1)
        self.assertEqual(quality["raw_agreed"], 0)
        item_id = quality["states"][0]["item"]["id"]
        store.adjudicate(
            item_id,
            [{"label": f"Positive{ZW}"}],
            "The message is praise.",
            "Lead2422",
        )
        state = store.quality(batch_id)["states"][0]
        if state["final"] is None:
            raise AssertionError("adjudication recorded no final")
        self.assertEqual(state["final"]["label"], "positive")
        self.assertEqual(state["final"]["provenance"], "adjudicated")

        # No look-alike in the set: refused by name, nothing saved.
        with self.assertRaises(StoreError) as ctx:
            store.submit(sara_queue[1]["id"], [{"label": "truck2422"}])
        self.assertIn("truck2422", str(ctx.exception))
        self.assertIn("not in the batch label set", str(ctx.exception))
        self.assertIsNone(store.get_assignment(sara_queue[1]["id"])["submission"])


if __name__ == "__main__":
    unittest.main()
