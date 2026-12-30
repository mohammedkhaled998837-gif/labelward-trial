"""Part 1 of the whole week, run in order by test_week1630."""

import csv
import io
import json
from decimal import Decimal, localcontext

from labelward.store_batches_assign import LabelerQueueRow
from tests.week1630_fixture import WeekBase, week_file


class WeekPart1(WeekBase):
    def week_part_1(self) -> None:
        day, store = self.day, self.store
        day, store = self.day, self.store
        # Monday: register the two labelers.
        for name in ("Lina", "Yara"):
            self.post("/labelers", {"name": name}, "/labelers")
        # The printable roster of the same Monday registration:
        # 2 labelers, both active, no assignments yet, no form.
        status, roster = day.get("/labelers/print")
        self.assertEqual(status, 200)
        self.assertIn("Labelers 2", roster)
        self.assertIn("Active 2", roster)
        self.assertIn("Left 0", roster)
        self.assertIn("Assignments 0", roster)
        self.assertNotIn("<form", roster)
        status, raw_bytes, _ = day.request("GET", "/labelers.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw_bytes.decode("utf-8").strip().splitlines()), 3)

        # A broken first file imports nothing; the corrected file imports.
        broken = json.dumps(
            [{"id": "W01", "data": {"received_date": "2026-12-20"}, "annotations": []}]
        ).encode()
        status, _, location = self.import_file(broken, "week-broken.json")
        self.assertEqual(status, 303)
        if location and "err=" not in location:
            _, report = day.follow(location)
            self.assertIn("0 imported", report)
        self.assertEqual(store.list_batches(), [])

        status, _, location = self.import_file(week_file())
        self.assertEqual(status, 303)
        _, report = day.follow(location)
        self.assertIn("14 records read, 14 imported, 0 rejected", report)
        # The week's import report prints and exports the same counts.
        report_id = store.list_import_reports(1)[0]["id"]
        status, sheet = day.get(f"/import-report/{report_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("14 records read, 14 imported, 0 rejected", sheet)
        self.assertNotIn("<form", sheet)
        status, csv_text = day.get(f"/import-report/{report_id}.csv")
        self.assertEqual(status, 200)
        self.assertIn("week-batch", csv_text)
        batch_id = store.list_batches()[0]["id"]
        items = {i["external_id"]: i for i in store.list_items(batch_id)}
        labelers = {e["name"]: e for e in store.list_labelers()}

        # Assign with the overlap already present chosen explicitly: the
        # two unlabeled tasks get one assignment each, nothing doubles.
        self.post(
            f"/batch/{batch_id}/assign",
            {
                "labeler_id": [
                    str(labelers["Lina"]["id"]),
                    str(labelers["Yara"]["id"]),
                ],
                "overlap_count": "10",
            },
            f"/batch/{batch_id}",
        )
        quality = store.quality(batch_id)
        raw_original = quality["original"]["raw_agreement"]
        kappa_original = quality["original"]["pairwise"][0]["kappa"]
        assert raw_original is not None and kappa_original is not None
        self.assertAlmostEqual(raw_original, 6 / 10, places=9)
        self.assertAlmostEqual(kappa_original, 19 / 59, places=9)

        # Capacity forecast: each labeler has one pending task
        # (W13/W14); declared rates 1/day and 0.5/day from
        # 2026-12-21 finish 2026-12-21 and 2026-12-22.
        forecast = store.capacity_forecast(
            batch_id,
            "2026-12-21",
            {labelers["Lina"]["id"]: "1", labelers["Yara"]["id"]: "0.5"},
        )
        finishes = {r["labeler_name"]: r["finish"] for r in forecast["rows"]}
        self.assertEqual(finishes, {"Lina": "2026-12-21", "Yara": "2026-12-22"})
        self.assertEqual(forecast["finish"], "2026-12-22")
        self.assertEqual(forecast["total_remaining"], 2)

        # Labeler load beside the forecast: Lina and Yara each
        # hold one pending task (W13/W14). Capacities the lead
        # declares, Lina=1 and Yara=2: open 2, capacity 3,
        # headroom 1, Lina 100.00 at capacity, Yara 50.00 room,
        # nobody over.
        load = store.labeler_load("Lina=1\nYara=2")
        load_rows = {r["labeler"]: r for r in load["rows"]}
        self.assertEqual(load["open_total"], 2)
        self.assertEqual(load["capacity_total"], 3)
        self.assertEqual(load["headroom_total"], 1)
        self.assertEqual(load["over_count"], 0)
        self.assertEqual(str(load_rows["Lina"]["utilization_percent"]), "100.00")
        self.assertEqual(load_rows["Lina"]["status"], "at capacity")
        self.assertEqual(str(load_rows["Yara"]["utilization_percent"]), "50.00")
        self.assertEqual(load_rows["Yara"]["status"], "room")
        status, page = day.get("/labeler-load?capacities=Lina%3D1%0AYara%3D2")
        self.assertEqual(status, 200)
        self.assertIn("Labeler load", page)
        self.assertIn("100.00", page)
        # The printable sheet of the same week load: same numbers,
        # no form, and it refuses without declared capacities.
        status, sheet = day.get("/labeler-load/print?capacities=Lina%3D1%0AYara%3D2")
        self.assertEqual(status, 200)
        self.assertIn("100.00", sheet)
        self.assertIn("50.00", sheet)
        self.assertNotIn("<form", sheet)
        status, raw_bytes, _ = day.request("GET", "/labeler-load/print")
        self.assertEqual(status, 400)
        self.assertIn("no default", raw_bytes.decode("utf-8"))

        # Throughput: lead_time 60 on every week annotation except
        # Lina W01 600 and Yara W02 10 (the fixture gained recorded
        # times for the outliers below; the old numbers pinned an
        # untimed file, not a product rule). Lina total 1200 ->
        # 33/hour; Yara total 610 -> 64.9180/hour; medians 60.
        throughput = {
            r["labeler_name"]: r for r in store.labeler_throughput(batch_id)["labelers"]
        }
        for name, total, per_hour in (
            ("Lina", Decimal(1200), Decimal(33)),
            ("Yara", Decimal(610), None),
        ):
            self.assertEqual(
                (
                    throughput[name]["answered"],
                    throughput[name]["timed"],
                    throughput[name]["untimed"],
                ),
                (11, 11, 0),
            )
            self.assertEqual(throughput[name]["total_seconds"], total)
            self.assertEqual(throughput[name]["median_seconds"], Decimal(60))
            # The rate is exact Decimal from the program, never float:
            # 11 tasks x 3600 / total seconds, worked by hand above.
            self.assertIsInstance(throughput[name]["tasks_per_hour"], Decimal)
            if per_hour is None:
                with localcontext() as ctx:
                    ctx.prec = 50
                    per_hour = Decimal(39600) / Decimal(610)
            self.assertEqual(throughput[name]["tasks_per_hour"], per_hour)
        status, throughput_page = day.get(f"/batch/{batch_id}/throughput")
        self.assertEqual(status, 200)
        self.assertIn("33.0000", throughput_page)
        # Printable throughput sheet carries the week numbers
        # (answered 22, timed 22, untimed 0, total 1810 s, Lina
        # 33.0000/hour), no form.
        status, sheet = day.get(f"/batch/{batch_id}/throughput/print")
        self.assertEqual(status, 200)
        self.assertIn("answered 22", sheet)
        self.assertIn("1810.0000", sheet)
        self.assertIn("33.0000", sheet)
        self.assertNotIn("<form", sheet)

        # Lead-time outliers at the lead's factor 3: timed 22
        # (10, 60x20, 600), median 60; slow Lina W01 600, fast
        # Yara W02 10. No factor, no list and no export.
        outliers = store.time_outliers(batch_id, "3")
        self.assertEqual(
            (outliers["answered"], outliers["timed"], outliers["untimed"]),
            (22, 22, 0),
        )
        self.assertEqual(f"{outliers['median_seconds']:.4f}", "60.0000")
        self.assertEqual(
            [
                (r["external_id"], r["labeler_name"], r["direction"])
                for r in outliers["rows"]
            ],
            [("W01", "Lina", "slow"), ("W02", "Yara", "fast")],
        )
        self.assertEqual(f"{outliers['rows'][0]['ratio']:.4f}", "10.0000")
        self.assertEqual(f"{outliers['rows'][1]['ratio']:.4f}", "0.1667")
        status, outliers_page = day.get(f"/batch/{batch_id}/time-outliers?factor=3")
        self.assertEqual(status, 200)
        self.assertIn("W01", outliers_page)
        status, _, _ = day.request("GET", f"/batch/{batch_id}/time-outliers.csv")
        self.assertEqual(status, 400)
        # The printable sheet of the same week outliers: same
        # median and ratios, no form, and it refuses without the
        # lead's factor.
        status, sheet = day.get(f"/batch/{batch_id}/time-outliers/print?factor=3")
        self.assertEqual(status, 200)
        self.assertIn("60.0000", sheet)
        self.assertIn("W01", sheet)
        self.assertIn("10.0000", sheet)
        self.assertIn("W02", sheet)
        self.assertIn("0.1667", sheet)
        self.assertNotIn("<form", sheet)
        status, _, _ = day.request("GET", f"/batch/{batch_id}/time-outliers/print")
        self.assertEqual(status, 400)
        status, capacity_page = day.get(
            f"/batch/{batch_id}/capacity?start=2026-12-21"
            f"&rate_{labelers['Lina']['id']}=1"
            f"&rate_{labelers['Yara']['id']}=0.5"
        )
        self.assertEqual(status, 200)
        self.assertIn("2026-12-22", capacity_page)
        # The printable sheet of the same week forecast: same finish
        # dates, no form, and it refuses without a declared start.
        status, sheet = day.get(
            f"/batch/{batch_id}/capacity/print?start=2026-12-21"
            f"&rate_{labelers['Lina']['id']}=1"
            f"&rate_{labelers['Yara']['id']}=0.5"
        )
        self.assertEqual(status, 200)
        self.assertIn("2026-12-21", sheet)
        self.assertIn("2026-12-22", sheet)
        self.assertIn("Total remaining assigned tasks: 2", sheet)
        self.assertNotIn("<form", sheet)
        status, raw_bytes, _ = day.request("GET", f"/batch/{batch_id}/capacity/print")
        self.assertEqual(status, 400)
        self.assertIn("start date", raw_bytes.decode("utf-8"))

        def assignment(name: str, ext: str) -> LabelerQueueRow:
            return {
                a["external_id"]: a
                for a in store.assignments_for_labeler(labelers[name]["id"])
            }[ext]

        # Gold known-answer tasks mixed in mid-week: G1 expected
        # positive, G2 expected negative. Lina answers both right
        # (2/2), Yara answers positive/positive (1/2). Agreement and
        # every later count in this week stay on the 14 real tasks.
        gold_result = store.import_gold_csv(
            batch_id,
            b"external_id,text,expected_label\n"
            b"G1,week gold one,positive\n"
            b"G2,week gold two,negative\n",
            "QA lead",
        )
        self.assertEqual(gold_result["added"], 2)
        store.assign_gold(
            batch_id,
            [labelers["Lina"]["id"], labelers["Yara"]["id"]],
            "QA lead",
        )
        for name, answers in (
            ("Lina", {"G1": "positive", "G2": "negative"}),
            ("Yara", {"G1": "positive", "G2": "positive"}),
        ):
            for ext, label in answers.items():
                self.post(
                    f"/assignment/{assignment(name, ext)['id']}/submit",
                    {"label": label},
                )
        gold_scores = {g["labeler_name"]: g for g in store.gold_scores(batch_id)}
        self.assertEqual(
            (gold_scores["Lina"]["correct"], gold_scores["Lina"]["answered"]),
            (2, 2),
        )
        self.assertEqual(
            (gold_scores["Yara"]["correct"], gold_scores["Yara"]["answered"]),
            (1, 2),
        )
        # Gold difficulty: G1 (expected positive) answered
        # positive/positive -> 2/2 = 100.0%; G2 (expected negative)
        # answered negative/positive -> 1/2 = 50.0%, the hardest;
        # overall 3/4 = 75.0%.
        difficulty = store.gold_difficulty(batch_id)
        self.assertEqual(
            [row["external_id"] for row in difficulty["rows"]], ["G2", "G1"]
        )
        self.assertEqual(difficulty["rows"][0]["rate"], 0.5)
        self.assertEqual(
            difficulty["rows"][0]["wrong_answers"],
            [{"label": "positive", "count": 1}],
        )
        self.assertEqual(difficulty["rows"][1]["rate"], 1.0)
        self.assertEqual((difficulty["answered"], difficulty["correct"]), (4, 3))
        self.assertAlmostEqual(difficulty["overall_rate"] or 0, 0.75)
        # Gold coverage per label: G1 positive and G2 negative over
        # labels positive/negative/neutral, so neutral is uncovered:
        # covered 2/3, each covered label share 1/2, answered 2
        # each, correct 2 (positive) and 1 (negative).
        coverage = store.gold_coverage(batch_id)
        self.assertEqual(
            [row["label"] for row in coverage["rows"]],
            ["neutral", "positive", "negative"],
        )
        self.assertEqual(coverage["uncovered_labels"], ["neutral"])
        self.assertEqual((coverage["labels_covered"], coverage["labels_total"]), (2, 3))
        self.assertAlmostEqual(coverage["coverage_rate"] or 0, 2 / 3)
        coverage_rows = {row["label"]: row for row in coverage["rows"]}
        self.assertEqual(coverage_rows["neutral"]["active_tasks"], 0)
        self.assertIsNone(coverage_rows["neutral"]["rate"])
        for label, correct in (("positive", 2), ("negative", 1)):
            row = coverage_rows[label]
            self.assertEqual(
                (row["active_tasks"], row["answered"], row["correct"]),
                (1, 2, correct),
            )
            self.assertAlmostEqual(row["share"] or 0, 0.5)
        self.assertEqual((coverage["answered"], coverage["correct"]), (4, 3))
        status, coverage_page = day.get(f"/batch/{batch_id}/gold-coverage")
        self.assertEqual(status, 200)
        self.assertIn("66.7%", coverage_page)
        self.assertIn("neutral", coverage_page)
        # Printable gold coverage for the week: covered 2 of 3,
        # neutral uncovered, 3 correct of 4 answered, no form.
        status, coverage_print = day.get(f"/batch/{batch_id}/gold-coverage/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable gold coverage", coverage_print)
        self.assertIn("2 of 3", coverage_print)
        self.assertIn("Uncovered labels</td><td>neutral</td>", coverage_print)
        self.assertIn("3 correct of 4 answered", coverage_print)
        self.assertNotIn("<form", coverage_print)
        # Printable gold difficulty for the week: G2 hardest at
        # 50.0%, G1 100.0%, overall 3 correct of 4, no form.
        status, difficulty_print = day.get(f"/batch/{batch_id}/gold-difficulty/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable gold difficulty", difficulty_print)
        self.assertIn("3 correct of 4 answered", difficulty_print)
        self.assertIn("50.0%", difficulty_print)
        self.assertNotIn("<form", difficulty_print)
        # Printable gold report for the week: Lina 2/2, Yara 1/2,
        # overall 3/4 = 75.0%, neutral uncovered, no controls; the
        # combined CSV is header + summary + 2 labeler + 2 task +
        # 3 label rows, summary answered 4 / correct 3.
        status, print_page = day.get(f"/batch/{batch_id}/gold-print")
        self.assertEqual(status, 200)
        self.assertIn("<td>Lina</td><td>2</td><td>2</td><td>2/2</td>", print_page)
        self.assertIn("<td>Yara</td><td>2</td><td>2</td><td>1/2</td>", print_page)
        self.assertIn("3 correct of 4 answered", print_page)
        self.assertIn("75.0%", print_page)
        self.assertIn("Uncovered labels</td><td>neutral</td>", print_page)
        self.assertNotIn("<form", print_page)
        status, raw_bytes, _ = day.request("GET", f"/batch/{batch_id}/gold-print.csv")
        self.assertEqual(status, 200)
        print_rows = raw_bytes.decode("utf-8").strip().splitlines()
        self.assertEqual(len(print_rows), 9)
        self.assertIn("summary", print_rows[1])
        self.assertIn(",4,4,3,1,75.0", print_rows[1])
        # Printable gold tasks register for the week: G1 and G2
        # both active, none withdrawn, assigned 4, answered 4,
        # correct 3; CSV header + 2 rows, no form.
        status, register_page = day.get(f"/batch/{batch_id}/gold-tasks/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable gold tasks", register_page)
        self.assertIn("Gold tasks 2", register_page)
        self.assertIn("Active 2", register_page)
        self.assertIn("Withdrawn 0", register_page)
        self.assertIn("G1", register_page)
        self.assertIn("G2", register_page)
        self.assertNotIn("<form", register_page)
        status, raw_bytes, _ = day.request("GET", f"/batch/{batch_id}/gold-tasks.csv")
        self.assertEqual(status, 200)
        register_rows = list(csv.reader(io.StringIO(raw_bytes.decode("utf-8"))))
        self.assertEqual(len(register_rows), 3)
        self.assertEqual(
            {row[0]: row[3:] for row in register_rows[1:]},
            {
                "G1": ["active", "2", "2", "2", "2.00", "2.00", "1.50", "2.00"],
                "G2": ["active", "2", "2", "1", "2.00", "2.00", "1.50", "2.00"],
            },
        )
        # Printable restored gold tasks for the week: no gold task
        # was restored, so the register names 0 and the CSV is
        # header only.
        status, restored_page = day.get(f"/batch/{batch_id}/restored-gold/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable restored gold tasks", restored_page)
        self.assertIn("Restored gold tasks 0", restored_page)
        self.assertNotIn("<form", restored_page)
        status, raw_bytes, _ = day.request(
            "GET", f"/batch/{batch_id}/restored-gold.csv"
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(raw_bytes.decode("utf-8").strip().splitlines()), 1)
        # Printable gold events register for the week: gold was
        # imported once and assigned once, so Gold events 2 and
        # its CSV is header + 2 rows, no form.
        status, events_page = day.get(f"/batch/{batch_id}/gold-events/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable gold events", events_page)
        self.assertIn("Gold events 2", events_page)
        self.assertIn("imported 1", events_page)
        self.assertIn("assigned 1", events_page)
        self.assertNotIn("<form", events_page)
        status, raw_bytes, _ = day.request("GET", f"/batch/{batch_id}/gold-events.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw_bytes.decode("utf-8").strip().splitlines()), 3)
        self.assertIn("gold_imported", raw_bytes.decode("utf-8"))

        # Printable batch summary mid-week: 14 tasks, agreed finals
        # 6 of 14 = 42.9% (singles not accepted yet), 8 with no
        # final, agreement 6/10 = 60.0%; each labeler assigned 12,
        # submitted 11, pending 1 (W13/W14). CSV carries the same.
        status, summary_page = day.get(f"/batch/{batch_id}/summary-print")
        self.assertEqual(status, 200)
        self.assertIn("<td>Tasks</td><td>14</td>", summary_page)
        self.assertIn("<td>Final labels</td><td>6 of 14 (42.9%)</td>", summary_page)
        self.assertIn("agreed 6, adjudicated 0, single-labeled 0", summary_page)
        self.assertIn("<td>Tasks with no final</td><td>8", summary_page)
        self.assertIn("6 agreed of 10 compared (60.0%)", summary_page)
        self.assertIn("<tr><td>Lina</td><td>12</td><td>11</td><td>1</td>", summary_page)
        self.assertIn("<tr><td>Yara</td><td>12</td><td>11</td><td>1</td>", summary_page)
        self.assertNotIn("<form", summary_page)
        status, raw_bytes, _ = day.request(
            "GET", f"/batch/{batch_id}/summary-print.csv"
        )
        self.assertEqual(status, 200)
        summary_rows = list(csv.reader(io.StringIO(raw_bytes.decode("utf-8"))))
        summary_by_name = {row[2]: row for row in summary_rows if row[0] == "summary"}
        self.assertEqual(summary_by_name["tasks"][3], "14")
        self.assertEqual(summary_by_name["final_labels"][3], "6")
        self.assertEqual(summary_by_name["agreement"][3], "6/10")
        self.batch_id, self.items, self.labelers = batch_id, items, labelers
        self.assignment = assignment
