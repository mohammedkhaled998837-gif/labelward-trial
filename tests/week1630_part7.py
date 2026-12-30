"""Part 7 of the whole week, run in order by test_week1630."""

from tests.week1630_fixture import WeekBase


class WeekPart7(WeekBase):
    def week_part_7(self) -> None:
        day = self.day
        batch_id, items, labelers = self.batch_id, self.items, self.labelers
        # The archives register at week's end: no year archived or
        # deleted in the week, named as such on the sheet with no
        # form; the CSV is the header only.
        status, sheet = day.get("/periods/archives/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable archives", sheet)
        self.assertIn("Archives 0", sheet)
        self.assertIn("Tombstones 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/periods/archives.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)
        # No year-archive decision in the week either: the
        # decisions register names Decisions 0 with no form, and
        # its CSV is the header only.
        status, sheet = day.get("/periods/archive-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable year-archive decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/periods/archive-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)
        # The week recorded calibration entries but corrected,
        # withdrew or restored none: the calibration decisions
        # register names Decisions 0 with no form, CSV header only.
        status, sheet = day.get("/calibration/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable calibration decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/calibration/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)
        # The week declared a review target and packets but
        # corrected, withdrew or restored none: the turnaround
        # decisions register names Decisions 0, CSV header only.
        status, sheet = day.get("/review-sla/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable review turnaround decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/review-sla/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # The week batch's delivery history prints the whole frozen
        # register with no form: partial v1, finished v2 (baseline
        # report files frozen beside it at correction), corrected
        # v3 — versions 3, deliveries 7; the CSV has a row per file.
        status, sheet = day.get(f"/batch/{batch_id}/deliveries/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable delivery history", sheet)
        self.assertIn("week-batch", sheet)
        self.assertIn("Versions 3", sheet)
        self.assertIn("Deliveries 7", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/deliveries.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 8)

        # The all-batch delivery register at week's end: the week
        # batch's three versions and seven files are the whole
        # register (the empty batch delivered nothing), no form;
        # the CSV is header + 7.
        status, sheet = day.get("/all-deliveries/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable deliveries across batches", sheet)
        self.assertIn("Versions 3", sheet)
        self.assertIn("Deliveries 7", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/all-deliveries.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 8)

        # The labeler merge register at week's end: no labeler
        # records were merged in the week, named as such on the
        # sheet with no form; the CSV is the header only.
        status, sheet = day.get("/labelers/merges/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable labeler merges", sheet)
        self.assertIn("Merges 0", sheet)
        self.assertIn("No labeler merges yet", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/labelers/merges.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)
        # The Import screen's own choices print as a guide with no
        # form; the CSV carries a row per named choice.
        status, sheet = day.get("/import/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable import guide", sheet)
        self.assertIn("Formats 3", sheet)
        self.assertIn("windows-1256", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/import.csv")
        self.assertEqual(status, 200)
        self.assertIn("label_studio", csv_text)
        self.assertGreater(len(csv_text.strip().splitlines()), 2)

        # The cause-category register at week's end prints with
        # no form; the CSV has a row per category named in the
        # week (header only when none were named).
        status, sheet = day.get("/errors/categories/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable cause categories", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/errors/categories.csv")
        self.assertEqual(status, 200)
        self.assertIn("category", csv_text.splitlines()[0])

        # No pattern cause was recorded or cleared in the week,
        # so the decisions register prints 0 named empty, CSV
        # header only.
        status, sheet = day.get("/errors/cause-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable pattern-cause decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/errors/cause-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # No cause category was renamed or removed in the week,
        # so the changes register prints 0 named empty, CSV
        # header only.
        status, sheet = day.get("/errors/category-changes/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable cause-category changes", sheet)
        self.assertIn("Changes 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/errors/category-changes.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # The corrected week task's own history prints with no
        # form: its events and the one final correction; the CSV
        # carries a row per event and correction.
        status, sheet = day.get(f"/item/{items['W13']['id']}/history/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable task history", sheet)
        self.assertIn("W13", sheet)
        self.assertIn("Corrections 1", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/item/{items['W13']['id']}/history.csv")
        self.assertEqual(status, 200)
        self.assertIn("correction", csv_text)
        # The week batch's label set prints as a register with no
        # form: its three current labels, and the CSV carries a
        # current row per label.
        status, sheet = day.get(f"/batch/{batch_id}/label-set/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable label set", sheet)
        self.assertIn("Current labels 3", sheet)
        self.assertIn("positive", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/label-set.csv")
        self.assertEqual(status, 200)
        self.assertIn("current,positive", csv_text)
        # Printable label-change decisions across batches for the
        # week: no label was added, renamed, or removed in the
        # week, so Decisions 0 named empty and the CSV is header
        # only.
        status, sheet = day.get("/label-change-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable label-change decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/label-change-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)
        # The week batch's accepted singles print as a register
        # with no form: its 2 accepted singles at week end, and the CSV
        # carries a row per accepted single.
        status, sheet = day.get(f"/batch/{batch_id}/accepted-singles/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable accepted singles", sheet)
        self.assertIn("Accepted singles 2", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/accepted-singles.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1 + 2)

        # The week batch's undone acceptances print as a register
        # with no form: no acceptance was undone in the week, so 0
        # named empty and the CSV is header only.
        status, sheet = day.get(f"/batch/{batch_id}/undone-acceptances/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable undone acceptances", sheet)
        self.assertIn("Undone acceptances 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/undone-acceptances.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # The week batch's acceptance decisions print as a register
        # with no form: W11, W12 and W13 were accepted during the
        # week, so 3 decisions and the CSV carries a row per one.
        status, sheet = day.get(f"/batch/{batch_id}/acceptance-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable acceptance decisions", sheet)
        self.assertIn("Acceptance decisions 3", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/acceptance-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1 + 3)

        # The week's labeler name swaps print as a register with
        # no form: nobody swapped names in the week, so 0 named
        # empty and the CSV is header only.
        status, sheet = day.get("/labelers/name-swaps/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable labeler name swaps", sheet)
        self.assertIn("Name swaps 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/labelers/name-swaps.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # Lina's own queue at week's end prints task by task with
        # no form and no other labeler's name; the CSV carries a
        # row per assignment in queue order.
        status, sheet = day.get(f"/labeler/{labelers['Lina']['id']}/queue/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable labeler queue", sheet)
        self.assertIn("Lina", sheet)
        self.assertNotIn("Yara", sheet)
        self.assertNotIn("<form", sheet)
        # The week batch's own project prints with no form: it was
        # imported with No project, so current is Unassigned and
        # changes are 0; the CSV carries its current row.
        status, sheet = day.get(f"/batch/{batch_id}/project/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable batch project", sheet)
        self.assertIn("Current project: Unassigned (No project)", sheet)
        self.assertIn("Changes 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/project.csv")
        self.assertEqual(status, 200)
        self.assertIn("current,,,Unassigned", csv_text)

        # The week batch's assignments print task by task with no
        # form and no answer; the CSV carries a row per assignment.
        status, sheet = day.get(f"/batch/{batch_id}/assignments/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable batch assignments", sheet)
        self.assertIn("Assignments ", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/assignments.csv")
        self.assertEqual(status, 200)
        self.assertGreater(len(csv_text.strip().splitlines()), 1)
        week_assignment_lines = len(csv_text.strip().splitlines())

        # The all-batch assignments register at week's end carries
        # the week batch's assignments plus the other batches
        # assigned during the week, no form; its CSV has more
        # lines than the week batch's own assignments CSV.
        status, sheet = day.get("/all-assignments/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable assignments across batches", sheet)
        self.assertIn("week-batch", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/all-assignments.csv")
        self.assertEqual(status, 200)
        self.assertGreater(len(csv_text.strip().splitlines()), week_assignment_lines)

        status, csv_text = day.get(f"/labeler/{labelers['Lina']['id']}/queue.csv")
        self.assertEqual(status, 200)
        self.assertIn("assignment", csv_text.splitlines()[0])
        self.assertGreater(len(csv_text.strip().splitlines()), 1)

        # The week batch's quality-bar register prints with no
        # form; no bar was set in the week, named as such, and
        # the CSV is header + current row.
        status, sheet = day.get(f"/batch/{batch_id}/quality-bar/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable quality bar", sheet)
        self.assertIn("Changes 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/quality-bar.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)

        # The week batch's one rename attempt was refused while
        # archived, so its name register prints Renames 0 with no
        # form, and the CSV is header + current row.
        status, sheet = day.get(f"/batch/{batch_id}/name-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable batch name history", sheet)
        self.assertIn("Renames 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/name-history.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)
        # No import was reversed in the week, so the deleted
        # batches register prints 0 named empty and its CSV is
        # header only.
        status, sheet = day.get("/batches/deleted/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable deleted batches", sheet)
        self.assertIn("Deleted batches 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/batches/deleted.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)
        # No assignment was removed in the week, so the removed
        # assignments register prints 0 named empty and its CSV is
        # header only.
        status, sheet = day.get(f"/batch/{batch_id}/removed-assignments/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable removed assignments", sheet)
        self.assertIn("Removed assignments 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/removed-assignments.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)
        # Yara withdrew her W10 label in the week, so the withdrawn
        # labels register prints that one withdrawal and its CSV is
        # header plus one row.
        status, sheet = day.get(f"/batch/{batch_id}/withdrawn-labels/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable withdrawn labels", sheet)
        self.assertIn("Withdrawn labels 1", sheet)
        self.assertIn("task W10 withdrawn by Yara", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/withdrawn-labels.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)
        # No assignment was reassigned in the week either, so the
        # reassigned assignments register prints 0 named empty and
        # its CSV is header only.
        status, sheet = day.get(f"/batch/{batch_id}/reassigned-assignments/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable reassigned assignments", sheet)
        self.assertIn("Reassigned assignments 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/reassigned-assignments.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # W14 was excluded by decision in the week, so the task
        # exclusions register prints that one decision and its CSV
        # is header plus one row.
        status, sheet = day.get(f"/batch/{batch_id}/exclusions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable task exclusions", sheet)
        self.assertIn("Exclusion events 1", sheet)
        self.assertIn("Currently excluded 1", sheet)
        self.assertIn("task W14", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/exclusions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)
        self.assertIn("task_excluded", csv_text)
        # Five disagreements were adjudicated in the week and the
        # delivered-final correction is a sixth decision, so the
        # adjudications register prints 6 and its CSV is header+6.
        status, sheet = day.get(f"/batch/{batch_id}/adjudications/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable adjudications", sheet)
        self.assertIn("Adjudications 6", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/adjudications.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 7)
        # No adjudication was undone in the week, so the undone
        # adjudications register prints 0 named empty and its CSV
        # is header only.
        status, sheet = day.get(f"/batch/{batch_id}/undone-adjudications/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable undone adjudications", sheet)
        self.assertIn("Undone adjudications 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/undone-adjudications.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)
        # No send-back was recalled in the week, so the recalled
        # send-backs register prints 0 named empty and its CSV is
        # header only.
        status, sheet = day.get(f"/batch/{batch_id}/recalled-send-backs/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable recalled send-backs", sheet)
        self.assertIn("Recalled send-backs 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/recalled-send-backs.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # Nothing was sent back in the week, so the send-backs
        # register prints 0 named empty and its CSV is header only.
        status, sheet = day.get(f"/batch/{batch_id}/send-backs/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable send-backs", sheet)
        self.assertIn("Send-backs 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/send-backs.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # No rework note was edited in the week, so the rework
