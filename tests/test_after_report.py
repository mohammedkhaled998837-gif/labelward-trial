"""After the report: instructions, error causes, training.

Instructions with versions, why the same error repeats (lead-owned
cause taxonomy), and training the weak labeler measured before and
after, with independently computed expected numbers.
"""

import json
import unittest
from typing import TypedDict

from labelward import exporters
from labelward.importers import parse_csv
from labelward.store import Store, StoreError
from labelward.store_batches_labelers import LabelerRow
from labelward.store_instructions_types import (
    InstructionSetRow,
    InstructionVersionRow,
)
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]
SARA, OMAR = "Sara", "Omar"
V1 = "Sarcasm counts as negative. Neutral is only for messages with no sentiment."
V2 = (
    "Neutral is only for messages with no sentiment at all; mixed "
    "praise and complaint is decided by the closing sentence."
)


class BuildCtx(TypedDict):
    sara: LabelerRow
    omar: LabelerRow
    iset: InstructionSetRow
    v1: InstructionVersionRow
    v2: InstructionVersionRow
    e: int
    f: int


def make_batch(store: Store, name: str, count: int) -> int:
    lines = ["id,text"] + [f"{i},message {name} {i}" for i in range(1, count + 1)]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result
    )
    if not isinstance(batch_id, int):
        raise AssertionError("import created no batch")
    return batch_id


def submit(store: Store, batch_id: int, answers: dict[tuple[str, str], str]) -> None:
    by_key = {}
    for labeler in store.list_labelers():
        for a in store.assignments_for_labeler(labeler["id"]):
            if a["batch_id"] == batch_id:
                by_key[(a["external_id"], labeler["name"])] = a
    for (external_id, name), label in answers.items():
        store.submit(
            by_key[(external_id, name)]["id"],
            [{"label": label, "bbox": None, "coord": None}],
        )


def adjudicate(
    store: Store, batch_id: int, external_id: str, label: str, reason: str
) -> None:
    item = {i["external_id"]: i for i in store.list_items(batch_id)}[external_id]
    store.adjudicate(
        item["id"], [{"label": label, "bbox": None, "coord": None}], reason, "Layla"
    )


def build(store: Store) -> BuildCtx:
    """Batches E (v1) and F (v2) with expected counts."""
    sara, _ = store.add_labeler(SARA)
    omar, _ = store.add_labeler(OMAR)
    iset = store.create_instruction_set("support sentiment", LABELS, V1, "Layla")
    v1 = iset["versions"][0]
    assert v1["version_no"] == 1 and v1["status"] == "in-force"

    e = make_batch(store, "After E", 6)
    store.attach_instructions(e, v1["id"], "Layla")
    store.assign_batch(e, [sara["id"], omar["id"]], 6)
    submit(
        store,
        e,
        {
            ("1", SARA): "positive",
            ("1", OMAR): "positive",
            ("2", SARA): "negative",
            ("2", OMAR): "negative",
            ("3", SARA): "neutral",
            ("3", OMAR): "negative",
            ("4", SARA): "neutral",
            ("4", OMAR): "positive",
            ("5", SARA): "positive",
            ("5", OMAR): "neutral",
            ("6", SARA): "negative",
            ("6", OMAR): "neutral",
        },
    )
    adjudicate(store, e, "3", "negative", "sarcasm is negative under v1")
    adjudicate(store, e, "4", "positive", "praise, not neutral")
    adjudicate(store, e, "5", "positive", "closing sentence praises")
    adjudicate(store, e, "6", "negative", "closing sentence complains")

    v2 = store.add_instruction_version(
        iset["id"], V2, "Neutral was overused on batch E.", "Layla"
    )
    store.activate_instruction_version(v2["id"], "Layla")

    f = make_batch(store, "After F", 4)
    store.attach_instructions(f, v2["id"], "Layla")
    store.assign_batch(f, [sara["id"], omar["id"]], 4)
    submit(
        store,
        f,
        {
            ("1", SARA): "positive",
            ("1", OMAR): "positive",
            ("2", SARA): "negative",
            ("2", OMAR): "negative",
            ("3", SARA): "neutral",
            ("3", OMAR): "negative",
            ("4", SARA): "positive",
            ("4", OMAR): "positive",
        },
    )
    adjudicate(store, f, "3", "negative", "complaint, not neutral")
    return {
        "sara": sara,
        "omar": omar,
        "iset": iset,
        "v1": v1,
        "v2": v2,
        "e": e,
        "f": f,
    }


