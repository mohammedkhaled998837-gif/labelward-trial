"""Printable task exclusions register sheet and CSV per batch.

Hand-calculated first: 4 tasks. Exclude t-2 by "=Lead <3823>" why
"=duplicate <3823>", exclude t-3 by Mona why "broken source", then
un-exclude t-2 by Mona. Register: Exclusion events 3 = excluded 2 +
unexcluded 1, currently excluded 1 (t-3 only), newest first:
task_unexcluded "task t-2", task_excluded "task t-3 — broken
source", task_excluded "task t-2 — =duplicate <3823>". The
companion batch excluded nothing: 0 named empty, CSV header only.
Both read the same list_events rows as the batch screen's event
log, filtered to task_excluded/task_unexcluded.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str) -> int:
    result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\nt-4,four\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


class ExclusionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        self.main = make_batch(self.store, "Exclusions main")
        self.companion = make_batch(self.store, "Exclusions companion")
        items = {i["external_id"]: i for i in self.store.list_items(self.main)}
        self.store.exclude_item(items["t-2"]["id"], "=duplicate <3823>", "=Lead <3823>")
        self.store.exclude_item(items["t-3"]["id"], "broken source", "Mona")
        self.assertTrue(self.store.unexclude_item(items["t-2"]["id"], "Mona"))

    def tearDown(self) -> None:
        self.day.close()

    def test_printable_register_newest_first(self) -> None:
        day = self.day
        events = [
            e
            for e in self.store.list_events(
                self.main, self.store.count_events(self.main)
            )
            if e["kind"] in ("task_excluded", "task_unexcluded")
        ]
        self.assertEqual(
            [e["kind"] for e in events],
            ["task_unexcluded", "task_excluded", "task_excluded"],
        )

        status, page = day.get(f"/batch/{self.main}")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.main}/exclusions/print", page)
        self.assertIn(f"/batch/{self.main}/exclusions.csv", page)

        status, sheet = day.get(f"/batch/{self.main}/exclusions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable task exclusions", sheet)
        self.assertIn("Exclusion events 3", sheet)
        self.assertIn("Median exclusion events per actor: 1.50", sheet)
        self.assertIn("excluded 2", sheet)
        self.assertIn("unexcluded 1", sheet)
        self.assertIn("Currently excluded 1", sheet)
        self.assertIn("task t-3 — broken source", sheet)
        self.assertIn("task t-2 — =duplicate &lt;3823&gt;", sheet)
        self.assertIn("=Lead &lt;3823&gt;", sheet)
        self.assertLess(
            sheet.index("task_unexcluded"),
            sheet.index("task t-3 — broken source"),
        )
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = day.get(f"/batch/{self.main}/exclusions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "detail",
                "actor",
                "when",
                "median_exclusion_events_per_actor",
            ],
        )
        # Lead recorded 1 event and Mona 2, so the median is 1.50.
        self.assertEqual([r[4] for r in rows[1:]], ["1.50"] * 3)
        self.assertEqual(len(rows), 1 + 3)
        self.assertEqual(
            [r[0] for r in rows[1:]],
            ["task_unexcluded", "task_excluded", "task_excluded"],
        )
        self.assertEqual(rows[1][1], "task t-2")
        self.assertEqual(rows[2][1], "task t-3 — broken source")
        self.assertEqual(rows[3][1], "task t-2 — =duplicate <3823>")
        self.assertEqual(rows[3][2], "'=Lead <3823>")

    def test_empty_and_unknown(self) -> None:
        day = self.day
        status, sheet = day.get(f"/batch/{self.companion}/exclusions/print")
        self.assertEqual(status, 200)
        self.assertIn("Exclusion events 0", sheet)
        self.assertIn("No task has been excluded", sheet)
        status, raw = day.get(f"/batch/{self.companion}/exclusions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)
        for path in (
            "/batch/999999/exclusions/print",
            "/batch/999999/exclusions.csv",
        ):
            status, _ = day.get(path)
            self.assertEqual(status, 404, path)


if __name__ == "__main__":
    unittest.main()
