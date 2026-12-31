"""Correcting an old final in the open.

Expected numbers are computed independently of the program.
The old delivery/report are frozen versioned snapshots; a correction
creates a new version beside them, names its diff before saving, and
can be withdrawn, restoring the prior current version.
"""

import calendar
import hashlib
import json
import unittest
from datetime import date
from typing import TypedDict
from unittest import mock

from labelward import exporters, store_common
from labelward.importers import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError

# This file speaks about December 2026, so today is pinned inside
# the file to 2026-12-29 (the suite pin is 2030-01-01); no
# expected number changes.
_pin = mock.patch.object(store_common, "today", lambda: date(2026, 12, 29))


def setUpModule() -> None:
    _pin.start()


def tearDownModule() -> None:
    _pin.stop()


class Annotation(TypedDict):
    label: str
    bbox: None
    coord: None


class ItemRow(TypedDict):
    id: int
    external_id: str


class DeliveryRow(TypedDict):
    id: int
    version_no: int
    sha256: str
    content: bytes


LABELS = ["positive", "negative", "neutral"]
SARA, OMAR = "Sara", "Omar"
FACT = "Customer confirmed the refund landed on 2026-12-28."
REASON = "Old adjudication read the promise, not the landed refund."


def ann(label: str) -> list[Annotation]:
    return [{"label": label, "bbox": None, "coord": None}]


def make_batch(store: Store, name: str, count: int) -> int:
    lines = ["id,text"] + [f"{i},message {i}" for i in range(1, count + 1)]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    return int(batch_id)


def items(store: Store, batch_id: int) -> dict[str, ItemRow]:
    return {i["external_id"]: i for i in store.list_items(batch_id)}


def submit(store: Store, batch_id: int, answers: dict[tuple[str, str], str]) -> None:
    by_key = {}
    for labeler in store.list_labelers():
        for a in store.assignments_for_labeler(labeler["id"]):
            if a["batch_id"] == batch_id:
                by_key[(a["external_id"], labeler["name"])] = a
    for (external_id, name), label in answers.items():
        store.submit(by_key[(external_id, name)]["id"], ann(label))


def build_main(
    store: Store,
) -> tuple[int, int, dict[str, ItemRow], dict[str, DeliveryRow]]:
    sara, _ = store.add_labeler(SARA)
    omar, _ = store.add_labeler(OMAR)
    main = make_batch(store, "Correction main", 6)
    store.assign_batch(main, [sara["id"], omar["id"]], 6)
    submit(
        store,
        main,
        {
            ("1", SARA): "positive",
            ("1", OMAR): "positive",
            ("2", SARA): "negative",
            ("2", OMAR): "negative",
            ("3", SARA): "positive",
            ("3", OMAR): "negative",
            ("4", SARA): "negative",
            ("4", OMAR): "positive",
            ("5", SARA): "neutral",
            ("5", OMAR): "neutral",
            ("6", SARA): "positive",
            ("6", OMAR): "positive",
        },
    )
    by_id = items(store, main)
    store.adjudicate(
        by_id["3"]["id"], ann("negative"), "Promise sounded empty.", "Layla"
    )
    store.adjudicate(
        by_id["4"]["id"], ann("negative"), "Complaint, no resolution.", "Layla"
    )
    companion = make_batch(store, "Correction companion", 2)
    store.assign_batch(companion, [sara["id"], omar["id"]], 2)
    submit(
        store,
        companion,
        {
            ("1", SARA): "positive",
            ("1", OMAR): "positive",
            ("2", SARA): "negative",
            ("2", OMAR): "negative",
        },
    )
    exporters.make_delivery(store, companion, "csv", created_by="Layla")
    deliveries = {}
    for fmt in ("label_studio", "csv", "report", "report_json"):
        deliveries[fmt] = exporters.make_delivery(store, main, fmt, created_by="Layla")
    return main, companion, by_id, deliveries


def period_of(store: Store, batch_id: int) -> tuple[str, str]:
    # The month report files a batch under its recorded date, which
    # follows the pinned day, not the computer's clock.
    recorded = store.get_batch(batch_id)["recorded_date"]
    year, month = int(recorded[:4]), int(recorded[5:7])
    last = calendar.monthrange(year, month)[1]
    return f"{year:04d}-{month:02d}-01", f"{year:04d}-{month:02d}-{last:02d}"


