"""A full month: four batches in one database.

Expected numbers are computed independently of the program.
Sara + Omar start, Omar leaves after batch B, Layla joins before
batch C, batch D is sent back and reworked after a blocked delivery
attempt, and the monthly report must reconcile with the batch sum.
"""

import json
import unittest
from datetime import date
from typing import TypedDict
from unittest import mock

from labelward import exporters, store_common
from labelward.importers import parse_csv
from labelward.store import Store, StoreError
from labelward.store_batches_assign import LabelerQueueRow
from labelward.store_batches_labelers import LabelerRow
from tests.http_helper import HttpDay

# This file speaks about December 2026, so today is pinned inside
# the file to 2026-12-29 (the suite pin is 2030-01-01); no
# expected number changes.
_pin = mock.patch.object(store_common, "today", lambda: date(2026, 12, 29))


def setUpModule() -> None:
    _pin.start()


def tearDownModule() -> None:
    _pin.stop()


class MonthIds(TypedDict):
    a: int
    b: int
    c: int
    d: int
    sara: LabelerRow
    omar: LabelerRow
    layla: LabelerRow


LABELS = ["positive", "negative", "neutral"]
SARA, OMAR, LAYLA = "Sara", "Omar", "Layla"
PERIOD = ("2026-12-01", "2026-12-31")


def make_batch(store: Store, name: str, count: int) -> int:
    lines = ["id,text"] + [
        f"{i},message {name} number {i}" for i in range(1, count + 1)
    ]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


def assignments(store: Store, batch_id: int) -> dict[tuple[str, str], LabelerQueueRow]:
    out: dict[tuple[str, str], LabelerQueueRow] = {}
    for labeler in store.list_labelers():
        for a in store.assignments_for_labeler(labeler["id"]):
            if a["batch_id"] == batch_id:
                out[(a["external_id"], labeler["name"])] = a
    return out


def submit(store: Store, batch_id: int, answers: dict[tuple[str, str], str]) -> None:
    by_key = assignments(store, batch_id)
    for (external_id, name), label in answers.items():
        assignment = by_key[(external_id, name)]
        store.submit(assignment["id"], [{"label": label, "bbox": None, "coord": None}])


def adjudicate(store: Store, batch_id: int, external_id: str, label: str) -> None:
    item = {i["external_id"]: i for i in store.list_items(batch_id)}[external_id]
    store.adjudicate(
        item["id"],
        [{"label": label, "bbox": None, "coord": None}],
        "Lead decision recorded for the month fixture.",
        "Layla",
    )


def build_month(store: Store) -> MonthIds:
    sara, _ = store.add_labeler(SARA)
    omar, _ = store.add_labeler(OMAR)

    a = make_batch(store, "Month A", 10)
    store.assign_batch(a, [sara["id"], omar["id"]], 10)
    answers: dict[tuple[str, str], str] = {}
    for i in range(1, 5):
        answers[(str(i), SARA)] = answers[(str(i), OMAR)] = "positive"
    for i in range(5, 9):
        answers[(str(i), SARA)] = answers[(str(i), OMAR)] = "negative"
    answers[("9", SARA)], answers[("9", OMAR)] = "positive", "negative"
    answers[("10", SARA)], answers[("10", OMAR)] = "negative", "positive"
    submit(store, a, answers)
    adjudicate(store, a, "9", "positive")
    adjudicate(store, a, "10", "positive")
    exporters.make_delivery(store, a, "csv", created_by="Layla")

    b = make_batch(store, "Month B", 8)
    store.assign_batch(b, [sara["id"], omar["id"]], 4)
    submit(
        store,
        b,
        {
            ("1", SARA): "positive",
            ("1", OMAR): "positive",
            ("3", SARA): "negative",
            ("3", OMAR): "negative",
            ("5", SARA): "positive",
            ("5", OMAR): "negative",
            ("7", SARA): "positive",
            ("7", OMAR): "positive",
            ("2", SARA): "positive",
            ("6", SARA): "negative",
            ("4", OMAR): "positive",
            ("8", OMAR): "negative",
        },
    )
    adjudicate(store, b, "5", "negative")
    store.accept_all_singles(b, "Layla", "Singles checked for delivery.")
    exporters.make_delivery(store, b, "csv", created_by="Layla")

    store.mark_labeler_left(omar["id"], "Left the team", "Layla")
    layla, _ = store.add_labeler(LAYLA)

    c = make_batch(store, "Month C", 6)
    store.assign_batch(c, [sara["id"], layla["id"]], 6)
    answers = {}
    for i in range(1, 4):
        answers[(str(i), SARA)] = answers[(str(i), LAYLA)] = "positive"
    for i in range(4, 6):
        answers[(str(i), SARA)] = answers[(str(i), LAYLA)] = "negative"
    answers[("6", SARA)], answers[("6", LAYLA)] = "positive", "negative"
    submit(store, c, answers)
    adjudicate(store, c, "6", "positive")
    exporters.make_delivery(store, c, "csv", created_by="Layla")

    d = make_batch(store, "Month D", 5)
    store.assign_batch(d, [sara["id"], layla["id"]], 2)
    submit(
        store,
        d,
        {
            ("1", SARA): "negative",
            ("1", LAYLA): "negative",
            ("3", SARA): "positive",
            ("3", LAYLA): "negative",
            ("2", SARA): "positive",
            ("4", LAYLA): "negative",
        },
    )
    item5 = {i["external_id"]: i for i in store.list_items(d)}["5"]
    store.exclude_item(item5["id"], "Duplicate message", "Layla")
    # Delivery attempt is blocked; the batch goes back instead.
    try:
        exporters.make_delivery(store, d, "csv", created_by="Layla")
        raise AssertionError("delivery should have been blocked")
    except StoreError:
        pass
    layla_task3 = assignments(store, d)[("3", LAYLA)]
    store.request_rework(layla_task3["id"], "Re-read: the thanks is explicit.", "Layla")
    store.submit(
        layla_task3["id"], [{"label": "positive", "bbox": None, "coord": None}]
    )
    store.accept_all_singles(d, "Layla", "Singles checked for delivery.")
    exporters.make_delivery(store, d, "csv", created_by="Layla")
    return {"a": a, "b": b, "c": c, "d": d, "sara": sara, "omar": omar, "layla": layla}


