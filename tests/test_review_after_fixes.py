import unittest
from collections.abc import Callable

from labelward import exporters
from labelward.store import Store, StoreError
from tests.test_after_report import build, make_batch
from tests.test_final_correction import ann, build_main, period_of


class AttachInForceOnlyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.ctx = build(self.store)

    def tearDown(self) -> None:
        self.store.close()

    def test_superseded_and_upcoming_attach_refused(self) -> None:
        store, ctx = self.store, self.ctx
        v3 = store.add_instruction_version(
            ctx["iset"]["id"], "Third text.", "Later change.", "Layla"
        )
        for version, status in ((ctx["v1"], "superseded"), (v3, "upcoming")):
            batch = make_batch(store, f"Attach {status}", 2)
            with self.assertRaises(StoreError) as caught:
                store.attach_instructions(batch, version["id"], "Layla")
            self.assertIn(status, str(caught.exception))
            self.assertIsNone(store.get_batch(batch)["instruction_version_id"])

    def test_citation_correction_names_both_and_report_shows_reason(self) -> None:
        store, ctx = self.store, self.ctx
        # Batch E cites v1 (worked under it); correcting its citation
        # to in-force v2 with a reason is the allowed path, and the
        # report must show both versions + the reason, not contradict.
        store.attach_instructions(
            ctx["e"],
            ctx["v2"]["id"],
            "Layla",
            reason="Citation was recorded wrong; work followed v2.",
        )
        report = exporters.quality_report(store, ctx["e"]).decode()
        self.assertIn("version 2", report)
        self.assertIn("version 1", report)
        self.assertIn("Citation was recorded wrong", report)


class TrainingTerminalTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.ctx = build(self.store)
        store, ctx = self.store, self.ctx
        self.session = store.create_training_session(
            ctx["omar"]["id"], "Omar neutral drill", "return to production", 75, "Layla"
        )
        for exercise in self.session["exercises"]:
            store.answer_training_exercise(
                exercise["id"], exercise["expected_label"], "Omar"
            )
        store.mark_training_attendance(self.session["id"], "Layla")
        self.session = store.complete_training_session(self.session["id"], "Layla")
        self.assertEqual(self.session["status"], "completed")
        self.assertEqual(self.session["after_matched"], 5)

    def tearDown(self) -> None:
        self.store.close()

    def test_completed_session_immutable_until_reopen_with_reason(self) -> None:
        store = self.store
        exercise = self.session["exercises"][0]
        attempts: list[Callable[[], object]] = [
            lambda: store.withdraw_training_answer(exercise["id"], "Omar"),
            lambda: store.cancel_training_session(
                self.session["id"], "Layla", "changed my mind"
            ),
            lambda: store.mark_training_attendance(self.session["id"], "Layla"),
            lambda: store.correct_training_bar(
                self.session["id"], "easier", 10, "too hard", "Layla"
            ),
            lambda: store.remove_training_exercise(exercise["id"], "Layla", "drop it"),
            lambda: store.answer_training_exercise(exercise["id"], "neutral", "Omar"),
        ]
        for attempt in attempts:
            with self.assertRaises(StoreError):
                attempt()
        after = store.get_training_session(self.session["id"])
        self.assertEqual(after["status"], "completed")
        self.assertEqual(after["after_matched"], 5)
        self.assertTrue(after["bar_met"])
        # Reopen needs a reason, then changes are possible again.
        with self.assertRaises(StoreError):
            store.reopen_training_session(self.session["id"], "Layla")
        reopened = store.reopen_training_session(
            self.session["id"], "Layla", reason="Answer recorded wrong."
        )
        self.assertEqual(reopened["status"], "open")
        store.withdraw_training_answer(exercise["id"], "Omar")

    def test_zero_exercise_session_cannot_complete(self) -> None:
        store, ctx = self.store, self.ctx
        session = store.create_training_session(
            ctx["sara"]["id"], "Sara drill", "bar", 50, "Layla"
        )
        for exercise in list(session["exercises"]):
            store.remove_training_exercise(exercise["id"], "Layla", "Not needed.")
        store.mark_training_attendance(session["id"], "Layla")
        with self.assertRaises(StoreError) as caught:
            store.complete_training_session(session["id"], "Layla")
        self.assertIn("0", str(caught.exception))

    def test_answer_actor_checked_and_overwrite_evented(self) -> None:
        store, ctx = self.store, self.ctx
        session = store.create_training_session(
            ctx["sara"]["id"], "Sara actor drill", "bar", 50, "Layla"
        )
        exercise = session["exercises"][0]
        with self.assertRaises(StoreError):
            store.answer_training_exercise(exercise["id"], "positive", "Omar")
        store.answer_training_exercise(exercise["id"], "positive", "Sara")
        store.answer_training_exercise(exercise["id"], "negative", "Sara")
        [e for e in store.list_events(ctx["e"]) if "training" in e["kind"]]
        all_events = store.db.execute(
            "SELECT kind, detail FROM events WHERE kind LIKE 'training%'"
        ).fetchall()
        self.assertTrue(
            any(
                "positive" in (r["detail"] or "") and "negative" in (r["detail"] or "")
                for r in all_events
            ),
            all_events,
        )

    def test_pattern_cause_unknown_ids_named_refusal(self) -> None:
        store, ctx = self.store, self.ctx
        category = store.add_cause_category("sarcasm missed", "Layla")
        with self.assertRaises(StoreError):
            store.set_pattern_cause(
                999999, "neutral", "negative", ctx["v1"]["id"], category["id"], "Layla"
            )
        with self.assertRaises(StoreError):
            store.set_pattern_cause(
                ctx["sara"]["id"],
                "neutral",
                "negative",
                999999,
                category["id"],
                "Layla",
            )

    def test_bar_zero_needs_explicit_confirmation(self) -> None:
        store, ctx = self.store, self.ctx
        with self.assertRaises(StoreError) as caught:
            store.create_training_session(
                ctx["sara"]["id"], "Zero bar", "bar", 0, "Layla"
            )
        self.assertIn("0", str(caught.exception))
        session = store.create_training_session(
            ctx["sara"]["id"],
            "Zero bar confirmed",
            "bar",
            0,
            "Layla",
            confirm_zero_bar=True,
        )
        self.assertEqual(session["bar_percent"], 0)


