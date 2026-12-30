"""Part 3 of the whole week, run in order by test_week1630."""

import csv
import io
import json
import urllib.parse
from decimal import Decimal

from tests.week1630_fixture import WeekBase


class WeekPart3(WeekBase):
    def week_part_3(self) -> None:
        day, store = self.day, self.store
        batch_id, statement_id = self.batch_id, self.statement_id
        statement = store.get_wage_statement(statement_id)
        assert statement is not None
        self.assertEqual(statement["total_hours"], "38.5")
        self.assertEqual(statement["total_pay"], "1740.00")
        status, raw_bytes, _ = day.request("GET", f"/wages/{statement_id}.csv")
        self.assertEqual(status, 200)
        wage_rows = list(csv.reader(io.StringIO(raw_bytes.decode("utf-8"))))
        self.assertIn(["Lina", "20", "50", "EGP", "1000.00", "45"], wage_rows)
        self.assertIn(["Yara", "18.5", "40", "EGP", "740.00", "45"], wage_rows)
        self.assertIn(["Total", "38.5", "", "EGP", "1740.00", "45"], wage_rows)
        # The printable statement carries the same lines and total
        # with no editing form on the page.
        status, print_page = day.get(f"/wages/{statement_id}/print")
        self.assertEqual(status, 200)
        for text in ("Lina", "1000.00", "Yara", "740.00", "38.5", "1740.00"):
            self.assertIn(text, print_page)
        self.assertNotIn("<form", print_page)
        # The printable statements list carries the same statement:
        # 1 active, EGP totals 38.5 hours and 1740.00, no form, and
        # the list CSV has the header plus that one row.
        status, list_print = day.get("/wages/print")
        self.assertEqual(status, 200)
        for text in ("Statements 1", "Active 1", "Cancelled 0", "1740.00"):
            self.assertIn(text, list_print)
        self.assertNotIn("<form", list_print)
        status, raw_bytes, _ = day.request("GET", "/wages.csv")
        self.assertEqual(status, 200)
        wage_list_lines = raw_bytes.decode("utf-8").strip().splitlines()
        self.assertEqual(len(wage_list_lines), 3)
        self.assertIn("Total", wage_list_lines[2])
        self.assertIn("1740.00", wage_list_lines[2])
        # The week's statement was created once, so its decisions
        # register carries that one creation, CSV header + 1.
        status, decisions = day.get("/wages/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable wage statement decisions", decisions)
        self.assertIn("Decisions 1", decisions)
        self.assertNotIn("<form", decisions)
        status, decisions_csv = day.get("/wages/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(decisions_csv.strip().splitlines()), 1 + 1)
        # Lina's and Yara's entries were added once each, so the
        # entry decisions register carries those two additions,
        # CSV header + 2.
        status, entry_decisions = day.get("/wages/entry-decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable wage entry decisions", entry_decisions)
        self.assertIn("Decisions 2", entry_decisions)
        self.assertNotIn("<form", entry_decisions)
        status, entry_csv = day.get("/wages/entry-decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(entry_csv.strip().splitlines()), 1 + 2)
        # Payout batch from the statement: snapshot 1000.00 + 740.00
        # = 1740.00; paying Lina is 1000/1740 = 57.47%, remaining
        # 740.00 (hand-calculated).
        self.post(
            f"/wages/{statement_id}/payout",
            {
                "reference": "PAY-week",
                "method": "bank transfer",
                "created_by": "QA lead",
            },
            "/wages",
        )
        payout = store.list_payout_batches(statement_id)[0]
        self.assertEqual(payout["total"], "1740.00")
        lina_line = next(
            line for line in payout["lines"] if line["labeler_name"] == "Lina"
        )
        self.post(
            f"/payout/{payout['id']}/lines/{lina_line['id']}/paid",
            {
                "paid_on": "2026-12-28",
                "paid_by": "QA lead",
                "payment_reference": "TXN-week",
            },
            "/payout",
        )
        payout = store.get_payout_batch(payout["id"])
        assert payout is not None
        self.assertEqual(payout["paid_total"], "1000.00")
        self.assertEqual(payout["remaining"], "740.00")
        self.assertEqual(payout["paid_percent"], "57.47")
        # The printable payout sheet carries the same week numbers.
        status, printed = day.get(f"/payout/{payout['id']}/print")
        self.assertEqual(status, 200)
        self.assertIn("PAY-week", printed)
        self.assertIn("57.47%", printed)
        self.assertIn("1740.00", printed)
        self.assertNotIn("<form", printed)
        # The printable payout batches list carries the same week
        # batch: 1 standing, paid 1000.00, remaining 740.00, and
        # its CSV is the header plus that one row.
        status, list_print = day.get(f"/wages/{statement_id}/payouts/print")
        self.assertEqual(status, 200)
        for text in ("Batches 1", "Standing 1", "Cancelled 0", "740.00"):
            self.assertIn(text, list_print)
        self.assertNotIn("<form", list_print)
        status, raw_bytes, _ = day.request("GET", f"/wages/{statement_id}/payouts.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw_bytes.decode("utf-8").strip().splitlines()), 2)
        # Cost per final task: the week's wage statement (1740.00
        # EGP) selected for this batch over its 13 finals:
        # 1740/13 = 133.846153... -> 133.8462 EGP, Decimal half-up.
        cost = store.cost_per_task(batch_id, [statement_id])
        self.assertEqual(cost["final_total"], 13)
        self.assertEqual(str(cost["total_pay"]), "1740.00")
        self.assertEqual(str(cost["cost_per_final_task"]), "133.8462")
        status, page = day.get(
            f"/batch/{batch_id}/cost-per-task?statement={statement_id}"
        )
        self.assertEqual(status, 200)
        self.assertIn("133.8462", page)
        status, raw_bytes, _ = day.request(
            "GET", f"/batch/{batch_id}/cost-per-task.csv?statement={statement_id}"
        )
        self.assertEqual(status, 200)
        self.assertIn("133.8462", raw_bytes.decode())
        # The printable cost sheet carries the same week numbers.
        status, printed = day.get(
            f"/batch/{batch_id}/cost-per-task/print?statement={statement_id}"
        )
        self.assertEqual(status, 200)
        self.assertIn("133.8462", printed)
        self.assertIn("1740.00", printed)
        self.assertIn("13 final task", printed)
        self.assertNotIn("<form", printed)
        # A late timesheet correction after the cost sheet: Yara
        # 18.5 h -> 19 h at 40 moves her pay 740.00 -> 760.00
        # (+20.00, hand-calculated); the printable correction
        # history carries it and its CSV is header plus that row.
        statement = store.get_wage_statement(statement_id)
        assert statement is not None
        yara_entry = next(
            e["id"] for e in statement["entries"] if e["labeler_name"] == "Yara"
        )
        self.post(
            f"/wages/{statement_id}/entries/{yara_entry}/correct",
            {
                "hours": "19",
                "hourly_rate": "40",
                "reason": "Late timesheet",
                "actor": "QA lead",
            },
            f"/wages/{statement_id}",
        )
        status, corrections = day.get(f"/wages/{statement_id}/corrections/print")
        self.assertEqual(status, 200)
        for text in ("Corrections 1", "740.00", "760.00", "+20.00"):
            self.assertIn(text, corrections)
        self.assertNotIn("<form", corrections)
        status, raw_bytes, _ = day.request(
            "GET", f"/wages/{statement_id}/corrections.csv"
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(raw_bytes.decode().strip().splitlines()), 2)
        self.assertIn("20.00", raw_bytes.decode())
        # End of week: final distribution 5/7/1 of 13 against the
        # leader's targets 40/50/10: expected 5.2/6.5/1.3, deltas
        # -0.2/+0.5/-0.3; shares 38.4615/53.8462/7.6923%.
        balance = store.label_balance(batch_id, "positive=40\nnegative=50\nneutral=10")
        balance_rows = {row["label"]: row for row in balance["rows"]}
        self.assertEqual(balance["final_total"], 13)
        self.assertEqual(str(balance_rows["positive"]["expected_count"]), "5.2")
        self.assertEqual(str(balance_rows["negative"]["delta_count"]), "0.5")
        self.assertEqual(str(balance_rows["neutral"]["delta_count"]), "-0.3")
        status, page = day.get(f"/batch/{batch_id}/balance")
        self.assertEqual(status, 200)
        self.assertIn("38.4615%", page)
        # The same week balance prints: total 13, positive share
        # 38.4615%, expected 5.2000, no form; no targets, no print.
        balance_query = urllib.parse.urlencode(
            {"targets": "positive=40\nnegative=50\nneutral=10"}
        )
        status, sheet = day.get(f"/batch/{batch_id}/balance/print?{balance_query}")
        self.assertEqual(status, 200)
        self.assertIn("total 13", sheet)
        self.assertIn("38.4615%", sheet)
        self.assertIn("expected 5.2000", sheet)
        self.assertNotIn("<form", sheet)
        status, raw_bytes, _ = day.request("GET", f"/batch/{batch_id}/balance/print")
        self.assertEqual(status, 400)
        self.assertIn("no target", raw_bytes.decode())
        # Dataset split of the 13 finals at declared 60/20/20,
        # seed 11, not stratified: 7.8/2.6/2.6 largest-remainder
        # gives train 8, validation 3, test 2.
        split = store.dataset_split(batch_id, "60", "20", "20", "11", "no")
        self.assertEqual(split["population"], 13)
        self.assertEqual(split["counts"], {"train": 8, "validation": 3, "test": 2})
        status, split_page = day.get(
            f"/batch/{batch_id}/split"
            "?train=60&validation=20&test=20&seed=11&stratified=no"
        )
        self.assertEqual(status, 200)
        self.assertIn("train 8", split_page)
        # The same split prints, hand-calculated: 8/13 = 61.54%
        # against declared 60 (+1.54 points), 3/13 = 23.08%
        # against declared 20 (+3.08 points), 2/13 = 15.38%
        # against declared 20 (-4.62 points), no form on the sheet.
        status, split_sheet = day.get(
            f"/batch/{batch_id}/split/print"
            "?train=60&validation=20&test=20&seed=11&stratified=no"
        )
        self.assertEqual(status, 200)
        self.assertIn("train 8 (61.54%, +1.54 points from declared)", split_sheet)
        self.assertIn(
            "validation 3 (23.08%, +3.08 points from declared)",
            split_sheet,
        )
        self.assertIn("test 2 (15.38%, -4.62 points from declared)", split_sheet)
        self.assertNotIn("<form", split_sheet)
        # Pair matrix at week's end: the one pair, current answers.
        # W10 redone agreed, so compared 10, agreed 5; margins
        # Lina 5/4/1, Yara 3/6/1 (pos/neg/neu), pe = 40/100,
        # kappa = (0.5-0.4)/0.6 = 1/6.
        matrix = store.pair_matrix(batch_id)
        pair_rows = {
            (row["labeler_a"], row["labeler_b"]): row for row in matrix["pairs"]
        }
        week_pair = pair_rows[("Lina", "Yara")]
        self.assertEqual((week_pair["compared"], week_pair["agreed"]), (10, 5))
        week_kappa = week_pair["kappa"]
        assert week_kappa is not None
        self.assertAlmostEqual(week_kappa, 1 / 6, places=9)
        status, page = day.get(f"/batch/{batch_id}/pairs")
        self.assertEqual(status, 200)
        self.assertIn("0.1667", page)
        # Printable kappa sheet at week's end: same pair, no form.
        status, sheet = day.get(f"/batch/{batch_id}/pairs/print")
        self.assertEqual(status, 200)
        self.assertIn("Cohen's kappa", sheet)
        self.assertIn("0.1667", sheet)
        self.assertIn("5/10", sheet)
        self.assertNotIn("<form", sheet)
        # Drift against next week's batch (finals positive 2,
        # negative 1, neutral 1 of 4 = 50/25/25%): share changes
        # +11.5385/-28.8462/+17.3077 points, total variation
        # distance half of 57.6924 = 28.8462 points.
        next_tasks = [
            {
                "id": f"N{no}",
                "data": {"text": f"next message {no}"},
                "annotations": [
                    {
                        "id": 9000 + no * 10 + who,
                        "result": [
                            {
                                "id": f"rn{no}-{who}",
                                "from_name": "sentiment",
                                "to_name": "text",
                                "type": "choices",
                                "value": {"choices": [label]},
                            }
                        ],
                        "was_cancelled": False,
                        "completed_by": who,
                    }
                    for who in (11, 12)
                ],
                "predictions": [],
            }
            for no, label in enumerate(
                ["positive", "positive", "negative", "neutral"], start=1
            )
        ]
        status, _, location = day.post_multipart(
            "/import",
            {
                "batch_name": "week-next",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Lina\n12=Yara",
                "date_order": "unambiguous",
            },
            "batch_file",
            "week-next.json",
            json.dumps(next_tasks).encode(),
        )
        self.assertEqual(status, 303, location)
        next_id = max(batch["id"] for batch in store.list_batches())
        drift = store.label_drift(batch_id, str(next_id))
        drift_rows = {row["label"]: row for row in drift["rows"]}
        self.assertEqual(drift["total_a"], 13)
        self.assertEqual(drift["total_b"], 4)
        self.assertEqual(
            f"{drift_rows['positive']['delta_percent_points']:.4f}", "11.5385"
        )
        self.assertEqual(
            f"{drift_rows['negative']['delta_percent_points']:.4f}", "-28.8462"
        )
        self.assertEqual(
            f"{drift_rows['neutral']['delta_percent_points']:.4f}", "17.3077"
        )
        distance = drift["total_variation_distance_percent_points"]
        assert distance is not None
        self.assertEqual(f"{distance:.4f}", "28.8462")
        status, page = day.get(f"/batch/{batch_id}/drift?other={next_id}")
        self.assertEqual(status, 200)
        self.assertIn("28.8462", page)
        # Printable drift sheet carries the week comparison
        # (distance 28.8462, positive +11.5385), no form, and it
        # refuses without a chosen other batch.
        status, sheet = day.get(f"/batch/{batch_id}/drift/print?other={next_id}")
        self.assertEqual(status, 200)
        self.assertIn("28.8462", sheet)
        self.assertIn("+11.5385", sheet)
        self.assertNotIn("<form", sheet)
        status, raw_bytes, _ = day.request("GET", f"/batch/{batch_id}/drift/print")
        self.assertEqual(status, 400)
        self.assertIn("no default", raw_bytes.decode("utf-8"))
        # Revision timeline at week's end: 14 real tasks (gold
        # never enters), 6 tasks carry an adjudication record
        # (5 finals adjudicated; one was later agreed on redo),
        # 2 accepted-single records (3 single-labeled finals), the
        # W13 final correction, 1 excluded. W09 carries Yara's
        # mid-week change: positive original, negative current.
        revisions = store.answer_revisions(batch_id)
        self.assertEqual(revisions["tasks"], 14)
        self.assertEqual(revisions["adjudicated_tasks"], 6)
        self.assertEqual(revisions["accepted_singles"], 2)
        self.assertEqual(revisions["final_corrections"], 1)
        self.assertEqual(revisions["excluded_tasks"], 1)
        self.assertGreaterEqual(revisions["revised_tasks"], 1)
        w09 = next(t for t in revisions["rows"] if t["external_id"] == "W09")
        yara_w09 = [
            (e["label"], e["standing"])
            for e in w09["events"]
            if e["kind"] == "answer" and e["actor"] == "Yara"
        ]
        self.assertEqual(yara_w09, [("positive", "original"), ("negative", "current")])
        status, page = day.get(f"/batch/{batch_id}/revisions")
        self.assertEqual(status, 200)
        self.assertIn("W09", page)
        # Printable revisions sheet carries the week timeline:
        # 14 tasks, W09 original positive then current negative,
        # no form.
        status, sheet = day.get(f"/batch/{batch_id}/revisions/print")
        self.assertEqual(status, 200)
        self.assertIn("14 task(s)", sheet)
        self.assertIn("W09", sheet)
        self.assertIn("original", sheet)
        self.assertIn("current", sheet)
        self.assertNotIn("<form", sheet)
        # Error-cause trend at week's end: adjudicated W05-W09,
        # original answers wrong on W05 (Lina), W06 (Yara), W07
        # (Yara), W08 (Lina); W09 originals both matched the final.
        # The corrected W13 final (positive -> neutral) is recorded
        # as an adjudication too, so its original answer is a fifth
        # error. No cause was recorded, so all 5 are uncategorised
        # in the ISO week the adjudications were recorded.
        trend = store.error_cause_trend(batch_id)
        self.assertEqual(trend["total_errors"], 5)
        self.assertEqual(trend["uncategorised"], 5)
        self.assertEqual(trend["not_dated"], 0)
        self.assertEqual(len(trend["weeks"]), 1)
        self.assertEqual(trend["weeks"][0]["total"], 5)
        # Hand share: 5 uncategorised of the week's 5 errors is
        # 5/5 = 100.00%.
        self.assertEqual(
            trend["weeks"][0]["causes"],
            [
                {
                    "cause": "uncategorised",
                    "count": 5,
                    "week_share_percent": Decimal("100.00"),
                }
            ],
        )
        status, page = day.get(f"/batch/{batch_id}/error-trend")
        self.assertEqual(status, 200)
        self.assertIn("uncategorised", page)
        self.assertIn(f"/batch/{batch_id}/error-trend/print", page)
        status, trend_print = day.get(f"/batch/{batch_id}/error-trend/print")
        self.assertEqual(status, 200)
        self.assertIn("5 adjudicated errors in 1 weeks", trend_print)
        self.assertIn("uncategorised", trend_print)
        self.assertNotIn("<form", trend_print)
        # Uncertainty queue at week's end: the week file's model
        # predictions W01 0.42, W02 0.55, W03 0.90; at the lead's
        # 0.60 threshold the queue is W01, W02 (scored 3, below 2,
        # at-or-above 1, no prediction 11 of 14). Predictions never
        # entered agreement or delivery above.
        queue = store.uncertainty_queue(batch_id, "0.60")
        self.assertEqual([row["external_id"] for row in queue["rows"]], ["W01", "W02"])
        self.assertEqual(queue["scored"], 3)
        self.assertEqual(queue["below"], 2)
        self.assertEqual(queue["at_or_above"], 1)
        self.assertEqual(queue["no_prediction"], 11)
        status, page = day.get(f"/batch/{batch_id}/uncertainty?threshold=0.60")
        self.assertEqual(status, 200)
        self.assertIn("W01", page)