class InstructionsTest(unittest.TestCase):
    store: Store
    ctx: BuildCtx

    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.ctx = build(self.store)

    def tearDown(self) -> None:
        self.store.close()

    def test_upcoming_version_never_retro_applied(self) -> None:
        store, ctx = self.store, self.ctx
        quality_e = store.quality(ctx["e"])
        self.assertEqual(quality_e["instructions"]["version_no"], 1)
        self.assertEqual(quality_e["instructions"]["set_name"], "support sentiment")
        self.assertEqual(quality_e["instructions"]["text"], V1)
        quality_f = store.quality(ctx["f"])
        self.assertEqual(quality_f["instructions"]["version_no"], 2)
        # Every assignment records the version in force for its batch.
        for a in store.assignments_for_labeler(ctx["sara"]["id"]):
            expected = ctx["v1"]["id"] if a["batch_id"] == ctx["e"] else ctx["v2"]["id"]
            self.assertEqual(a["instruction_version_id"], expected)
        report = exporters.quality_report(store, ctx["e"]).decode()
        self.assertIn("support sentiment", report)
        self.assertIn("version 1", report)
        payload = json.loads(exporters.quality_report_json(store, ctx["e"]))
        self.assertEqual(payload["instructions"]["version_no"], 1)

    def test_version_lifecycle_and_undo(self) -> None:
        store, ctx = self.store, self.ctx
        v3 = store.add_instruction_version(
            ctx["iset"]["id"],
            V2 + " (typo fixed)",
            "Typo correction as a new version.",
            "Layla",
        )
        self.assertEqual(v3["status"], "upcoming")
        withdrawn = store.withdraw_instruction_version(
            v3["id"], "Layla", "Written by mistake, never used."
        )
        self.assertEqual(withdrawn["status"], "withdrawn")
        with self.assertRaises(StoreError):
            store.withdraw_instruction_version(
                ctx["v1"]["id"], "Layla", "try to erase history"
            )
        with self.assertRaises(StoreError):
            store.add_instruction_version(ctx["iset"]["id"], "", "r", "Layla")
        with self.assertRaises(StoreError):
            store.add_instruction_version(ctx["iset"]["id"], "text", "", "Layla")
        # Detach before assignment is the undo; after assignment the
        # citation stands and correction needs a reason.
        g = make_batch(store, "After G", 2)
        store.attach_instructions(g, ctx["v2"]["id"], "Layla")
        store.detach_instructions(g, "Layla", "Attached by mistake.")
        self.assertIsNone(store.quality(g)["instructions"])
        with self.assertRaises(StoreError):
            store.detach_instructions(ctx["e"], "Layla", "erase citation")


class ErrorPatternsTest(unittest.TestCase):
    store: Store
    ctx: BuildCtx

    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.ctx = build(self.store)

    def tearDown(self) -> None:
        self.store.close()

    def test_patterns_expected_counts_by_version(self) -> None:
        store, ctx = self.store, self.ctx
        result = store.error_patterns(batch_id=ctx["e"])
        self.assertEqual(result["total_errors"], 4)
        self.assertEqual(result["uncategorised"], 4)
        by_key = {
            (p["labeler_name"], p["chose"], p["final"], p["instruction_version_no"]): p
            for p in result["patterns"]
        }
        self.assertEqual(
            set(by_key),
            {
                (SARA, "neutral", "negative", 1),
                (SARA, "neutral", "positive", 1),
                (OMAR, "neutral", "positive", 1),
                (OMAR, "neutral", "negative", 1),
            },
        )
        sara_neg = by_key[(SARA, "neutral", "negative", 1)]
        self.assertEqual(sara_neg["count"], 1)
        self.assertEqual(sara_neg["task_ids"], ["3"])
        self.assertIn("sarcasm is negative under v1", sara_neg["reasons"])
        # Same error across the instruction change, counted per version.
        all_patterns = store.error_patterns()["patterns"]
        sara_neutral_neg = [
            p
            for p in all_patterns
            if p["labeler_name"] == SARA
            and p["chose"] == "neutral"
            and p["final"] == "negative"
        ]
        self.assertEqual(
            sorted((p["instruction_version_no"], p["count"]) for p in sara_neutral_neg),
            [(1, 1), (2, 1)],
        )

    def test_lead_cause_taxonomy_counts_and_undo(self) -> None:
        store, ctx = self.store, self.ctx
        sarcasm = store.add_cause_category("sarcasm missed", "Layla")
        overuse = store.add_cause_category("neutral overuse", "Layla")
        store.set_pattern_cause(
            ctx["sara"]["id"],
            "neutral",
            "negative",
            ctx["v1"]["id"],
            sarcasm["id"],
            "Layla",
        )
        store.set_pattern_cause(
            ctx["sara"]["id"],
            "neutral",
            "positive",
            ctx["v1"]["id"],
            overuse["id"],
            "Layla",
        )
        result = store.error_patterns(batch_id=ctx["e"])
        self.assertEqual(result["uncategorised"], 2)
        counts = {
            (c["cause"], c["labeler_name"], c["instruction_version_no"]): c["count"]
            for c in result["cause_counts"]
        }
        self.assertEqual(
            counts,
            {
                ("sarcasm missed", SARA, 1): 1,
                ("neutral overuse", SARA, 1): 1,
                ("uncategorised", OMAR, 1): 2,
            },
        )
        # Undo: clearing a cause returns the pattern to uncategorised.
        store.clear_pattern_cause(
            ctx["sara"]["id"], "neutral", "negative", ctx["v1"]["id"], "Layla"
        )
        self.assertEqual(store.error_patterns(batch_id=ctx["e"])["uncategorised"], 3)
        # A category in use cannot be removed; an unused one can.
        with self.assertRaises(StoreError):
            store.remove_cause_category(overuse["id"], "Layla")
        store.rename_cause_category(sarcasm["id"], "sarcasm missed (renamed)", "Layla")
        unused = store.add_cause_category("typo category", "Layla")
        store.remove_cause_category(unused["id"], "Layla")
        report = exporters.quality_report(store, ctx["e"]).decode()
        self.assertIn("neutral overuse", report)
        self.assertIn("uncategorised", report)