class WithdrawNonLatestCorrectionTest(unittest.TestCase):
    def test_out_of_order_withdraw_refused_versions_and_month_intact(self) -> None:
        store = Store(":memory:")
        try:
            main, companion, by_id, v1 = build_main(store)
            period = period_of(store, main)
            first = exporters.correct_final(
                store,
                by_id["3"]["id"],
                ann("positive"),
                "Refund landed.",
                "Read the landed refund.",
                "Layla",
            )
            second = exporters.correct_final(
                store,
                by_id["3"]["id"],
                ann("negative"),
                "Refund reversed.",
                "Bank reversed it.",
                "Layla",
            )
            corrections = store.list_final_corrections(main)
            self.assertEqual(
                [(c["id"], c["status"]) for c in corrections],
                [(first["id"], "superseded"), (second["id"], "current")],
            )
            month_before = store.month(*period)
            with self.assertRaises(StoreError) as caught:
                exporters.withdraw_final_correction(
                    store, first["id"], "Undo the first.", "Layla"
                )
            self.assertIn(str(second["id"]), str(caught.exception))
            versions = store.list_delivery_versions(main)
            self.assertEqual(
                [(v["version_no"], v["status"]) for v in versions],
                [(1, "superseded"), (2, "superseded"), (3, "current")],
            )
            month_after = store.month(*period)
            self.assertEqual(month_after["totals_then"], month_before["totals_then"])
            self.assertEqual(month_after["totals"], month_before["totals"])
            # Strict reverse order still works.
            exporters.withdraw_final_correction(
                store, second["id"], "Undo latest first.", "Layla"
            )
            exporters.withdraw_final_correction(
                store, first["id"], "Then the earlier one.", "Layla"
            )
            versions = store.list_delivery_versions(main)
            current = [v for v in versions if v["status"] == "current"]
            self.assertEqual(len(current), 1)
            self.assertEqual(current[0]["version_no"], 1)
        finally:
            store.close()


if __name__ == "__main__":
    unittest.main()
