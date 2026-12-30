"""Issued month/quarter/year reports.

Fixture: fixtures/annual/ — fiscal year from April, year imported
164 = delivered 161 + excluded 3, quarters are sums of months.
Live scenario: issue Apr-Jun months, issue Q1, correct a final,
then/now/delta moves and the issued files stay byte-identical;
a quarter with a missing month is refused naming it.
"""

from __future__ import annotations

import csv
import hashlib
import os
import unittest
from typing import TYPE_CHECKING

from labelward import exporters
from labelward.importers import parse_csv
from labelward.store import Store, StoreError
from tests.http_helper import HttpDay

if TYPE_CHECKING:
    from labelward.store_batches_assign import LabelerQueueRow
    from labelward.store_batches_types import ItemRow

LABELS = ["positive", "negative", "neutral"]
ROOT = os.path.join(os.path.dirname(__file__), "..", "fixtures", "annual")


def rows(name: str) -> list[dict[str, str]]:
    with open(os.path.join(ROOT, name), newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def make_batch(
    store: Store,
    name: str,
    created: str,
    answers: list[tuple[str, str, str | None]],
) -> tuple[int, dict[str, ItemRow]]:
    """answers: list of (sara, omar, adjudicated_or_None)."""
    lines = ["id,text"] + [f"{i},msg {name} {i}" for i in range(1, len(answers) + 1)]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result, recorded_date=created
    )
    store.db.execute(
        "UPDATE batches SET created_at = ? WHERE id = ?",
        (created + "T09:00:00Z", batch_id),
    )
    store.db.commit()
    sara = store._labeler_id("Sara")
    omar = store._labeler_id("Omar")
    store.assign_batch(batch_id, [sara, omar], len(answers))
    by_key: dict[tuple[str, str], LabelerQueueRow] = {}
    for labeler in store.list_labelers():
        for a in store.assignments_for_labeler(labeler["id"]):
            if a["batch_id"] == batch_id:
                by_key[(a["external_id"], labeler["name"])] = a
    items = {i["external_id"]: i for i in store.list_items(batch_id)}
    for index, (s_label, o_label, adjudicated) in enumerate(answers, 1):
        for name_, label in (("Sara", s_label), ("Omar", o_label)):
            store.submit(
                by_key[(str(index), name_)]["id"],
                [{"label": label, "bbox": None, "coord": None}],
            )
        if adjudicated:
            store.adjudicate(
                items[str(index)]["id"],
                [{"label": adjudicated, "bbox": None, "coord": None}],
                "Lead decision.",
                "Lead",
            )
    exporters.make_delivery(store, batch_id, "csv", created_by="Lead")
    return batch_id, items


class FixtureTest(unittest.TestCase):
    def test_year_164_is_161_plus_3_and_quarters_sum_months(self) -> None:
        months = rows("months.csv")
        quarters = rows("quarters-expected.csv")
        annual = {r["scope"]: r for r in rows("annual-expected.csv")}
        numeric = [k for k in months[0] if k not in ("fiscal_month", "calendar_month")]
        for qi, quarter in enumerate(quarters):
            for key in numeric:
                if key == "sendback_open":
                    continue  # open at period end, not a sum
                self.assertEqual(
                    int(quarter[key]),
                    sum(int(m[key]) for m in months[qi * 3 : qi * 3 + 3]),
                    f"{quarter['quarter']} {key}",
                )
        then = annual["annual_issued_then"]
        self.assertEqual(int(then["imported"]), 164)
        self.assertEqual(int(then["delivered"]) + int(then["excluded"]), 164)
        for key in numeric:
            if key == "sendback_open":
                continue
            self.assertEqual(int(then[key]), sum(int(q[key]) for q in quarters), key)

    def test_margins_feasible_and_denominators_defined(self) -> None:
        # A disagreement contributes one answer to two margins, so
        # margins with odd parity count at least the disagreements
        # and share their parity; June 10/6/0 with 1 disagreement
        # was impossible.
        for r in rows("margins.csv"):
            margins = [
                int(r[k])
                for k in ("answers_positive", "answers_negative", "answers_neutral")
            ]
            disagreed = int(r["compared_original"]) - int(r["agreed_original"])
            feasible = False
            for ab in range(disagreed + 1):
                for ac in range(disagreed - ab + 1):
                    bc = disagreed - ab - ac
                    rest = [
                        margins[0] - ab - ac,
                        margins[1] - ab - bc,
                        margins[2] - ac - bc,
                    ]
                    if all(x >= 0 and x % 2 == 0 for x in rest) and sum(
                        x // 2 for x in rest
                    ) == int(r["agreed_original"]):
                        feasible = True
            self.assertTrue(feasible, r)
            self.assertEqual(sum(margins), 2 * int(r["compared_original"]))
        # Denominator = submitted answers on tasks with a final
        # (double- or single-labeled); sum <= 2*compared + single.
        quarters = rows("quarters-expected.csv")
        for qi, q in enumerate(quarters, 1):
            denom = sum(
                int(r["denominator"])
                for r in rows("labelers.csv")
                if r["scope"] == f"Q{qi}"
            )
            self.assertLessEqual(
                denom, 2 * int(q["compared_original"]) + int(q["finals_single"]), q
            )


class IssuedPeriodsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.store.add_labeler("Sara")
        self.store.add_labeler("Omar")
        # April: 2 agreed positive, 1 adjudicated negative.
        self.april, self.april_items = make_batch(
            self.store,
            "Apr",
            "2027-04-10",
            [
                ("positive", "positive", None),
                ("positive", "positive", None),
                ("positive", "negative", "negative"),
            ],
        )
        make_batch(self.store, "May", "2027-05-10", [("negative", "negative", None)])
        make_batch(self.store, "Jun", "2027-06-10", [("neutral", "neutral", None)])

    def tearDown(self) -> None:
        self.store.close()

    def issue_months_q1(self) -> None:
        for month in ("2027-04", "2027-05", "2027-06"):
            self.store.issue_period(
                "month",
                month,
                issuer="Lead",
                issued_date="2027-07-01",
                note="close",
                no_note=False,
            )

    def test_fiscal_start_unchosen_then_named(self) -> None:
        self.assertIsNone(self.store.fiscal_start_month())
        with self.assertRaises(StoreError) as ctx:
            self.store.issue_period(
                "quarter", "2027-04", issuer="Lead", issued_date="2027-07-01", note="x"
            )
        self.assertIn("fiscal", str(ctx.exception).lower())
        with self.assertRaises(StoreError):
            self.store.set_fiscal_start_month("", actor="Lead")
        self.store.set_fiscal_start_month(4, actor="Lead")
        self.assertEqual(self.store.fiscal_start_month(), 4)

    def test_missing_month_refused_naming_it_nothing_issued(self) -> None:
        self.store.set_fiscal_start_month(4, actor="Lead")
        self.store.issue_period(
            "month", "2027-04", issuer="Lead", issued_date="2027-07-01", note="close"
        )
        with self.assertRaises(StoreError) as ctx:
            self.store.issue_period(
                "quarter",
                "2027-04",
                issuer="Lead",
                issued_date="2027-07-01",
                note="close",
            )
        self.assertIn("2027-05", str(ctx.exception))
        self.assertIn("2027-06", str(ctx.exception))
        self.assertEqual(
            [r for r in self.store.list_issued_periods() if r["level"] == "quarter"], []
        )

    def test_quarter_year_frozen_then_now_delta_after_correction(self) -> None:
        self.store.set_fiscal_start_month(4, actor="Lead")
        self.issue_months_q1()
        quarter = self.store.issue_period(
            "quarter",
            "2027-04",
            issuer="Lead",
            issued_date="2027-07-02",
            note="Q1 close",
        )
        self.assertEqual(quarter["totals"]["imported"], 5)
        self.assertEqual(
            quarter["totals"]["per_label_final"],
            {"positive": 2, "negative": 2, "neutral": 1},
        )
        self.assertEqual(
            hashlib.sha256(quarter["report_md"]).hexdigest(), quarter["md_sha256"]
        )
        # Empty months still issue (honest zeros), quarters then year.
        for month in (
            "2027-07",
            "2027-08",
            "2027-09",
            "2027-10",
            "2027-11",
            "2027-12",
            "2028-01",
            "2028-02",
            "2028-03",
        ):
            self.store.issue_period(
                "month", month, issuer="Lead", issued_date="2028-04-01", note="close"
            )
        for start in ("2027-07", "2027-10", "2028-01"):
            self.store.issue_period(
                "quarter", start, issuer="Lead", issued_date="2028-04-02", note="close"
            )
        year = self.store.issue_period(
            "year",
            "2027-04",
            issuer="Lead",
            issued_date="2028-04-03",
            note="year close",
        )
        self.assertEqual(year["totals"]["imported"], 5)
        self.assertEqual(len(year["child_versions"]), 4)

        item = self.april_items["3"]
        exporters.correct_final(
            self.store,
            item["id"],
            [{"label": "positive", "bbox": None, "coord": None}],
            new_fact="Customer confirmed thanks.",
            reason="Old final was wrong.",
            corrected_by="Lead",
        )
        view = self.store.period_view("quarter", "2027-04")
        self.assertEqual(view["then"]["per_label_final"]["negative"], 2)
        self.assertEqual(view["now"]["per_label_final"]["negative"], 1)
        self.assertEqual(view["now"]["per_label_final"]["positive"], 3)
        delta = {(d["measure"]): d for d in view["delta_lines"]}
        self.assertEqual(delta["final positive"]["delta"], 1)
        self.assertEqual(delta["final negative"]["delta"], -1)
        self.assertIn("Customer confirmed", delta["final positive"]["cause"])
        year_view = self.store.period_view("year", "2027-04")
        self.assertEqual(year_view["then"]["per_label_final"]["positive"], 2)
        self.assertEqual(year_view["now"]["per_label_final"]["positive"], 3)
        # Issued files byte-identical after the correction.
        again = self.store.get_issued_period(quarter["id"])
        self.assertEqual(again["report_md"], quarter["report_md"])
        self.assertEqual(again["report_json"], quarter["report_json"])

    def test_reissue_withdraw_rules(self) -> None:
        self.store.set_fiscal_start_month(4, actor="Lead")
        first = self.store.issue_period(
            "month", "2027-04", issuer="Lead", issued_date="2027-05-01", note="close"
        )
        with self.assertRaises(StoreError):
            self.store.issue_period(
                "month",
                "2027-04",
                issuer="Lead",
                issued_date="2027-05-02",
                note="again",
            )
        second = self.store.issue_period(
            "month",
            "2027-04",
            issuer="Lead",
            issued_date="2027-05-02",
            note="again",
            reason="Late batch found",
        )
        self.assertEqual(second["version_no"], 2)
        self.assertEqual(
            self.store.get_issued_period(first["id"])["report_md"], first["report_md"]
        )
        with self.assertRaises(StoreError):
            self.store.withdraw_issued_period(second["id"], "", "Lead")
        self.store.withdraw_issued_period(second["id"], "Wrong month", "Lead")
        with self.assertRaises(StoreError):
            self.store.withdraw_issued_period(second["id"], "again", "Lead")
        with self.assertRaises(StoreError):
            self.store.withdraw_issued_period(999999, "ghost", "Lead")

    def test_issue_requires_issuer_date_and_note_choice(self) -> None:
        self.store.set_fiscal_start_month(4, actor="Lead")
        for kwargs in (
            {"issuer": "", "issued_date": "2027-05-01", "note": "x"},
            {"issuer": "Lead", "issued_date": "", "note": "x"},
            {"issuer": "Lead", "issued_date": "2027-05-01", "note": ""},
        ):
            with self.assertRaises(StoreError):
                self.store.issue_period("month", "2027-04", **kwargs)
        ok = self.store.issue_period(
            "month",
            "2027-04",
            issuer="Lead",
            issued_date="2027-05-01",
            note="",
            no_note=True,
        )
        self.assertEqual(ok["version_no"], 1)


class PeriodsScreenTest(unittest.TestCase):
    def test_periods_page_and_issue_over_http(self) -> None:
        day = HttpDay()
        try:
            day.store.add_labeler("Sara")
            day.store.add_labeler("Omar")
            make_batch(day.store, "Apr", "2027-04-10", [("positive", "positive", None)])
            status, page = day.get("/periods")
            self.assertEqual(status, 200)
            self.assertIn("Fiscal year starts in", page)
            self.assertNotIn(
                "selected", page.split("Fiscal year starts in")[1].split("</select>")[0]
            )
            status, _, location = day.post_form(
                "/periods/fiscal", {"month": "4", "actor": "Lead"}
            )
            self.assertIn(status, (200, 303))
            status, _, location = day.post_form(
                "/periods/issue",
                {
                    "level": "month",
                    "period": "2027-04",
                    "issuer": "Lead",
                    "issued_date": "2027-05-01",
                    "note": "close",
                },
            )
            status, page = day.follow(location)
            self.assertIn("issued", page.lower())
            status, page = day.get("/periods?level=quarter&period=2027-04")
            self.assertIn("2027-05", page)  # missing month named
            self.assertIn("not issued", page.lower())
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