class TrainingTest(unittest.TestCase):
    store: Store
    ctx: BuildCtx

    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.ctx = build(self.store)

    def tearDown(self) -> None:
        self.store.close()

    def test_before_after_bar_and_no_production_pollution(self) -> None:
        store, ctx = self.store, self.ctx
        before_quality = store.quality(ctx["e"])
        session = store.create_training_session(
            ctx["omar"]["id"],
            "Omar neutral drill",
            "return to production",
            75,
            "Layla",
            batch_id=ctx["e"],
            recorded_date="2026-06-01",
        )
        self.assertEqual(session["total"], 4)
        self.assertEqual(
            (session["before_matched"], session["before_compared"]), (2, 4)
        )
        self.assertIsNone(session["bar_met"])
        answers = {"3": "negative", "4": "positive", "5": "positive", "6": "negative"}
        for exercise in session["exercises"]:
            store.answer_training_exercise(
                exercise["id"], answers[exercise["external_id"]], OMAR
            )
        with self.assertRaises(StoreError):
            store.complete_training_session(session["id"], "Layla")
        store.mark_training_attendance(session["id"], "Layla")
        done = store.complete_training_session(session["id"], "Layla")
        self.assertEqual((done["after_matched"], done["after_answered"]), (4, 4))
        self.assertTrue(done["bar_met"])
        self.assertEqual(done["status"], "completed")
        self.assertEqual(done["labeler_name"], OMAR)
        after_quality = store.quality(ctx["e"])
        self.assertEqual(
            after_quality["original"]["raw_agreed"],
            before_quality["original"]["raw_agreed"],
        )
        self.assertEqual(
            after_quality["per_label_final"], before_quality["per_label_final"]
        )
        month = store.month("2026-01-01", "2027-12-31")
        training = month["training_sessions"]
        self.assertEqual(len(training), 1)
        self.assertEqual(
            (
                training[0]["before_matched"],
                training[0]["before_compared"],
                training[0]["after_matched"],
                training[0]["after_answered"],
            ),
            (2, 4, 4, 4),
        )
        md = exporters.monthly_report(store, "2026-01-01", "2027-12-31").decode()
        self.assertIn("return to production", md)
        self.assertIn("2/4", md)
        self.assertIn("4/4", md)

    def test_bar_is_lead_set_and_session_undoable(self) -> None:
        store, ctx = self.store, self.ctx
        with self.assertRaises(StoreError):
            store.create_training_session(
                ctx["omar"]["id"], "no bar", "", None, "Layla", batch_id=ctx["e"]
            )
        session = store.create_training_session(
            ctx["sara"]["id"], "Sara drill", "lead bar", 90, "Layla", batch_id=ctx["e"]
        )
        exercise = session["exercises"][0]
        store.answer_training_exercise(exercise["id"], "positive", SARA)
        store.withdraw_training_answer(exercise["id"], SARA)
        refreshed = store.get_training_session(session["id"])
        self.assertEqual(refreshed["after_answered"], 0)
        store.correct_training_bar(
            session["id"], "lead bar corrected", 50, "Bar was typed wrong.", "Layla"
        )
        cancelled = store.cancel_training_session(
            session["id"], "Layla", "Scheduled by mistake."
        )
        self.assertEqual(cancelled["status"], "cancelled")
        reopened = store.reopen_training_session(
            session["id"], "Layla", reason="Rescheduled."
        )
        self.assertEqual(reopened["status"], "open")
        self.assertEqual(reopened["bar_percent"], 50)


class AfterReportScreenTest(unittest.TestCase):
    def test_screen_paths_blind_training(self) -> None:
        day = HttpDay()
        try:
            ctx = build(day.store)
            status, page = day.get("/instructions")
            self.assertEqual(status, 200)
            self.assertIn("support sentiment", page)
            self.assertIn("version 1", page)
            status, page = day.get("/errors")
            self.assertEqual(status, 200)
            self.assertIn("neutral", page)
            self.assertIn("uncategorised", page)
            status, _, location = day.post_form(
                "/training",
                {
                    "labeler_id": str(ctx["omar"]["id"]),
                    "name": "Omar neutral drill",
                    "bar_name": "return to production",
                    "bar_percent": "75",
                    "created_by": "Layla",
                    "batch_id": str(ctx["e"]),
                },
            )
            self.assertEqual(status, 303)
            if location is None:
                raise AssertionError("training create returned no location")
            status, page = day.get(location)
            self.assertEqual(status, 200)
            self.assertIn("2/4", page)
            # Blind: finals and adjudication reasons are not shown.
            self.assertNotIn("sarcasm is negative under v1", page)
            self.assertNotIn("closing sentence praises", page)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
