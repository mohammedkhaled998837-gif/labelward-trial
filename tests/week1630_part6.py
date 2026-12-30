"""Part 6 of the whole week, run in order by test_week1630."""

import tempfile
import urllib.parse

from tests.week1630_fixture import WeekBase


class WeekPart6(WeekBase):
    def week_part_6(self) -> None:
        day, store = self.day, self.store
        batch_id, items, labelers = self.batch_id, self.items, self.labelers
        assignment = self.assignment
        calibration = store.calibration(batch_id)
        self.assertEqual(
            (
                calibration["standing"],
                calibration["consensus"],
                calibration["discussing"],
                calibration["sessions"],
            ),
            (2, 1, 1, 1),
        )
        self.assertEqual(str(calibration["percent_consensus"]), "50.00")
        self.assertEqual(calibration["discussing_items"], ["W06"])
        status, page = day.get(f"/batch/{batch_id}/calibration")
        self.assertEqual(status, 200)
        self.assertIn("Calibration", page)
        # Printable calibration sheet at week's end: same standing
        # 2, share 50.00%, W06 still discussing, no form.
        status, sheet = day.get(f"/batch/{batch_id}/calibration/print")
        self.assertEqual(status, 200)
        self.assertIn("Calibration sheet", sheet)
        self.assertIn("50.00%", sheet)
        self.assertIn("CAL-W", sheet)
        self.assertIn("W06", sheet)
        self.assertNotIn("<form", sheet)

        # Span review queue at week's end: the week answers carry
        # no spans, so no task can enter and the done share is
        # undefined, never 0.
        span_review = store.span_review(batch_id)
        self.assertEqual(span_review["candidates"], [])
        self.assertEqual(span_review["standing"], 0)
        self.assertIsNone(span_review["percent_done"])
        status, page = day.get(f"/batch/{batch_id}/span-review")
        self.assertEqual(status, 200)
        self.assertIn("Span review queue", page)
        self.assertIn("undefined", page)
        # The printable sheet is the same empty queue on paper:
        # share undefined, no entries, and no form to submit.
        status, print_page = day.get(f"/batch/{batch_id}/span-review/print")
        self.assertEqual(status, 200)
        self.assertIn("Span review sheet", print_page)
        self.assertIn("undefined", print_page)
        self.assertIn("No span review assigned yet", print_page)
        self.assertNotIn("<form", print_page)

        # Delivery note print at week's end: the note is read from
        # the frozen record, so its version/file counts match the
        # recorded versions and deliveries exactly, the current
        # version is the highest recorded, and the printed page
        # carries a current file's full SHA-256.
        note = store.delivery_print(batch_id)
        self.assertEqual(note["versions"], len(store.list_delivery_versions(batch_id)))
        self.assertEqual(note["files"], len(store.list_deliveries(batch_id)))
        self.assertEqual(
            note["current_version_no"],
            max(v["version_no"] for v in store.list_delivery_versions(batch_id)),
        )
        current_row = next(row for row in note["rows"] if row["status"] == "current")
        status, page = day.get(f"/batch/{batch_id}/delivery-print")
        self.assertEqual(status, 200)
        self.assertIn("Delivery note", page)
        self.assertIn(current_row["files"][0]["sha256"], page)
        status, csv_text = day.get(f"/batch/{batch_id}/delivery-print.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), note["files"] + 1)

        # Training sheet at week's end: a session for Yara from the
        # week's adjudicated disagreements prints blind, with no
        # form; before/after read from the same session record.
        training = store.create_training_session(
            labelers["Yara"]["id"], "Week drill", "week bar", 50, "QA lead"
        )
        status, sheet = day.get(f"/training/{training['id']}/print")
        self.assertEqual(status, 200)
        self.assertIn("Training sheet", sheet)
        self.assertIn("Week drill", sheet)
        self.assertIn("undefined", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/training/{training['id']}/print.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), training["total"] + 1)
        # The sessions list prints the same week drill, blind and
        # form-free, and its CSV carries header plus the sessions.
        status, list_sheet = day.get("/training/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable training sessions", list_sheet)
        self.assertIn("Week drill", list_sheet)
        self.assertIn("undefined", list_sheet)
        self.assertNotIn("<form", list_sheet)
        status, raw_bytes, _ = day.request("GET", "/training.csv")
        self.assertEqual(status, 200)
        self.assertIn("Week drill", raw_bytes.decode("utf-8"))
        # Training decisions at week's end: the week's one session
        # was created once and never cancelled, so the register is
        # Decisions 1 = Created 1 and the CSV is header + that row.
        status, sheet = day.get("/training/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable training decisions", sheet)
        self.assertIn("Decisions 1", sheet)
        self.assertIn("Created 1", sheet)
        self.assertIn("Cancelled 0", sheet)
        self.assertIn("Week drill", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/training/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)

        # Review turnaround sheet at week's end: the week's target
        # 3 days and packets print as recorded — share 50.00%,
        # RV-W2 over, RV-W3 pending — with no form.
        turnaround = store.review_sla(batch_id)
        self.assertEqual(turnaround["target_days"], 3)
        self.assertEqual(str(turnaround["percent_within"]), "50.00")
        status, sheet = day.get(f"/batch/{batch_id}/review-sla/print")
        self.assertEqual(status, 200)
        self.assertIn("Review turnaround sheet", sheet)
        self.assertIn("50.00%", sheet)
        self.assertIn("RV-W2", sheet)
        self.assertIn("RV-W3", sheet)
        self.assertNotIn("<form", sheet)

        # Tasks sheet at week's end: all 14 week tasks print with
        # their finals and provenance, W01 among them, no form;
        # the CSV carries the same 14 rows.
        status, sheet = day.get(f"/batch/{batch_id}/items/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable tasks", sheet)
        self.assertIn("Tasks 14", sheet)
        self.assertIn("W01", sheet)
        self.assertIn("W14", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/items.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 15)

        # Projects sheet at week's end: the week batch was imported
        # with No project, so the sheet names no projects yet and
        # prints with no form; the CSV is its header only.
        status, sheet = day.get("/projects/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable projects", sheet)
        self.assertIn("Projects 0", sheet)
        self.assertIn("No projects yet.", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/projects.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # Project history register at week's end: no project was
        # created or changed in the week, named as such on the
        # sheet with no form; the CSV is the header only.
        status, sheet = day.get("/projects/history/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable project history", sheet)
        self.assertIn("Entries 0", sheet)
        self.assertIn("No project changes yet", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/projects/history.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # Handovers sheet at week's end: the week's one standing
        # handover prints acknowledged, 2 open and 1 done
        # (33.33%), with no form; the CSV carries the same row.
        status, sheet = day.get("/handover/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable shift handovers", sheet)
        self.assertIn("Handovers 1", sheet)
        self.assertIn("Week-end night shift", sheet)
        self.assertIn("33.33% done", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/handover.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)

        # Handover decisions at week's end: the week's one
        # handover was created once and never withdrawn, so the
        # register is Decisions 1 = Created 1 + Withdrawn 0 and
        # the CSV is header + that one row.
        status, sheet = day.get("/handover/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable handover decisions", sheet)
        self.assertIn("Decisions 1", sheet)
        self.assertIn("Created 1", sheet)
        self.assertIn("Withdrawn 0", sheet)
        self.assertIn("Week-end night shift", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/handover/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)

        # Instructions sheet at week's end: one set written for the
        # week, version 1 in force and version 2 upcoming with its
        # reason; the sheet prints both named as such, no form, and
        # the CSV carries the same two version rows.
        week_set = store.create_instruction_set(
            "Week sentiment",
            ["positive", "negative", "neutral"],
            "Label the overall tone of the week batch.",
            "QA lead",
        )
        store.add_instruction_version(
            week_set["id"],
            "Label tone; sarcasm is negative.",
            "sarcasm cases in the week batch",
            "QA lead",
        )
        status, sheet = day.get("/instructions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable labeling instructions", sheet)
        self.assertIn("Instruction sets 1", sheet)
        self.assertIn("Versions 2", sheet)
        self.assertIn("In force 1", sheet)
        self.assertIn("Upcoming 1", sheet)
        self.assertIn("Week sentiment", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/instructions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 3)

        # Instruction decisions at week's end: the week set was
        # created once and version 2 added once, never activated
        # or withdrawn, so the register is Decisions 2 and the
        # CSV is header + those two rows.
        status, sheet = day.get("/instructions/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable instruction decisions", sheet)
        self.assertIn("Decisions 2", sheet)
        self.assertIn("Sets created 1", sheet)
        self.assertIn("Versions added 1", sheet)
        self.assertIn("Week sentiment", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/instructions/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 3)

        # Batch instructions citation sheet: the week batch cites
        # no attached version (the week set was never attached),
        # named as such with no form, CSV header + none row.
        status, sheet = day.get(f"/batch/{batch_id}/instructions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable batch instructions", sheet)
        self.assertIn("Attached 0", sheet)
        self.assertIn("No instructions recorded for this batch", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/instructions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)

        # No version was ever attached to the week batch, so its
        # instructions history register prints 0 named empty and
        # its CSV is header only.
        status, sheet = day.get(f"/batch/{batch_id}/instructions-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable instructions history", sheet)
        self.assertIn("Instruction events 0", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/instructions-history.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1)

        # Batches sheet at week's end: the week batch (14 tasks),
        # week-next (4 tasks) and compare-empty (1 task), all
        # active; the sheet prints all with no form and the CSV
        # carries the same three batch rows.
        status, sheet = day.get("/batches/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable batches", sheet)
        self.assertIn("Batches 3", sheet)
        self.assertIn("Active 3", sheet)
        self.assertIn("Archived 0", sheet)
        self.assertIn("Tasks 19", sheet)
        self.assertIn("week-batch", sheet)
        self.assertIn("compare-empty", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/batches.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 4)
        # Dashboard sheet at week's end: the week batch stands on
        # the home sheet with its import report, no form; the CSV
        # carries a row per batch.
        status, sheet = day.get("/dashboard/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable dashboard", sheet)
        self.assertIn("week-batch", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/dashboard.csv")
        self.assertEqual(status, 200)
        self.assertIn("week-batch", csv_text)
        self.assertGreaterEqual(len(csv_text.strip().splitlines()), 2)

        # One week task prints whole: W01 double-labeled and agreed
        # positive, assignments 2, no form, CSV header + 2 rows.
        status, sheet = day.get(f"/item/{items['W01']['id']}/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable task W01", sheet)
        self.assertIn("Assignments 2", sheet)
        self.assertIn("Final label: <strong>positive</strong>", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/item/{items['W01']['id']}.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 3)
        # One week assignment prints blind: Lina's W01 sheet shows
        # her own agreed positive answer and no form; the CSV
        # carries header + her one row.
        w01_lina = assignment("Lina", "W01")["id"]
        status, sheet = day.get(f"/assignment/{w01_lina}/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable assignment W01", sheet)
        self.assertIn("Lina", sheet)
        self.assertIn("current: positive", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/assignment/{w01_lina}.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)
        self.assertIn("W01", csv_text)
        self.assertIn("positive", csv_text)
        # Backups sheet at week's end: one backup of the week
        # database in a folder the lead enters prints with its
        # manifest, no form; the CSV carries the same row, and
        # without a folder nothing is assumed.
        with tempfile.TemporaryDirectory(dir=".") as folder:
            store.create_backup(folder, created_by="QA lead")
            query = urllib.parse.urlencode({"folder": folder})
            status, sheet = day.get(f"/backup/print?{query}")
            self.assertEqual(status, 200)
            self.assertIn("Printable backups", sheet)
            self.assertIn("Backups 1", sheet)
            self.assertIn("With manifest 1", sheet)
            self.assertNotIn("<form", sheet)
            status, csv_text = day.get(f"/backup.csv?{query}")
            self.assertEqual(status, 200)
            self.assertEqual(len(csv_text.strip().splitlines()), 2)
        status, body = day.get("/backup/print")
        self.assertEqual(status, 400)
        self.assertIn("no backup folder is assumed", body)
        # The week's one backup creation stands in the backup
        # decisions register, no form; CSV header + that row.
        status, sheet = day.get("/backup/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable backup decisions", sheet)
        self.assertIn("Decisions 1", sheet)
        self.assertIn("created 1", sheet)
        self.assertIn("restored 0", sheet)
        self.assertIn("QA lead", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/backup/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)
        # Import reports sheet at week's end: every import of the
        # week stands on one sheet with no form, the week batch
        # among them; the CSV carries a row per report.
        status, sheet = day.get("/import-reports/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable import reports", sheet)
        self.assertIn("week-batch", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/import-reports.csv")
        self.assertEqual(status, 200)
        self.assertIn("week-batch", csv_text)
        self.assertGreaterEqual(len(csv_text.strip().splitlines()), 2)

        # The week batch's event log prints whole, newest first,
        # with kind counts and no form; the CSV has a row per event.
        status, sheet = day.get(f"/batch/{batch_id}/events/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable event log", sheet)
        self.assertIn("week-batch", sheet)
        self.assertIn("submitted", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/events.csv")
        self.assertEqual(status, 200)
        self.assertGreater(len(csv_text.strip().splitlines()), 2)

        # The week batch's delivery plan prints with its counts and
        # no form; the CSV has a row per task.
        status, sheet = day.get(f"/batch/{batch_id}/deliver/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable delivery plan", sheet)
        self.assertIn("week-batch", sheet)
        self.assertIn("deliverable", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/deliver.csv")
        self.assertEqual(status, 200)
        self.assertGreater(len(csv_text.strip().splitlines()), 2)

        # The week batch's final corrections print with their
        # counts and no form; the CSV has a row per correction.
        status, sheet = day.get(f"/batch/{batch_id}/final-corrections/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable final corrections", sheet)
        self.assertIn("week-batch", sheet)
        self.assertIn("Corrections 1", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/batch/{batch_id}/final-corrections.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)
