"""Median guideline decisions per batch beside the register.

Hand-calculated first: Alpha4985 records 3 guideline decisions,
Beta4985 1, Gamma4985 2, and a quiet batch none. Counts sorted
1/2/3, so the median is 2.00 beside Decisions 6 on the printable
register and every CSV row. Adding Delta4985 with 4 decisions
gives counts 1/2/3/4 and median (2+3)/2 = 2.50. An empty
register is undefined, never 0, and its CSV is header only.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.guideline_decisions_print import (
    median_guideline_decisions_per_batch,
    median_guideline_decisions_per_batch_text,
)
from labelward.store_guideline_version import GuidelineDecisionRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class GuidelineMedianDecisions4985Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def _batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        return batch_id

    def _decisions(self, name: str, count: int) -> None:
        """Record exactly ``count`` guideline decisions for a batch."""
        batch_id = self._batch(name)
        version = self.store.add_guideline_version(
            batch_id, "v1", "2027-02-01", "Rules", "Lead4985"
        )
        if count >= 3:
            self.store.correct_guideline_version(
                batch_id,
                version,
                "v2",
                "2027-02-03",
                "Rules clarified",
                "clarified",
                "Lead4985",
            )
        if count >= 1:
            self.store.withdraw_guideline_version(
                batch_id, version, "superseded", "Lead4985"
            )
        if count >= 2:
            self.store.restore_guideline_version(
                batch_id, version, "still current", "Lead4985"
            )
        if count >= 4:
            self.store.withdraw_guideline_version(
                batch_id, version, "superseded again", "Lead4985"
            )

    def _csv_rows(self) -> list[list[str]]:
        status, raw, _ = self.day.request("GET", "/guideline/decisions.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw.decode())))

    def test_median_hand_calc(self) -> None:
        day = self.day
        status, sheet = day.get("/guideline/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("Median guideline decisions per batch: undefined", sheet)
        rows = self._csv_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][-2], "median_guideline_decisions_per_batch")
        self.assertEqual(rows[0][-1], "median_all_guideline_decisions_per_actor")

        self._decisions("Alpha4985", 3)
        self._decisions("Beta4985", 1)
        self._decisions("Gamma4985", 2)
        self._batch("Quiet4985")

        status, sheet = day.get("/guideline/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn("Median guideline decisions per batch: 2.00", sheet)
        rows = self._csv_rows()
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[0][-2], "median_guideline_decisions_per_batch")
        self.assertEqual([row[-2] for row in rows[1:]], ["2.00"] * 6)
        self.assertEqual(rows[0][-1], "median_all_guideline_decisions_per_actor")
        self.assertEqual([row[-1] for row in rows[1:]], ["6.00"] * 6)

        self._decisions("Delta4985", 4)
        status, sheet = day.get("/guideline/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn("Median guideline decisions per batch: 2.50", sheet)
        rows = self._csv_rows()
        self.assertEqual(len(rows), 11)
        self.assertEqual([row[-2] for row in rows[1:]], ["2.50"] * 10)
        self.assertEqual([row[-1] for row in rows[1:]], ["10.00"] * 10)

    def test_median_unit_edges(self) -> None:
        self.assertIsNone(median_guideline_decisions_per_batch([]))
        self.assertEqual(median_guideline_decisions_per_batch_text([]), "undefined")
        entries: list[GuidelineDecisionRow] = [
            {
                "decision": "version withdrawn",
                "batch": name,
                "version": "v1",
                "acknowledgement": "",
                "old_value": "",
                "new_value": "",
                "reason": "r",
                "actor": "a",
                "created_at": "2027-02-01",
            }
            for name, count in (("a", 7), ("b", 1), ("c", 7), ("d", 12))
            for _ in range(count)
        ]
        self.assertEqual(median_guideline_decisions_per_batch(entries), Fraction(7))


if __name__ == "__main__":
    unittest.main()