class MonthTest(unittest.TestCase):
    store: Store
    ids: MonthIds

    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.ids = build_month(self.store)

    def tearDown(self) -> None:
        self.store.close()

    def test_month_reconciles_with_batch_sum(self) -> None:
        month = self.store.month(*PERIOD)
        totals = month["totals"]
        self.assertEqual(
            (
                totals["imported"],
                totals["delivered"],
                totals["excluded"],
                totals["unlabeled"],
            ),
            (29, 28, 1, 0),
        )
        self.assertEqual(
            totals["final_counts"],
            {"agreed": 18, "adjudicated": 4, "single-labeled": 6},
        )
        self.assertEqual(
            totals["per_label_final"], {"positive": 16, "negative": 12, "neutral": 0}
        )
        self.assertEqual(totals["delivery_versions"], 4)
        self.assertEqual(
            (
                totals["rework_sent_back"],
                totals["rework_reworked"],
                totals["rework_recalled"],
                totals["rework_still_open"],
            ),
            (1, 1, 0, 0),
        )
        self.assertEqual(len(month["batches"]), 4)
        for key in ("imported", "delivered", "excluded", "unlabeled"):
            self.assertEqual(totals[key], sum(b[key] for b in month["batches"]), key)

    def test_pooled_agreement_original_and_current(self) -> None:
        month = self.store.month(*PERIOD)
        original, current = month["pooled_original"], month["pooled"]
        self.assertEqual((original["raw_agreed"], original["raw_compared"]), (17, 22))
        self.assertAlmostEqual(original["raw_agreement"], 17 / 22, places=9)
        self.assertAlmostEqual(original["alpha"], 268 / 483, places=9)
        self.assertEqual((current["raw_agreed"], current["raw_compared"]), (18, 22))
        self.assertAlmostEqual(current["alpha"], 77 / 120, places=9)
        pairs = {(p["labeler_a"], p["labeler_b"]): p for p in original["pairwise"]}
        self.assertAlmostEqual(pairs[(SARA, OMAR)]["kappa"], 4 / 7, places=9)
        self.assertAlmostEqual(pairs[(SARA, LAYLA)]["kappa"], 9 / 17, places=9)
        current_pairs = {
            (p["labeler_a"], p["labeler_b"]): p for p in current["pairwise"]
        }
        self.assertAlmostEqual(current_pairs[(SARA, OMAR)]["kappa"], 4 / 7, places=9)
        self.assertAlmostEqual(current_pairs[(SARA, LAYLA)]["kappa"], 3 / 4, places=9)

    def test_per_labeler_month_totals_and_leaving(self) -> None:
        month = self.store.month(*PERIOD)
        people = {p["name"]: p for p in month["per_labeler"]}
        sara, omar, layla = people[SARA], people[OMAR], people[LAYLA]
        self.assertEqual(
            (
                sara["batches"],
                sara["assignments"],
                sara["submitted"],
                sara["matched_final_original"],
                sara["compared_final_original"],
                sara["matched_final"],
                sara["compared_final"],
            ),
            (4, 26, 25, 20, 22, 20, 22),
        )
        self.assertEqual(
            (
                omar["batches"],
                omar["assignments"],
                omar["submitted"],
                omar["matched_final"],
                omar["compared_final"],
                omar["status"],
            ),
            (2, 16, 16, 13, 14, "left"),
        )
        self.assertTrue(omar["left_at"])
        self.assertEqual(omar["left_reason"], "Left the team")
        self.assertEqual(
            (
                layla["batches"],
                layla["assignments"],
                layla["submitted"],
                layla["matched_final_original"],
                layla["compared_final_original"],
                layla["matched_final"],
                layla["compared_final"],
                layla["rework_sent_back"],
                layla["rework_reworked"],
                layla["rework_still_open"],
            ),
            (2, 9, 9, 6, 8, 7, 8, 1, 1, 0),
        )

    def test_left_labeler_gets_no_new_assignments(self) -> None:
        batch = make_batch(self.store, "Month E", 2)
        with self.assertRaises(StoreError) as caught:
            self.store.assign_batch(
                batch, [self.ids["sara"]["id"], self.ids["omar"]["id"]], 1
            )
        self.assertIn(OMAR, str(caught.exception))
        self.assertIn("left", str(caught.exception))
        # Nothing was assigned by the refused call.
        self.assertEqual(assignments(self.store, batch), {})
        # Reassigning pending work to someone who left is refused too.
        self.store.assign_batch(batch, [self.ids["sara"]["id"]], 0)
        pending = assignments(self.store, batch)[("1", SARA)]
        with self.assertRaises(StoreError):
            self.store.reassign_assignment(pending["id"], self.ids["omar"]["id"])

    def test_reactivate_is_the_undo_for_leaving(self) -> None:
        with self.assertRaises(StoreError):
            self.store.mark_labeler_left(self.ids["omar"]["id"], "", "Layla")
        self.store.reactivate_labeler(
            self.ids["omar"]["id"], "Recorded against the wrong person", "Layla"
        )
        omar = self.store.get_labeler(self.ids["omar"]["id"])
        assert omar is not None
        self.assertEqual(omar["status"], "active")
        self.assertIsNone(omar["left_at"])
        batch = make_batch(self.store, "Month F", 2)
        outcome = self.store.assign_batch(
            batch, [self.ids["sara"]["id"], self.ids["omar"]["id"]], 1
        )
        self.assertGreater(outcome["created"], 0)

    def test_monthly_report_md_and_json(self) -> None:
        md = exporters.monthly_report(self.store, *PERIOD).decode("utf-8")
        self.assertIn(
            "Imported 29 = delivered 28 + ready 0 + excluded 1 + unlabeled 0", md
        )
        self.assertIn("Month A", md)
        self.assertIn(OMAR, md)
        self.assertIn("left", md)
        self.assertIn("17/22", md)
        self.assertIn("18/22", md)
        payload = json.loads(
            exporters.monthly_report_json(self.store, *PERIOD).decode("utf-8")
        )
        self.assertEqual(payload["totals"]["imported"], 29)
        self.assertEqual(payload["period"], {"start": PERIOD[0], "end": PERIOD[1]})
        self.assertEqual(len(payload["batches"]), 4)

    def test_period_is_chosen_not_assumed(self) -> None:
        with self.assertRaises(StoreError):
            self.store.month("", "")
        with self.assertRaises(StoreError):
            self.store.month("2026-12-31", "2026-12-01")
        empty = self.store.month("2025-01-01", "2025-01-31")
        self.assertEqual(empty["totals"]["imported"], 0)
        self.assertEqual(empty["batches"], [])


class MonthScreenTest(unittest.TestCase):
    def test_month_page_and_downloads_over_http(self) -> None:
        http = HttpDay()
        try:
            build_month(http.store)
            status, page = http.get(f"/month?start={PERIOD[0]}&end={PERIOD[1]}")
            self.assertEqual(status, 200)
            self.assertIn("Imported 29", page)
            self.assertIn("delivered 28", page)
            self.assertIn(OMAR, page)
            status, md = http.get(f"/month/report.md?start={PERIOD[0]}&end={PERIOD[1]}")
            self.assertEqual(status, 200)
            self.assertIn("Imported 29 = delivered 28", md)
            status, raw = http.get(
                f"/month/report.json?start={PERIOD[0]}&end={PERIOD[1]}"
            )
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(raw)["totals"]["delivered"], 28)
            status, labelers = http.get("/labelers")
            self.assertIn("left", labelers)
        finally:
            http.close()


if __name__ == "__main__":
    unittest.main()
