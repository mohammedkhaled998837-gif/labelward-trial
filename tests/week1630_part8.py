"""Part 8 of the whole week, run in order by test_week1630."""

from tests.week1630_fixture import WeekBase


class WeekPart8(WeekBase):
    def week_part_8(self) -> None:
        day, store = self.day, self.store
        batch_id = self.batch_id
        # note edits register prints 0 named empty and its CSV is
        # header only.
        status, sheet = day.get(f"/batch/{batch_id}/rework-note-edits/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable rework note edits", sheet)
        self.assertIn("Rework note edits 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/rework-note-edits.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # No rework note was edited in the week either, so the
        # all-batch rework-note decisions register prints
        # Decisions 0 named empty and its CSV is header only.
        status, sheet = day.get("/rework-note-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable rework-note decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/rework-note-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # No sample was cancelled or restored in the week, so the
        # sample cancellations register prints 0 named empty and
        # its CSV is header only.
        status, sheet = day.get(f"/batch/{batch_id}/sample-cancellations/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable sample cancellations and restorations", sheet)
        self.assertIn("Sample cancellations and restorations 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/sample-cancellations.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # The week drew one review sample (size 4, seed 3,
        # confidence 95, population 13, by QA lead), so the sample
        # draws register prints 1 and the CSV carries its row.
        status, sheet = day.get(f"/batch/{batch_id}/sample-draws/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable sample draws", sheet)
        self.assertIn("Sample draws 1", sheet)
        self.assertIn("size 4 seed 3 confidence 95 population 13", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/sample-draws.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1 + 1)

        # The month's pooled agreement prints as its own sheet at
        # week's end, with no form, and its CSV carries the period
        # dates and both answer sets.
        status, sheet = day.get("/month/pooled/print?start=2000-01-01&end=2100-01-01")
        self.assertEqual(status, 200)
        self.assertIn("Printable month pooled agreement", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/month/pooled.csv?start=2000-01-01&end=2100-01-01")
        self.assertEqual(status, 200)
        self.assertIn("start,end,answers,double_finished", csv_text)
        self.assertIn("2000-01-01,2100-01-01,original", csv_text)
        self.assertIn("2000-01-01,2100-01-01,current", csv_text)

        # The week's handover still has 2 open items, so the open
        # items register prints them with no form and its CSV is
        # header + 2 rows.
        status, sheet = day.get("/handover/open-items/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable open handover items", sheet)
        self.assertIn("Open items 2", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/handover/open-items.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 3)

        # Nobody left or was reactivated in the week, so the
        # departures and reactivations register prints 0 named
        # empty and its CSV is header only.
        status, sheet = day.get("/labelers/status-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable labeler departures and reactivations", sheet)
        self.assertIn("Departures and reactivations 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/labelers/status-history.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # The week's replaced answers print on their own register
        # with no form, and its CSV carries the same rows.
        status, sheet = day.get(f"/batch/{batch_id}/previous-answers/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable previous answers", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/previous-answers.csv")
        self.assertEqual(status, 200)
        self.assertIn("task,labeler,previous_answer,note", csv_text)

        # Client feedback decisions at week's end: CF-WEEK-1 is
        # corrected once (blocking open to major addressed), never
        # withdrawn or restored, so the register is Decisions 1 =
        # corrected 1 and the CSV is header + that one row.
        week_feedback = store.client_feedback(batch_id)["rows"]
        week_item = next(
            r["id"] for r in week_feedback if r["reference"] == "CF-WEEK-1"
        )
        store.correct_client_feedback(
            batch_id,
            week_item,
            "CF-WEEK-1",
            "2027-01-12",
            "Two neutral labels look wrong",
            "major",
            "addressed",
            "client confirmed the fix",
            "QA lead",
            addressed_date="2027-01-14",
            addressed_by="Yara",
            response="Labels fixed and resent",
        )
        status, sheet = day.get("/client-feedback/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable client feedback decisions", sheet)
        self.assertIn("Decisions 1", sheet)
        self.assertIn("Corrected 1", sheet)
        self.assertIn("CF-WEEK-1", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/client-feedback/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)

        # Quality gate decisions at week's end: no gate was
        # corrected, withdrawn, or restored in the week, so the
        # register prints Decisions 0 named empty and its CSV is
        # header only.
        status, sheet = day.get("/quality-gate/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable quality gate decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/quality-gate/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # Rework queue decisions at week's end: entries were queued
        # but none corrected, withdrawn, or restored in the week, so
        # the register prints Decisions 0 named empty and its CSV is
        # header only.
        status, sheet = day.get("/rework-queue/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable rework queue decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/rework-queue/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)
        # Delivery checklist decisions at week's end: the week
        # corrected the sign-off item once and withdrew or restored
        # none, so the register prints Decisions 1 and its CSV is
        # header plus one row.
        status, sheet = day.get("/delivery-checklist/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable delivery checklist decisions", sheet)
        self.assertIn("Decisions 1", sheet)
        self.assertIn("Corrected 1", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/delivery-checklist/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)
        # Span review decisions at week's end: the week answers
        # carry no spans, so no entry was corrected, withdrawn, or
        # restored; the register prints Decisions 0 named empty and
        # its CSV is header only.
        status, sheet = day.get("/span-review/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable span review decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/span-review/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # Acceptance decisions across batches at week's end: three
        # singles were accepted in the week and none undone, so the
        # register prints Decisions 3 and its CSV is header + 3.
        status, sheet = day.get("/acceptance-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable acceptance decisions", sheet)
        self.assertIn("Decisions 3", sheet)
        self.assertIn("Accepted 3", sheet)
        self.assertIn("Undone 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/acceptance-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 4)

        # Labeler merge decisions at week's end: no labeler records
        # were merged or unmerged in the week, so the register
        # prints Decisions 0 named empty and its CSV is header only.
        status, sheet = day.get("/labelers/merge-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable labeler merge decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/labelers/merge-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)
        # Final corrections across batches at week's end: one
        # delivered final was corrected in the week and none
        # withdrawn, so the register prints Corrections 1,
        # current 1, withdrawn 0 and its CSV is header + 1.
        status, sheet = day.get("/final-corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable final corrections across batches", sheet)
        self.assertIn("Corrections 1", sheet)
        self.assertIn("current 1", sheet)
        self.assertIn("withdrawn 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/final-corrections.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)
        # Adjudication decisions across batches at week's end: the
        # week adjudicated finals and undid none, so the register
        # prints its decisions and its CSV carries one row each.
        status, sheet = day.get("/adjudication-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable adjudication decisions", sheet)
        self.assertIn("Undone 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/adjudication-decisions.csv")
        self.assertEqual(status, 200)
        self.assertGreater(len(csv_text.strip().splitlines()), 1)

        # Send-back decisions across batches at week's end: nothing
        # was sent back or recalled in the week, so the register
        # prints Decisions 0 named empty and its CSV is header only.
        status, sheet = day.get("/send-back-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable send-back decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("Sent back 0", sheet)
        self.assertIn("Recalled 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/send-back-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)
        # Exclusion decisions across batches at week's end: W14 was
        # excluded once in the week and never brought back, so the
        # register prints Decisions 1 = Excluded 1 + Unexcluded 0
        # and its CSV is header + 1.
        status, sheet = day.get("/exclusion-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable exclusion decisions", sheet)
        self.assertIn("Decisions 1", sheet)
        self.assertIn("Excluded 1", sheet)
        self.assertIn("Unexcluded 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/exclusion-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)
        # Reassignment decisions across batches at week's end: no
        # assignment was reassigned or removed in the week, so the
        # register prints Decisions 0 named empty, CSV header only.
        status, sheet = day.get("/reassignment-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable reassignment decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("Reassigned 0", sheet)
        self.assertIn("Removed 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/reassignment-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # Withdrawn-label decisions across batches at week's end:
        # Yara withdrew her W10 label in the week and no other
        # label was withdrawn, so the register prints Decisions 1
        # and its CSV is header + 1.
        status, sheet = day.get("/withdrawn-label-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable withdrawn-label decisions", sheet)
        self.assertIn("Decisions 1", sheet)
        self.assertIn("task W10 withdrawn by Yara", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/withdrawn-label-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)

        # Review verdict decisions across batches at week's end:
        # the week recorded four verdicts and cleared none, so the
        # register prints Decisions 4 and its CSV is header + 4.
        status, sheet = day.get("/review-verdict-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable review verdict decisions", sheet)
        self.assertIn("Decisions 4", sheet)
        self.assertIn("Recorded 4", sheet)
        self.assertIn("Cleared 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/review-verdict-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 5)

        # Gold decisions across batches at week's end: the week
        # gold was imported once and assigned once, never added
        # singly, withdrawn, or restored, so the register prints
        # Decisions 2 = added 0 + imported 1 + assigned 1 +
        # withdrawn 0 + restored 0 and its CSV is header + 2.
        status, sheet = day.get("/gold-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable gold decisions", sheet)
        self.assertIn("Decisions 2", sheet)
        self.assertIn("added 0", sheet)
        self.assertIn("imported 1", sheet)
        self.assertIn("assigned 1", sheet)
        self.assertIn("withdrawn 0", sheet)
        self.assertIn("restored 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/gold-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 3)
        # Review-sample decisions across batches at week's end:
        # one sample was drawn in the week and none was cancelled
        # or restored, so the register prints Decisions 1 = Drawn
        # 1 + Cancelled 0 + Restored 0 and its CSV is header + 1.
        status, sheet = day.get("/sample-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable review-sample decisions", sheet)
        self.assertIn("Decisions 1 = Drawn 1 + Cancelled 0 + Restored 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/sample-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)
        # Batch-identity decisions across batches at week's end:
        # the week's one rename attempt was refused while archived
        # and no import was reversed, so the register prints
        # Decisions 0 = Renamed 0 + Deleted 0, named empty, and
        # its CSV is header only.
        status, sheet = day.get("/batch-identity-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable batch-identity decisions", sheet)
        self.assertIn("Decisions 0 = Renamed 0 + Deleted 0", sheet)
        self.assertIn("No batch-identity decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/batch-identity-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # Quality-bar decisions across batches at week's end: no
        # quality bar was set or cleared in the week, so the
        # register prints Decisions 0 = Set 0 + Cleared 0 and its
        # CSV is header only.
        status, sheet = day.get("/quality-bar-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable quality-bar decisions", sheet)
        self.assertIn("Decisions 0 = Set 0 + Cleared 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/quality-bar-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # Instruction-attachment decisions across batches at
        # week's end: the week batch never attached instructions,
        # so the register prints Decisions 0 = Attached 0 +
        # Detached 0, named empty, and its CSV is header only.
        status, sheet = day.get("/instruction-attachment-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable instruction-attachment decisions", sheet)
        self.assertIn("Decisions 0 = Attached 0 + Detached 0", sheet)
        self.assertIn("No instruction-attachment decision", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/instruction-attachment-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # Accepted singles across batches at week's end: the week
        # batch carries its 2 accepted singles and no other batch
        # accepted any, so the register prints Accepted singles 2
        # and Batches 1, and its CSV is header + 2.
        status, sheet = day.get("/all-accepted-singles/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable accepted singles across batches", sheet)
        self.assertIn("Accepted singles 2", sheet)
        self.assertIn("Batches 1", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/all-accepted-singles.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1 + 2)

        # Gold tasks across batches at week's end: the week gold
        # G1 and G2 are both active, assigned 4, answered 4,
        # correct 3, and no other batch recorded gold, so the
        # register prints Gold tasks 2, Batches 1, Active 2,
        # Withdrawn 0, and its CSV is header + 2.
        status, sheet = day.get("/all-gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable gold tasks across batches", sheet)
        self.assertIn("Gold tasks 2", sheet)
        self.assertIn("Batches 1", sheet)
        self.assertIn("Active 2", sheet)
        self.assertIn("Withdrawn 0", sheet)
        self.assertIn("Assigned 4", sheet)
        self.assertIn("Answered 4", sheet)
        self.assertIn("Correct 3", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/all-gold-tasks.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1 + 2)
        # Event log across batches at week's end: the week
        # recorded events, so the register prints them newest
        # first with kind counts and its CSV carries more than
        # the header.
        status, sheet = day.get("/all-events/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable event log across batches", sheet)
        self.assertIn("Events ", sheet)
        self.assertNotIn("No event has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/all-events.csv")
        self.assertEqual(status, 200)
        self.assertGreater(len(csv_text.strip().splitlines()), 1)
        # Remaining work across batches at week's end: all three
        # week batches have no assigned work left (pending 0 and
        # rework 0 everywhere) and only the compare-empty batch's
        # single task is unassigned, so the register prints
        # Batches 3, Remaining 0, Unassigned 1, and its CSV is
        # header + one zero row per batch.
        status, sheet = day.get("/remaining-work/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable remaining work across batches", sheet)
        self.assertIn(
            "Batches 3 · Remaining 0 = Pending 0 + Rework 0 · "
            "Unassigned 1 · Open disagreements 0",
            sheet,
        )
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/remaining-work.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1 + 3)

        # Adjudication aging across batches at week's end: every
        # disagreement was adjudicated during the week, so the
        # all-batch register prints Blocking 0 and Batches 0 with
        # undefined ages, its CSV is header only, and both refuse
        # without an as-of.
        status, sheet = day.get(
            "/all-adjudication-aging/print?as_of=2027-01-15&max_wait_days=5"
        )
        self.assertEqual(status, 200)
        self.assertIn("Printable adjudication aging across batches", sheet)
        self.assertIn("Blocking 0", sheet)
        self.assertIn("Batches 0", sheet)
        self.assertIn("undefined", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(
            "/all-adjudication-aging.csv?as_of=2027-01-15&max_wait_days=5"
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)
        status, raw_bytes, _ = day.request("GET", "/all-adjudication-aging/print")
        self.assertEqual(status, 400)
