"""Part 4 of the whole week, run in order by test_week1630."""

import urllib.parse

from tests.week1630_fixture import WeekBase


class WeekPart4(WeekBase):
    def week_part_4(self) -> None:
        day, store = self.day, self.store
        batch_id = self.batch_id
        status, queue_print = day.get(
            f"/batch/{batch_id}/uncertainty/print?threshold=0.60"
        )
        self.assertEqual(status, 200)
        self.assertIn("2 of 14 task(s) below 0.6000", queue_print)
        self.assertIn("W01", queue_print)
        self.assertIn("W02", queue_print)
        self.assertNotIn("<form", queue_print)

        # Fleiss' kappa at week's end: the week is double-labeled
        # at most, so no task carries three current answers.
        # Included 0, the 13 standing tasks counted as fewer than
        # three, W14 excluded counted beside, kappa undefined —
        # Cohen's kappa and alpha above remain the week's
        # agreement measures.
        fleiss = store.fleiss_kappa(batch_id)
        self.assertEqual(fleiss["included_tasks"], 0)
        self.assertEqual(fleiss["fewer_than_three"], 13)
        self.assertEqual(fleiss["excluded_tasks"], 1)
        self.assertIsNone(fleiss["kappa"])
        status, page = day.get(f"/batch/{batch_id}/fleiss")
        self.assertEqual(status, 200)
        self.assertIn("undefined", page)
        # Printable sheet at week's end: same report, undefined
        # kappa, no form.
        status, sheet = day.get(f"/batch/{batch_id}/fleiss/print")
        self.assertEqual(status, 200)
        self.assertIn("Fleiss' kappa", sheet)
        self.assertIn("undefined", sheet)
        self.assertNotIn("<form", sheet)

        # Per-label agreement at week's end: 13 standing tasks,
        # W14 excluded counted beside; included plus fewer-than-two
        # is the 13, and every label row's assignments sum to the
        # answers on included tasks (checked on the screen/CSV).
        label_agreement = store.label_agreement(batch_id)
        self.assertEqual(
            label_agreement["included_tasks"] + label_agreement["fewer_than_two"],
            13,
        )
        self.assertEqual(label_agreement["excluded_tasks"], 1)
        self.assertGreater(label_agreement["pairs"], 0)
        status, page = day.get(f"/batch/{batch_id}/label-agreement")
        self.assertEqual(status, 200)
        self.assertIn("Per-label agreement", page)
        status, raw_bytes, _ = day.request(
            "GET", f"/batch/{batch_id}/label-agreement.csv"
        )
        self.assertEqual(status, 200)
        self.assertIn("positive", raw_bytes.decode())
        # Printable sheet at week's end: same breakdown, no form.
        status, sheet = day.get(f"/batch/{batch_id}/label-agreement/print")
        self.assertEqual(status, 200)
        self.assertIn("Per-label agreement", sheet)
        self.assertIn("positive", sheet)
        self.assertNotIn("<form", sheet)

        # Disagreement aging at week's end: every disagreement was
        # adjudicated during the week, so nothing blocks and the
        # ages are undefined, never 0.
        aging = store.adjudication_aging(batch_id, "2027-01-15", "5")
        self.assertEqual(aging["blocking_count"], 0)
        self.assertEqual(aging["rows"], [])
        self.assertIsNone(aging["oldest_age_days"])
        self.assertIsNone(aging["median_age_days"])
        self.assertEqual(aging["max_wait_days"], 5)
        self.assertEqual(aging["within_count"], 0)
        self.assertEqual(aging["over_count"], 0)
        self.assertIsNone(aging["percent_within"])
        status, page = day.get(
            f"/batch/{batch_id}/adjudication-aging?as_of=2027-01-15&max_wait_days=5"
        )
        self.assertEqual(status, 200)
        self.assertIn("undefined", page)
        status, raw_bytes, _ = day.request(
            "GET", f"/batch/{batch_id}/adjudication-aging.csv"
        )
        self.assertEqual(status, 400)
        # Printable queue sheet at week's end: same empty queue,
        # undefined ages, no form; refuses without an as-of.
        status, page = day.get(
            f"/batch/{batch_id}/adjudication-aging/print"
            "?as_of=2027-01-15&max_wait_days=5"
        )
        self.assertEqual(status, 200)
        self.assertIn("Printable adjudication queue", page)
        self.assertIn("0 disagreement(s) blocking", page)
        self.assertIn("undefined", page)
        self.assertNotIn("<form", page)
        status, raw_bytes, _ = day.request(
            "GET", f"/batch/{batch_id}/adjudication-aging/print"
        )
        self.assertEqual(status, 400)

        # Guideline quiz at week's end: the lead writes 4 questions
        # and a 75 percent pass mark. Lina answers 3 of 4 right =
        # 75.00%, pass at the mark. Yara answers 2 of 4 = 50.00%,
        # fail, then retakes 4 of 4 = 100.00%, pass. Latest result
        # passes for both; Yara has 2 standing attempts.
        week_labelers = {e["name"]: e["id"] for e in store.list_labelers()}
        quiz_id = store.create_quiz("Week guidelines quiz", "75", created_by="QA lead")
        quiz_questions = [
            ("Praise with no complaint is?", "positive"),
            ("No opinion either way is?", "neutral"),
            ("Sarcasm about a broken item is?", "negative"),
            ("Stronger praise than complaint is?", "positive"),
        ]
        question_ids = [
            store.add_quiz_question(quiz_id, prompt, expected, created_by="QA lead")
            for prompt, expected in quiz_questions
        ]

        def quiz_attempt(name: str, answers: list[str]) -> None:
            store.record_quiz_attempt(
                quiz_id,
                week_labelers[name],
                dict(zip(question_ids, answers, strict=True)),
                recorded_by="QA lead",
            )

        quiz_attempt("Lina", ["positive", "neutral", "negative", "negative"])
        quiz_attempt("Yara", ["positive", "positive", "positive", "positive"])
        quiz_attempt("Yara", ["positive", "neutral", "negative", "positive"])
        quiz = store.get_quiz(quiz_id)
        assert quiz is not None
        quiz_summary = {row["labeler_name"]: row for row in quiz["summary"]}
        self.assertEqual(quiz_summary["Lina"]["attempts"], 1)
        self.assertEqual(quiz_summary["Lina"]["best_percent"], "75.00")
        self.assertEqual(quiz_summary["Lina"]["latest_result"], "pass")
        self.assertEqual(quiz_summary["Yara"]["attempts"], 2)
        self.assertEqual(quiz_summary["Yara"]["best_percent"], "100.00")
        self.assertEqual(quiz_summary["Yara"]["latest_result"], "pass")
        status, page = day.get(f"/quiz/{quiz_id}")
        self.assertEqual(status, 200)
        self.assertIn("75.00", page)
        # Printable quiz sheet carries the week numbers (Lina
        # 75.00, Yara best 100.00, latest pass share 100.00%),
        # no form and no expected answers.
        status, sheet = day.get(f"/quiz/{quiz_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("75.00%", sheet)
        self.assertIn("100.00%", sheet)
        self.assertNotIn("<form", sheet)
        self.assertNotIn("Expected answer", sheet)
        # The quizzes list prints the same week quiz: 1 quiz,
        # standing, latest passed 2 (Lina and Yara), no form, and
        # the CSV carries the same row. Hand median best percent:
        # Lina best 75.00 and Yara best 100.00, median of the two
        # is (75.00 + 100.00) / 2 = 87.50.
        status, sheet = day.get("/quiz/print")
        self.assertEqual(status, 200)
        self.assertIn("Week guidelines quiz", sheet)
        self.assertIn("Quizzes 1", sheet)
        self.assertIn("Latest passed 2", sheet)
        self.assertNotIn("<form", sheet)
        status, raw_bytes, _ = day.request("GET", "/quiz.csv")
        self.assertEqual(status, 200)
        self.assertIn(
            "Week guidelines quiz,75,4,2,2,87.50,standing,",
            raw_bytes.decode(),
        )
        # Quiz decisions register: the week created the quiz once
        # and recorded 3 attempts, so Decisions 4 = created 1 +
        # attempts 3, newest first, same rows as CSV, no form.
        status, sheet = day.get("/quiz/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4", sheet)
        self.assertIn("created 1", sheet)
        self.assertIn("attempts 3", sheet)
        self.assertNotIn("<form", sheet)
        status, raw_bytes, _ = day.request("GET", "/quiz/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw_bytes.decode().strip().splitlines()), 5)
        # Workload at week's end, over the range the week's own
        # assignments were created in: every labeler row adds up
        # (completed + pending + rework + cancelled = assigned),
        # gold assignments never enter, and the screen shows the
        # same totals the store reports.
        created = [
            a["created_at"][:10]
            for labeler in store.list_labelers()
            for a in store.assignments_for_labeler(labeler["id"])
        ]
        workload = store.labeler_workload(min(created), max(created))
        self.assertGreater(workload["assigned"], 0)
        self.assertEqual(
            workload["assigned"],
            sum(r["assigned"] for r in workload["rows"]),
        )
        for row in workload["rows"]:
            self.assertEqual(
                row["assigned"],
                row["completed"] + row["pending"] + row["rework"] + row["cancelled"],
            )
        status, page = day.get(f"/workload?from={min(created)}&to={max(created)}")
        self.assertEqual(status, 200)
        self.assertIn("all batches", page)
        status, sheet = day.get(
            f"/workload/print?from={min(created)}&to={max(created)}"
        )
        self.assertEqual(status, 200)
        self.assertIn(f"{workload['assigned']} assigned", sheet)
        self.assertIn("all batches", sheet)
        self.assertNotIn("<form", sheet)

        # Assignment fairness at week's end: the lead enters equal
        # target shares for the week's two labelers. Standing rows
        # add up to the standing total (gold and the excluded task
        # never enter), actual shares of a non-empty total sum to
        # 100, and each targeted delta is share minus target.
        fairness = store.assignment_fairness(batch_id, "Lina=50\nYara=50")
        self.assertGreater(fairness["standing_total"], 0)
        self.assertEqual(
            fairness["standing_total"],
            sum(r["assigned"] for r in fairness["rows"]),
        )
        targeted = [r for r in fairness["rows"] if r["target_percent"] is not None]
        self.assertEqual({r["labeler"] for r in targeted}, {"Lina", "Yara"})
        for row in targeted:
            self.assertEqual(
                row["delta_percent_points"],
                row["actual_share_percent"] - row["target_percent"],
            )
        status, page = day.get(
            f"/batch/{batch_id}/assignment-fairness?"
            + urllib.parse.urlencode({"targets": "Lina=50\nYara=50"})
        )
        self.assertEqual(status, 200)
        self.assertIn("Assignment fairness", page)
        status, sheet = day.get(
            f"/batch/{batch_id}/assignment-fairness/print?"
            + urllib.parse.urlencode({"targets": "Lina=50\nYara=50"})
        )
        self.assertEqual(status, 200)
        self.assertIn("Assignment fairness sheet", sheet)
        self.assertNotIn("<form", sheet)

        # Delivery checklist at week's end: the leader declares two
        # items, one done and one missing, so the batch is not
        # ready at 50.00% with the missing item named; correcting
        # it to done makes 2/2 = 100.00% and ready.
        store.add_delivery_checklist_item(
            batch_id,
            "Final labels exported",
            "Lina",
            "2027-01-10",
            "done",
            "QA lead",
            done_date="2027-01-09",
            done_by="Lina",
        )
        signoff = store.add_delivery_checklist_item(
            batch_id, "Client sign-off", "Yara", "2027-01-11", "missing", "QA lead"
        )
        checklist = store.delivery_checklist(batch_id)
        self.assertEqual(
            (checklist["standing"], checklist["done"], checklist["missing"]),
            (2, 1, 1),
        )
        self.assertEqual(str(checklist["percent_done"]), "50.00")
        self.assertFalse(checklist["ready"])
        self.assertEqual(checklist["missing_items"], ["Client sign-off"])
        store.correct_delivery_checklist_item(
            batch_id,
            signoff,
            "Client sign-off",
            "Yara",
            "2027-01-11",
            "done",
            "client replied",
            "QA lead",
            done_date="2027-01-11",
            done_by="Yara",
        )
        checklist = store.delivery_checklist(batch_id)
        self.assertEqual(str(checklist["percent_done"]), "100.00")
        self.assertTrue(checklist["ready"])
        status, page = day.get(f"/batch/{batch_id}/delivery-checklist")
        self.assertEqual(status, 200)
        self.assertIn("ready to deliver", page)
        # The week's checklist prints clean: 2/2 = 100.00% and
        # ready, no form on paper.
        status, sheet = day.get(f"/batch/{batch_id}/delivery-checklist/print")
        self.assertEqual(status, 200)
        self.assertIn("100.00%", sheet)
        self.assertIn("ready to deliver", sheet)
        self.assertIn("Client sign-off", sheet)
        self.assertNotIn("<form", sheet)
        # Shift handover at week's end: the lead hands the open
        # items to the next shift in writing. 3 items, 1 closed:
        # open 2, done 1, done percent 33.33.
        handover_id = store.create_handover(
            "Week-end night shift",
            from_name="Lina",
            to_name="Yara",
            note="Open items from the customer week",
            created_by="QA lead",
        )
        handover_items = [
            store.add_handover_item(handover_id, text, owner="Yara", created_by="Lina")
            for text in (
                "Watch the excluded task",
                "Check the wage statement",
                "Review the sample judgements",
            )
        ]
        store.acknowledge_handover(handover_id, actor="Yara")
        store.close_handover_item(handover_id, handover_items[0], actor="Yara")
        handover = store.get_handover(handover_id)
        assert handover is not None
        self.assertEqual((handover["open_count"], handover["done_count"]), (2, 1))
        self.assertEqual(handover["done_percent"], "33.33")
        status, page = day.get(f"/handover/{handover_id}")
        self.assertEqual(status, 200)
        self.assertIn("acknowledged by Yara", page)
        # The printable handover sheet carries the same week
        # numbers (open 2, done 1, 33.33%), no form.
        status, sheet = day.get(f"/handover/{handover_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("33.33%", sheet)
        self.assertIn("Check the wage statement", sheet)
        self.assertNotIn("<form", sheet)
        # Item questions during the week: Lina asks about W05, Yara
        # flags W06, the leader answers one: open 1, answered 1,
        # 50.00% answered.
        question = store.add_item_note(
            batch_id, "W05", "Lina", "question", "Sarcasm or complaint?"
        )
        store.add_item_note(batch_id, "W06", "Yara", "flag", "Text cut off")
        store.answer_item_note(question, "Label the complaint", "QA lead")
        notes = store.item_notes(batch_id)
        self.assertEqual((notes["open_count"], notes["answered_count"]), (1, 1))
        self.assertEqual(notes["answered_percent"], "50.00")
        status, page = day.get("/item-notes")
        self.assertEqual(status, 200)
        self.assertIn("Sarcasm or complaint?", page)
        self.assertIn("50.00% answered", page)
        # The printable sheet carries the same week numbers, no form.
        status, printed = day.get("/item-notes/print")
        self.assertEqual(status, 200)
        self.assertIn("50.00%", printed)
        self.assertIn("Sarcasm or complaint?", printed)
        self.assertNotIn("<form", printed)
        # Item-note decisions register: the week wrote 2 notes and
        # answered 1, so Decisions 3 = written 2 + answered 1,
        # newest first, same rows as CSV, no form.
        status, sheet = day.get("/item-notes/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 3", sheet)
        self.assertIn("written 2", sheet)
        self.assertIn("answered 1", sheet)
        self.assertNotIn("<form", sheet)
        status, raw_bytes, _ = day.request("GET", "/item-notes/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw_bytes.decode().strip().splitlines()), 4)

        # Client feedback on the delivered week batch: one blocking
        # item open, one major addressed. Standing 2, open 1,
        # addressed 1, share 50.00, open blocking 1.
        store.add_client_feedback(
            batch_id,
            "CF-WEEK-1",
            "2027-01-12",
            "Two neutral labels look wrong",
            "blocking",
            "open",
            "QA lead",
        )
        store.add_client_feedback(
            batch_id,
            "CF-WEEK-2",
            "2027-01-12",
            "Report totals unclear",
            "major",
            "addressed",
            "QA lead",
            addressed_date="2027-01-13",
            addressed_by="Yara",
            response="Totals explained and resent",
        )
        feedback = store.client_feedback(batch_id)
        self.assertEqual(
            (feedback["standing"], feedback["open"], feedback["addressed"]),
            (2, 1, 1),
        )
        self.assertEqual(str(feedback["percent_addressed"]), "50.00")
        self.assertEqual(feedback["open_by_severity"]["blocking"], 1)
        status, page = day.get(f"/batch/{batch_id}/client-feedback")
        self.assertEqual(status, 200)
        self.assertIn("CF-WEEK-1", page)
        # Printable feedback sheet: same week numbers, no form.
        status, sheet = day.get(f"/batch/{batch_id}/client-feedback/print")
        self.assertEqual(status, 200)
        self.assertIn("Standing 2", sheet)
        self.assertIn("50.00%", sheet)
        self.assertIn("CF-WEEK-1", sheet)
        self.assertNotIn("<form", sheet)
        # Guideline version for the week batch: Lina and Yara are