def hashes(store: Store, batch_id: int) -> dict[int, tuple[str, str]]:
    return {
        d["id"]: (
            d["sha256"],
            hashlib.sha256(store.get_delivery(d["id"])["content"]).hexdigest(),
        )
        for d in store.list_deliveries(batch_id)
    }


class FinalCorrectionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        (self.main, self.companion, self.by_id, self.v1) = build_main(self.store)
        self.period = period_of(self.store, self.main)
        self.assertEqual(self.period, ("2026-12-01", "2026-12-31"))

    def tearDown(self) -> None:
        self.store.close()

    def test_v1_is_frozen_versioned_snapshot(self) -> None:
        versions = self.store.list_delivery_versions(self.main)
        self.assertEqual([v["version_no"] for v in versions], [1])
        self.assertEqual(versions[0]["status"], "current")
        for delivery in self.v1.values():
            self.assertEqual(delivery["version_no"], 1)
            self.assertEqual(
                delivery["sha256"], hashlib.sha256(delivery["content"]).hexdigest()
            )
        report = self.v1["report"]["content"].decode("utf-8")
        self.assertIn("Delivery version: 1", report)
        payload = json.loads(self.v1["report_json"]["content"])
        self.assertEqual(payload["delivery_version"], 1)

    def test_preview_names_diff_and_changes_nothing(self) -> None:
        before = hashes(self.store, self.main)
        preview = exporters.preview_final_correction(
            self.store, self.by_id["3"]["id"], ann("positive"), FACT, REASON, "Layla"
        )
        self.assertEqual(preview["affected_batches"], ["Correction main"])
        self.assertEqual(
            preview["affected_month"], {"start": self.period[0], "end": self.period[1]}
        )
        lines = "\n".join(preview["diff_lines"])
        for expected in (
            "Task 3 final: negative (adjudicated) -> positive (adjudicated)",
            "Final label `positive`: 2 -> 3 (+1)",
            "Final label `negative`: 3 -> 2 (-1)",
            "Agreement current raw: 4/6 = 0.6667 -> 4/6 = 0.6667 (delta 0)",
            "kappa",
            "0.4545 -> 0.4545 (delta 0)",
            "alpha 0.5000 -> 0.5000 (delta 0)",
            f"{SARA} profile current matched final: 5/6 -> 6/6",
            f"{OMAR} profile current matched final: 5/6 -> 4/6",
            "Month final label `positive`: 3 -> 4 (+1)",
            "Month final label `negative`: 4 -> 3 (-1)",
            f"Month {SARA} matched final: 7/8 -> 8/8",
            f"Month {OMAR} matched final: 7/8 -> 6/8",
        ):
            self.assertIn(expected, lines)
        self.assertEqual(hashes(self.store, self.main), before)
        self.assertEqual(
            self.store.item_state(self.by_id["3"]["id"])["final"]["label"], "negative"
        )
        self.assertEqual(self.store.list_final_corrections(self.main), [])

    def test_blank_or_same_correction_refused_hash_proof(self) -> None:
        before = hashes(self.store, self.main)
        for fact, reason, by, label in (
            ("", REASON, "Layla", "positive"),
            (FACT, "  ", "Layla", "positive"),
            (FACT, REASON, "", "positive"),
            (FACT, REASON, "Layla", "negative"),
        ):
            with self.assertRaises(StoreError):
                exporters.correct_final(
                    self.store, self.by_id["3"]["id"], ann(label), fact, reason, by
                )
        self.assertEqual(hashes(self.store, self.main), before)
        self.assertEqual(self.store.list_final_corrections(self.main), [])

    def test_direct_readjudication_after_delivery_refused(self) -> None:
        before = hashes(self.store, self.main)
        with self.assertRaises(StoreError) as caught:
            self.store.adjudicate(
                self.by_id["3"]["id"], ann("positive"), "Quiet change.", "Layla"
            )
        self.assertIn("correction", str(caught.exception).lower())
        with self.assertRaises(StoreError):
            self.store.undo_adjudication(self.by_id["3"]["id"], "Layla")
        self.assertEqual(hashes(self.store, self.main), before)
        self.assertEqual(
            self.store.item_state(self.by_id["3"]["id"])["final"]["label"], "negative"
        )

    def test_correction_creates_v2_beside_byte_identical_v1(self) -> None:
        before = {
            fmt: (d["id"], d["content"], d["sha256"]) for fmt, d in self.v1.items()
        }
        correction = exporters.correct_final(
            self.store, self.by_id["3"]["id"], ann("positive"), FACT, REASON, "Layla"
        )
        self.assertEqual(correction["previous_label"], "negative")
        self.assertEqual(correction["previous_provenance"], "adjudicated")
        self.assertEqual(correction["previous_reason"], "Promise sounded empty.")
        self.assertEqual(correction["previous_by"], "Layla")
        self.assertEqual(correction["previous_version_no"], 1)
        self.assertEqual(correction["version_no"], 2)
        self.assertEqual(correction["new_fact"], FACT)
        self.assertEqual(correction["reason"], REASON)
        self.assertEqual(correction["status"], "current")
        for fmt, (delivery_id, content, sha) in before.items():
            old = self.store.get_delivery(delivery_id)
            self.assertEqual(old["content"], content, fmt)
            self.assertEqual(old["sha256"], sha, fmt)
        versions = self.store.list_delivery_versions(self.main)
        self.assertEqual(
            [(v["version_no"], v["status"]) for v in versions],
            [(1, "superseded"), (2, "current")],
        )
        v2 = [d for d in self.store.list_deliveries(self.main) if d["version_no"] == 2]
        self.assertEqual(
            {d["format"] for d in v2}, {"label_studio", "csv", "report", "report_json"}
        )
        for d in v2:
            self.assertIn("-v2-", d["filename"])
            full = self.store.get_delivery(d["id"])
            self.assertEqual(d["sha256"], hashlib.sha256(full["content"]).hexdigest())
        report = self.store.get_delivery(
            [d for d in v2 if d["format"] == "report"][0]["id"]
        )["content"].decode("utf-8")
        self.assertIn("Delivery version: 2", report)
        self.assertIn(FACT, report)
        self.assertIn("Promise sounded empty.", report)
        self.assertIn("Final label `positive`: 2 -> 3 (+1)", report)
        for _, _, sha in before.values():
            self.assertIn(sha, report)
        payload = json.loads(
            self.store.get_delivery(
                [d for d in v2 if d["format"] == "report_json"][0]["id"]
            )["content"]
        )
        self.assertEqual(payload["delivery_version"], 2)
        self.assertEqual(payload["corrections"][0]["previous_label"], "negative")
        quality = self.store.quality(self.main)
        self.assertEqual(
            quality["per_label_final"], {"positive": 3, "negative": 2, "neutral": 1}
        )
        self.assertEqual(quality["final_counts"], {"agreed": 4, "adjudicated": 2})

    def test_month_shows_then_now_delta_never_restates(self) -> None:
        exporters.correct_final(
            self.store, self.by_id["3"]["id"], ann("positive"), FACT, REASON, "Layla"
        )
        month = self.store.month(*self.period)
        self.assertEqual(
            month["totals"]["per_label_final"],
            {"positive": 4, "negative": 3, "neutral": 1},
        )
        self.assertEqual(
            month["totals_then"]["per_label_final"],
            {"positive": 3, "negative": 4, "neutral": 1},
        )
        self.assertEqual(
            month["totals_delta"]["per_label_final"],
            {"positive": 1, "negative": -1, "neutral": 0},
        )
        self.assertEqual(len(month["corrections"]), 1)
        row = [b for b in month["batches"] if b["batch_id"] == self.main][0]
        self.assertEqual(
            row["per_label_final_then"], {"positive": 2, "negative": 3, "neutral": 1}
        )
        self.assertEqual(
            row["per_label_final"], {"positive": 3, "negative": 2, "neutral": 1}
        )
        md = exporters.monthly_report(self.store, *self.period).decode("utf-8")
        self.assertIn("Corrections to delivered finals", md)
        self.assertIn("then", md)
        self.assertIn("positive 3 -> 4 (+1)", md)
        payload = json.loads(exporters.monthly_report_json(self.store, *self.period))
        self.assertEqual(payload["totals_then"]["per_label_final"]["positive"], 3)
        self.assertEqual(payload["corrections"][0]["new_fact"], FACT)

    def test_withdraw_restores_prior_current_version(self) -> None:
        correction = exporters.correct_final(
            self.store, self.by_id["3"]["id"], ann("positive"), FACT, REASON, "Layla"
        )
        with self.assertRaises(StoreError):
            exporters.withdraw_final_correction(
                self.store, correction["id"], "", "Layla"
            )
        withdrawn = exporters.withdraw_final_correction(
            self.store,
            correction["id"],
            "Refund confirmation was for another order.",
            "Layla",
        )
        self.assertEqual(withdrawn["status"], "withdrawn")
        self.assertEqual(
            self.store.item_state(self.by_id["3"]["id"])["final"]["label"], "negative"
        )
        versions = self.store.list_delivery_versions(self.main)
        self.assertEqual(
            [(v["version_no"], v["status"]) for v in versions],
            [(1, "current"), (2, "withdrawn")],
        )
        month = self.store.month(*self.period)
        self.assertEqual(
            month["totals"]["per_label_final"],
            {"positive": 3, "negative": 4, "neutral": 1},
        )
        self.assertEqual(
            month["totals_then"]["per_label_final"], month["totals"]["per_label_final"]
        )
        kinds = [e["kind"] for e in self.store.list_events(self.main)]
        self.assertIn("final_corrected", kinds)
        self.assertIn("final_correction_withdrawn", kinds)


class SingleAndAgreedCorrectionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.sara, _ = self.store.add_labeler(SARA)
        self.omar, _ = self.store.add_labeler(OMAR)

    def tearDown(self) -> None:
        self.store.close()

    def test_single_acceptance_correction(self) -> None:
        batch = make_batch(self.store, "Single correction", 1)
        self.store.assign_batch(batch, [self.sara["id"]], 0)
        submit(self.store, batch, {("1", SARA): "positive"})
        item = items(self.store, batch)["1"]
        self.store.accept_single(item["id"], "Layla", "Checked alone.")
        exporters.make_delivery(self.store, batch, "csv", created_by="Layla")
        preview = exporters.preview_final_correction(
            self.store,
            item["id"],
            ann("negative"),
            "Customer cancelled after delivery.",
            REASON,
            "Layla",
        )
        lines = "\n".join(preview["diff_lines"])
        self.assertIn(
            "Task 1 final: positive (single-labeled) -> negative (adjudicated)", lines
        )
        self.assertIn(f"{SARA} profile current matched final: 0/0 -> 0/1", lines)
        correction = exporters.correct_final(
            self.store,
            item["id"],
            ann("negative"),
            "Customer cancelled after delivery.",
            REASON,
            "Layla",
        )
        self.assertEqual(correction["previous_provenance"], "single-labeled")
        quality = self.store.quality(batch)
        self.assertEqual(quality["final_counts"], {"adjudicated": 1})
        self.assertEqual(quality["per_label_final"]["negative"], 1)
        # Baseline report files were frozen into v1 beside the CSV.
        v1_formats = {
            d["format"]
            for d in self.store.list_deliveries(batch)
            if d["version_no"] == 1
        }
        self.assertTrue({"csv", "report", "report_json"} <= v1_formats)
        exporters.withdraw_final_correction(
            self.store, correction["id"], "Cancellation was reversed.", "Layla"
        )
        state = self.store.item_state(item["id"])
        self.assertEqual(state["final"]["provenance"], "single-labeled")
        self.assertEqual(state["final"]["label"], "positive")

    def test_agreed_final_override(self) -> None:
        batch = make_batch(self.store, "Agreed override", 2)
        self.store.assign_batch(batch, [self.sara["id"], self.omar["id"]], 2)
        submit(
            self.store,
            batch,
            {
                ("1", SARA): "positive",
                ("1", OMAR): "positive",
                ("2", SARA): "negative",
                ("2", OMAR): "negative",
            },
        )
        exporters.make_delivery(self.store, batch, "report", created_by="Layla")
        item = items(self.store, batch)["1"]
        preview = exporters.preview_final_correction(
            self.store,
            item["id"],
            ann("negative"),
            "Source record was corrected by the owner.",
            REASON,
            "Layla",
        )
        lines = "\n".join(preview["diff_lines"])
        self.assertIn(
            "Task 1 final: positive (agreed) -> negative (adjudicated)", lines
        )
        self.assertIn(
            "Agreement current raw: 2/2 = 1.0000 -> 2/2 = 1.0000 (delta 0)", lines
        )
        exporters.correct_final(
            self.store,
            item["id"],
            ann("negative"),
            "Source record was corrected by the owner.",
            REASON,
            "Layla",
        )
        quality = self.store.quality(batch)
        self.assertEqual(quality["final_counts"], {"agreed": 1, "adjudicated": 1})
        self.assertEqual(
            quality["per_label_final"], {"positive": 0, "negative": 2, "neutral": 0}
        )
        for profile in quality["per_labeler"]:
            self.assertEqual(
                (profile["matched_final"], profile["compared_with_final"]), (1, 2)
            )
