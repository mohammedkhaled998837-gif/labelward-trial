"""Part 5 of the whole week, run in order by test_week1630."""

from tests.week1630_fixture import WeekBase


class WeekPart5(WeekBase):
    def week_part_5(self) -> None:
        day, store = self.day, self.store
        batch_id, items = self.batch_id, self.items
        # the assigned labelers. GW-2 effective 2027-01-05, Lina
        # acknowledged, Yara pending: assigned 2, acknowledged 1,
        # pending 1 named Yara, share 50.00.
        gw = store.add_guideline_version(
            batch_id,
            "GW-2",
            "2027-01-05",
            "Neutral means no opinion either way",
            "QA lead",
        )
        store.add_guideline_ack(
            batch_id,
            gw,
            "Lina",
            "acknowledged",
            "QA lead",
            ack_date="2027-01-06",
        )
        store.add_guideline_ack(batch_id, gw, "Yara", "pending", "QA lead")
        guideline = store.guideline_version(batch_id)
        self.assertEqual(guideline["current_version"], "GW-2")
        self.assertEqual(
            (
                guideline["assigned"],
                guideline["acknowledged"],
                guideline["pending"],
            ),
            (2, 1, 1),
        )
        self.assertEqual(guideline["pending_labelers"], ["Yara"])
        self.assertEqual(str(guideline["percent_acknowledged"]), "50.00")
        status, page = day.get(f"/batch/{batch_id}/guideline-version")
        self.assertEqual(status, 200)
        self.assertIn("GW-2", page)
        self.assertIn("50.00%", page)
        status, sheet = day.get(f"/batch/{batch_id}/guideline-version/print")
        self.assertEqual(status, 200)
        self.assertIn("GW-2", sheet)
        self.assertIn("50.00%", sheet)
        self.assertIn("Yara", sheet)
        self.assertNotIn("<form", sheet)
        # Guideline decisions register: the week recorded a version
        # and acknowledgements but corrected, withdrew, and restored
        # none, so Decisions 0 and CSV header only, no form.
        status, sheet = day.get("/guideline/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 0", sheet)
        self.assertNotIn("<form", sheet)
        status, raw_bytes, _ = day.request("GET", "/guideline/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw_bytes.decode().strip().splitlines()), 1)

        # Review turnaround for the week batch: target 3 days,
        # RV-W1 ready 2027-01-06 reviewed 2027-01-08 is 2 days
        # within, RV-W2 ready 2027-01-06 reviewed 2027-01-11 is 5
        # days over, RV-W3 pending: reviewed 2, pending 1 named
        # RV-W3, within 1, over 1 named RV-W2, share 50.00,
        # average 3.50, longest 5.
        store.add_review_sla_target(
            batch_id, "3", "client contract", "QA lead", "2027-01-05", "QA lead"
        )
        store.add_review_sla_entry(
            batch_id,
            "RV-W1",
            "2027-01-06",
            "reviewed",
            "Lina",
            "QA lead",
            reviewed_date="2027-01-08",
        )
        store.add_review_sla_entry(
            batch_id,
            "RV-W2",
            "2027-01-06",
            "reviewed",
            "Yara",
            "QA lead",
            reviewed_date="2027-01-11",
        )
        store.add_review_sla_entry(
            batch_id, "RV-W3", "2027-01-07", "pending", "Lina", "QA lead"
        )
        sla = store.review_sla(batch_id)
        self.assertEqual((sla["reviewed"], sla["pending"]), (2, 1))
        self.assertEqual(sla["pending_references"], ["RV-W3"])
        self.assertEqual((sla["within"], sla["over"]), (1, 1))
        self.assertEqual(sla["over_references"], ["RV-W2"])
        self.assertEqual(str(sla["percent_within"]), "50.00")
        self.assertEqual(str(sla["average_days"]), "3.50")
        self.assertEqual(sla["longest_days"], 5)
        status, page = day.get(f"/batch/{batch_id}/review-sla")
        self.assertEqual(status, 200)
        self.assertIn("RV-W2", page)
        self.assertIn("50.00%", page)

        # Archive the finished week batch: every task is final or
        # excluded, so it closes read-only; renaming is refused
        # naming the archive, the archive page and CSV stay
        # readable, and restoring with a reason reopens it.
        archive_state = store.batch_archive_state(batch_id)
        self.assertEqual(archive_state["unfinished"], 0)
        self.assertEqual(
            archive_state["tasks"],
            archive_state["final"] + archive_state["excluded"],
        )
        store.archive_batch(batch_id, "QA lead", "week delivered")
        with self.assertRaises(Exception) as caught:
            store.rename_batch(batch_id, "renamed week", "QA lead")
        self.assertIn("archived", str(caught.exception))
        status, page = day.get(f"/batch/{batch_id}/archive")
        self.assertEqual(status, 200)
        self.assertIn("Archived", page)
        status, csv_text = day.get(f"/batch/{batch_id}/archive.csv")
        self.assertEqual(status, 200)
        self.assertIn("yes", csv_text)
        status, sheet = day.get(f"/batch/{batch_id}/archive/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable batch archive", sheet)
        self.assertIn("Archived", sheet)
        self.assertIn("week delivered", sheet)
        self.assertNotIn("<form", sheet)
        store.restore_batch(batch_id, "QA lead", "client follow-up")
        self.assertFalse(store.batch_archive_state(batch_id)["archived"])
        # Both decisions stay on the archive decisions register,
        # newest first, CSV header + 2.
        status, decisions_print = day.get(f"/batch/{batch_id}/archive-history/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable archive decisions", decisions_print)
        self.assertIn("Archive decisions 2", decisions_print)
        self.assertIn("restored archived batch: client follow-up", decisions_print)
        self.assertIn("archived finished batch: week delivered", decisions_print)
        self.assertNotIn("<form", decisions_print)
        status, decisions_csv = day.get(f"/batch/{batch_id}/archive-history.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(decisions_csv.strip().splitlines()), 1 + 2)
        # The same two decisions on the all-batch batch-archive
        # decisions register: Decisions 2 = Archived 1 + Restored 1,
        # CSV header + 2.
        status, sheet = day.get("/batch-archive-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable batch-archive decisions", sheet)
        self.assertIn("Decisions 2", sheet)
        self.assertIn("Archived 1", sheet)
        self.assertIn("Restored 1", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/batch-archive-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 1 + 2)

        # Month sheet at week's end: the week batch is in the chosen
        # period, totals reconcile, and the sheet has no form. No
        # period chosen is refused by name.
        status, sheet = day.get("/month/print?start=2000-01-01&end=2100-01-01")
        self.assertEqual(status, 200)
        self.assertIn("Printable month", sheet)
        self.assertNotIn("<form", sheet)
        status, body = day.get("/month/print")
        self.assertEqual(status, 400)
        self.assertIn("no period is assumed", body)
        status, month_csv = day.get("/month.csv?start=2000-01-01&end=2100-01-01")
        self.assertEqual(status, 200)
        self.assertIn("start,end,section,name", month_csv)
        self.assertIn("2000-01-01,2100-01-01,total,all batches", month_csv)
        status, body = day.get("/month.csv")
        self.assertEqual(status, 400)
        self.assertIn("no period is assumed", body)

        # Month corrections sheet at week's end: the same period's
        # corrections register prints with no form, and its CSV
        # carries the period dates; no period is refused by name.
        status, sheet = day.get(
            "/month/corrections/print?start=2000-01-01&end=2100-01-01"
        )
        self.assertEqual(status, 200)
        self.assertIn("Printable month corrections", sheet)
        self.assertNotIn("<form", sheet)
        status, corrections_csv = day.get(
            "/month/corrections.csv?start=2000-01-01&end=2100-01-01"
        )
        self.assertEqual(status, 200)
        self.assertIn("start,end,batch_name,external_id", corrections_csv)
        status, body = day.get("/month/corrections/print")
        self.assertEqual(status, 400)
        self.assertIn("no period is assumed", body)

        # Month project split sheet at week's end: the same
        # period's Projects section prints with no form, Unassigned
        # and Total named, and its CSV carries the period dates.
        status, sheet = day.get("/month/projects/print?start=2000-01-01&end=2100-01-01")
        self.assertEqual(status, 200)
        self.assertIn("Printable month projects", sheet)
        self.assertIn("Unassigned", sheet)
        self.assertIn("Total", sheet)
        self.assertNotIn("<form", sheet)
        status, projects_csv = day.get(
            "/month/projects.csv?start=2000-01-01&end=2100-01-01"
        )
        self.assertEqual(status, 200)
        self.assertIn("start,end,project,imported", projects_csv)
        self.assertIn("2000-01-01,2100-01-01,Total", projects_csv)

        # Month labelers sheet at week's end: the same period's
        # Labelers section prints with no form, and its CSV
        # carries the period dates on every row.
        status, sheet = day.get("/month/labelers/print?start=2000-01-01&end=2100-01-01")
        self.assertEqual(status, 200)
        self.assertIn("Printable month labelers", sheet)
        self.assertIn("Labelers", sheet)
        self.assertNotIn("<form", sheet)
        status, labelers_csv = day.get(
            "/month/labelers.csv?start=2000-01-01&end=2100-01-01"
        )
        self.assertEqual(status, 200)
        self.assertIn("start,end,labeler,standing", labelers_csv)
        self.assertIn("2000-01-01,2100-01-01,", labelers_csv)
        # Month batches sheet at week's end: the same period's
        # batch rows print with no form, and its CSV carries the
        # period dates; no period is refused by name.
        status, sheet = day.get("/month/batches/print?start=2000-01-01&end=2100-01-01")
        self.assertEqual(status, 200)
        self.assertIn("Printable month batches", sheet)
        self.assertNotIn("<form", sheet)
        status, batches_csv = day.get(
            "/month/batches.csv?start=2000-01-01&end=2100-01-01"
        )
        self.assertEqual(status, 200)
        self.assertIn("start,end,batch,type,imported", batches_csv)
        status, body = day.get("/month/batches/print")
        self.assertEqual(status, 400)
        self.assertIn("no period is assumed", body)

        # Repeated errors sheet at week's end: same patterns as the
        # screen, no form, and the CSV carries the same counts.
        status, sheet = day.get("/errors/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable repeated errors", sheet)
        self.assertNotIn("<form", sheet)
        status, errors_csv = day.get("/errors.csv")
        self.assertEqual(status, 200)
        self.assertIn("labeler,chose,final", errors_csv)

        # Periods sheet at week's end: the week batch's month prints
        # with the same state as the screen, no form, CSV same rows,
        # and no level/period chosen is refused by name.
        status, sheet = day.get("/periods/print?level=month&period=2026-12")
        self.assertEqual(status, 200)
        self.assertIn("Printable periods", sheet)
        self.assertIn("month 2026-12", sheet)
        self.assertNotIn("<form", sheet)
        status, periods_csv = day.get("/periods.csv?level=month&period=2026-12")
        self.assertEqual(status, 200)
        self.assertIn("level,period", periods_csv)
        status, body = day.get("/periods/print")
        self.assertEqual(status, 400)
        self.assertIn("no period is assumed", body)

        # Issued version sheet at week's end: issue the week month,
        # its frozen version prints and downloads as CSV, no form.
        store.set_fiscal_start_month(1, actor="QA lead")
        # Fiscal setting sheet at week's end: January named by the
        # QA lead prints with no form, CSV same current row.
        status, sheet = day.get("/periods/fiscal/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable fiscal-year setting", sheet)
        self.assertIn("January", sheet)
        self.assertIn("QA lead", sheet)
        self.assertNotIn("<form", sheet)
        status, fiscal_csv = day.get("/periods/fiscal.csv")
        self.assertEqual(status, 200)
        self.assertIn("standing,fiscal_start_month", fiscal_csv)
        self.assertIn("current,1,January,QA lead", fiscal_csv)
        issued = store.issue_period(
            "month",
            "2026-12",
            issuer="QA lead",
            issued_date="2027-01-05",
            note="week close",
        )
        assert issued is not None
        self.assertEqual(issued["version_no"], 1)
        status, sheet = day.get(f"/period-report/{issued['id']}/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable issued period report", sheet)
        self.assertIn("v1", sheet)
        self.assertNotIn("<form", sheet)
        status, issued_csv = day.get(f"/period-report/{issued['id']}.csv")
        self.assertEqual(status, 200)
        self.assertIn("level,period_start", issued_csv)
        # The whole issued register prints the week's one issued
        # month, and its CSV is header + that one row.
        status, sheet = day.get("/periods/issued/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable issued reports", sheet)
        self.assertIn("Issued reports 1", sheet)
        self.assertIn("2026-12", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get("/periods/issued.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(csv_text.strip().splitlines()), 2)

        # Quality gate at week's end: every task final or excluded,
        # so completion is 100.00% and a 100% gate passes.
        store.add_quality_gate(batch_id, "completion", "100", "QA lead")
        gate = store.quality_gate(batch_id)
        self.assertEqual((gate["standing"], gate["passed"], gate["failed"]), (1, 1, 0))
        self.assertEqual(str(gate["rows"][0]["observed_percent"]), "100.00")
        status, page = day.get(f"/batch/{batch_id}/quality-gate")
        self.assertEqual(status, 200)
        self.assertIn("Quality gate", page)
        # The printable sheet is the same verdict on paper:
        # completion 100.00% passes, and no form to submit.
        status, print_page = day.get(f"/batch/{batch_id}/quality-gate/print")
        self.assertEqual(status, 200)
        self.assertIn("Quality gate sheet", print_page)
        self.assertIn("100.00%", print_page)
        self.assertIn("pass", print_page)
        self.assertNotIn("<form", print_page)

        # Batch compare at week's end: the week batch against a
        # fresh empty batch. The empty side has compared 0, so its
        # agreement is undefined and the difference is undefined.
        from labelward.import_csv import parse_csv as _parse_csv

        _labels = ["positive", "negative", "neutral"]
        empty_result = _parse_csv("id,text\nE1,empty side\n", _labels)
        empty_id, _ = store.create_batch_from_import(
            "compare-empty", "classification", _labels, "csv", empty_result
        )
        comparison = store.batch_compare(batch_id, empty_id)
        self.assertEqual(comparison["right"]["compared"], 0)
        self.assertIsNone(comparison["right"]["agreement_percent"])
        self.assertIsNone(comparison["difference"]["agreement_percent"])
        self.assertEqual(
            comparison["difference"]["tasks"],
            1 - comparison["left"]["tasks"],
        )
        status, page = day.get(f"/batch-compare?left={batch_id}&right={empty_id}")
        self.assertEqual(status, 200)
        self.assertIn("Batch compare", page)
        self.assertIn("undefined", page)
        status, page = day.get(f"/batch-compare/print?left={batch_id}&right={empty_id}")
        self.assertEqual(status, 200)
        self.assertIn("Batch compare", page)
        self.assertIn("undefined", page)
        self.assertNotIn("<form", page)

        # Rework queue at week's end: W05/W06 are adjudicated
        # disagreements. One assigned open to Yara, one done by
        # Lina: standing 2, open 1, done 1, share 50.00.
        store.add_rework_queue_item(
            batch_id,
            items["W05"]["id"],
            "Yara",
            "2027-01-14",
            "Redo W05 against the adjudicated final",
            "open",
            "QA lead",
        )
        store.add_rework_queue_item(
            batch_id,
            items["W06"]["id"],
            "Lina",
            "2027-01-14",
            "Redo W06 against the adjudicated final",
            "done",
            "QA lead",
            done_date="2027-01-15",
            done_by="Lina",
            done_note="redone and checked",
        )
        queue = store.rework_queue(batch_id)
        self.assertEqual((queue["standing"], queue["open"], queue["done"]), (2, 1, 1))
        self.assertEqual(str(queue["percent_done"]), "50.00")
        self.assertEqual(queue["open_items"], ["W05"])
        status, page = day.get(f"/batch/{batch_id}/rework-queue")
        self.assertEqual(status, 200)
        self.assertIn("Rework queue", page)
        # Printable rework queue sheet for the week: same standing
        # 2, open 1 (Yara, W05), done 1, share 50.00%, no form.
        status, page = day.get(f"/batch/{batch_id}/rework-queue/print")
        self.assertEqual(status, 200)
        self.assertIn("Rework queue sheet", page)
        self.assertIn("50.00%", page)
        self.assertIn("Yara 1", page)
        self.assertIn("W05", page)
        self.assertNotIn("<form", page)

        # Calibration at week's end: W05 reached consensus in
        # session CAL-W, W06 is still discussing: standing 2,
        # consensus 1, discussing 1, share 50.00, sessions 1.
        store.add_calibration_entry(
            batch_id,
            "CAL-W",
            "2027-01-14",
            "Mona",
            items["W05"]["id"],
            "consensus",
            "positive",
            "agreed on the boundary example",
            "QA lead",
        )
        store.add_calibration_entry(
            batch_id,
            "CAL-W",
            "2027-01-14",
            "Mona",
            items["W06"]["id"],
            "discussing",
            None,
            "boundary still open",
            "QA lead",
        )
