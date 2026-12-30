"""Median guideline decisions per actor across batches.

Hand-calculated first: Lead5295 records 3 guideline decisions
across two batches, Dana5295 records 2 and Mona5295 records 1,
so the per-actor counts sort to 1/2/3 and the median is 2.00
beside Decisions 6 on the printable register and every CSV row.
Adding Delta5295 with 4 decisions makes the counts 1/2/3/4 and
the even median (2 + 3) / 2 = 2.50 beside Decisions 10. A
decision with no recorded actor stays outside, an actor with no
recorded decision is not invented as a zero, and with no named
actor at all the median is undefined, never 0. Unit counts
7/1/7/12 sort to 1/7/7/12, median 7.
"""

import csv
import io
import unittest
from fractions import Fraction

from labelward.import_csv import parse_csv
from labelward.pages.guideline_decisions_print import (
    median_all_guideline_decisions_per_actor,
)
from labelward.store_guideline_version import GuidelineDecisionRow
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def entries(counts: dict[str, int]) -> list[GuidelineDecisionRow]:
    return [
        {
            "decision": "version withdrawn",
            "batch": "Batch5295",
            "version": "v1",
            "acknowledgement": "",
            "old_value": "standing",
            "new_value": "withdrawn",
            "reason": "superseded",
            "actor": actor,
            "created_at": "2027-02-01T00:00:00+00:00",
        }
        for actor, count in counts.items()
        for _ in range(count)
    ]


class AllGuidelineMedianActor5295Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(self, name: str) -> int:
        result = parse_csv("id,text\nt-1,one\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            name, "classification", LABELS, "csv", result
        )
        return int(batch_id)

    def csv_rows(self) -> list[list[str]]:
        status, raw, _ = self.day.request("GET", "/guideline/decisions.csv")
        self.assertEqual(status, 200)
        return list(csv.reader(io.StringIO(raw.decode())))

    def test_median_beside_register_and_csv(self) -> None:
        status, sheet = self.day.get("/guideline/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn(
            "Median guideline decisions per actor across batches: undefined",
            sheet,
        )
        self.assertEqual(
            self.csv_rows(),
            [
                [
                    "decision",
                    "batch",
                    "version",
                    "acknowledgement",
                    "from",
                    "to",
                    "reason",
                    "by",
                    "when",
                    "median_guideline_decisions_per_batch",
                    "median_all_guideline_decisions_per_actor",
                ]
            ],
        )

        alpha = self.batch("Alpha5295")
        beta = self.batch("Beta5295")
        alpha_version = self.store.add_guideline_version(
            alpha, "v1", "2027-02-01", "Rules", "Lead5295"
        )
        beta_version = self.store.add_guideline_version(
            beta, "v1", "2027-02-01", "Rules", "Lead5295"
        )
        self.store.correct_guideline_version(
            alpha,
            alpha_version,
            "v2",
            "2027-02-03",
            "Rules clarified",
            "clarified",
            "Lead5295",
        )
        self.store.withdraw_guideline_version(
            beta, beta_version, "superseded", "Lead5295"
        )
        self.store.restore_guideline_version(
            beta, beta_version, "still current", "Lead5295"
        )
        self.store.correct_guideline_version(
            beta,
            beta_version,
            "v2",
            "2027-02-04",
            "Rules clarified",
            "clarified",
            "Dana5295",
        )
        self.store.withdraw_guideline_version(
            alpha, alpha_version, "superseded", "Dana5295"
        )
        self.store.restore_guideline_version(
            alpha, alpha_version, "still current", "Mona5295"
        )

        status, sheet = self.day.get("/guideline/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 6", sheet)
        self.assertIn(
            "Median guideline decisions per actor across batches: 2.00",
            sheet,
        )
        rows = self.csv_rows()
        self.assertEqual(len(rows), 1 + 6)
        self.assertEqual(rows[0][-1], "median_all_guideline_decisions_per_actor")
        self.assertTrue(all(row[-1] == "2.00" for row in rows[1:]))

        gamma = self.batch("Gamma5295")
        gamma_version = self.store.add_guideline_version(
            gamma, "v1", "2027-02-01", "Rules", "Delta5295"
        )
        self.store.correct_guideline_version(
            gamma,
            gamma_version,
            "v2",
            "2027-02-03",
            "Rules clarified",
            "clarified",
            "Delta5295",
        )
        self.store.withdraw_guideline_version(
            gamma, gamma_version, "superseded", "Delta5295"
        )
        self.store.restore_guideline_version(
            gamma, gamma_version, "still current", "Delta5295"
        )
        self.store.withdraw_guideline_version(
            gamma, gamma_version, "superseded again", "Delta5295"
        )

        status, sheet = self.day.get("/guideline/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 10", sheet)
        self.assertIn(
            "Median guideline decisions per actor across batches: 2.50",
            sheet,
        )
        rows = self.csv_rows()
        self.assertEqual(len(rows), 1 + 10)
        self.assertTrue(all(row[-1] == "2.50" for row in rows[1:]))

    def test_median_unit_edges(self) -> None:
        self.assertIsNone(median_all_guideline_decisions_per_actor([]))
        self.assertIsNone(
            median_all_guideline_decisions_per_actor(entries({"": 2, "   ": 3}))
        )
        self.assertEqual(
            median_all_guideline_decisions_per_actor(
                entries(
                    {
                        "Alpha5295": 7,
                        "Beta5295": 1,
                        "Gamma5295": 7,
                        "Delta5295": 12,
                        "": 5,
                        "   ": 2,
                    }
                )
            ),
            Fraction(7),
        )
        self.assertEqual(
            median_all_guideline_decisions_per_actor(
                entries({"Alpha5295": 3, "Beta5295": 4})
            ),
            Fraction(7, 2),
        )
        self.assertEqual(
            median_all_guideline_decisions_per_actor(entries({"Alpha5295": 5})),
            Fraction(5),
        )
        self.assertEqual(
            median_all_guideline_decisions_per_actor(
                entries({" Alpha5295 ": 2, "Alpha5295": 1, "Beta5295": 1})
            ),
            Fraction(2),
        )


if __name__ == "__main__":
    unittest.main()
