"""Printable all-batch task exclusion decisions register and CSV.

Hand-calculated first: batch Alpha4008 excludes t-1 by
"=Lead <4008>" why "=duplicate <4008>", excludes t-2 by Mona4008
why "broken source", then un-excludes t-1 by Karim4008; batch
Beta4008 excludes its t-1 by Dana4008 why "out of scope".
Decisions 4 = excluded 3 + unexcluded 1, newest first
Dana4008/Karim4008/Mona4008/=Lead <4008>. Empty store: Decisions 0
named, CSV header only. Both read the same task_excluded /
task_unexcluded events the batch screens recorded. Medians by
hand from these rows: per batch Alpha 3 and Beta 1, sorted 1, 3,
middle two (1 + 3) / 2 = 2.00; per actor Lead, Mona, Karim and
Dana 1 each, sorted 1, 1, 1, 1, middle two (1 + 1) / 2 = 1.00.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class AllExclusionDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.alpha = make_batch(self.store, "Alpha4008")
        self.beta = make_batch(self.store, "Beta4008")
        items = {i["external_id"]: i for i in self.store.list_items(self.alpha)}
        self.store.exclude_item(items["t-1"]["id"], "=duplicate <4008>", "=Lead <4008>")
        self.store.exclude_item(items["t-2"]["id"], "broken source", "Mona4008")
        self.assertTrue(self.store.unexclude_item(items["t-1"]["id"], "Karim4008"))
        beta_items = {i["external_id"]: i for i in self.store.list_items(self.beta)}
        self.store.exclude_item(beta_items["t-1"]["id"], "out of scope", "Dana4008")

    def tearDown(self) -> None:
        self.day.close()

    def test_register_across_batches_newest_first(self) -> None:
        day = self.day
        status, page = day.get(f"/batch/{self.alpha}")
        self.assertEqual(status, 200)
        self.assertIn("/exclusion-decisions/print", page)
        self.assertIn("/exclusion-decisions.csv", page)

        status, sheet = day.get("/exclusion-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable exclusion decisions", sheet)
        self.assertIn("Decisions 4", sheet)
        self.assertIn("Excluded 3", sheet)
        self.assertIn("Unexcluded 1", sheet)
        # Hand: batches 3 and 1 -> (1 + 3) / 2 = 2.00; four
        # actors at 1 each -> (1 + 1) / 2 = 1.00.
        self.assertIn("Median exclusion decisions per batch: 2.00", sheet)
        self.assertIn(
            "Median exclusion decisions per actor across batches: 1.00", sheet
        )
        self.assertIn("Alpha4008", sheet)
        self.assertIn("Beta4008", sheet)
        self.assertIn("task t-1 — =duplicate &lt;4008&gt;", sheet)
        self.assertIn("=Lead &lt;4008&gt;", sheet)
        order = [sheet.index(name) for name in ("Dana4008", "Karim4008", "Mona4008")]
        self.assertEqual(order, sorted(order))
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get("/exclusion-decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "batch",
                "detail",
                "by",
                "when",
                "median_exclusion_decisions_per_batch",
                "median_all_exclusion_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 1 + 4)
        # Hand: (1 + 3) / 2 = 2.00 per batch, (1 + 1) / 2 = 1.00
        # per actor, on every row.
        self.assertEqual([r[5] for r in rows[1:]], ["2.00"] * 4)
        self.assertEqual([r[6] for r in rows[1:]], ["1.00"] * 4)
        self.assertEqual(
            [r[0] for r in rows[1:]],
            ["excluded", "unexcluded", "excluded", "excluded"],
        )
        self.assertEqual(rows[1][1], "Beta4008")
        self.assertEqual(rows[4][1], "Alpha4008")
        self.assertEqual(rows[4][2], "task t-1 — =duplicate <4008>")
        self.assertEqual(rows[4][3], "'=Lead <4008>")

    def test_empty_named(self) -> None:
        empty = HttpDay()
        try:
            status, sheet = empty.get("/exclusion-decisions/print")
            self.assertEqual(status, 200)
            self.assertIn("Decisions 0", sheet)
            self.assertIn("No exclusion decision has been recorded", sheet)
            status, raw = empty.get("/exclusion-decisions.csv")
            self.assertEqual(status, 200)
            self.assertEqual(len(raw.strip().splitlines()), 1)
        finally:
            empty.close()


if __name__ == "__main__":
    unittest.main()
