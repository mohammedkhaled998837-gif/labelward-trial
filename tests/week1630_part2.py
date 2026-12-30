"""Part 2 of the whole week, run in order by test_week1630."""

import csv
import io

from labelward.store_batches_assign import LabelerQueueRow
from tests.week1630_fixture import WeekBase


class WeekPart2(WeekBase):
    def week_part_2(self) -> None:
        day, store = self.day, self.store
        batch_id, items, labelers = self.batch_id, self.items, self.labelers
        assignment = self.assignment
        # IoU disagreement review is for detection batches; this
        # classification week batch is refused by name, and the
        # screen asks for a threshold instead of inventing one.
        status, review_page = day.get(f"/batch/{batch_id}/iou-review")
        self.assertEqual(status, 200)
        self.assertIn("threshold", review_page.lower())
        status, review_page = day.get(f"/batch/{batch_id}/iou-review?iou=0.5")
        self.assertEqual(status, 200)
        self.assertIn("detection", review_page)
        status, _ = day.get(f"/batch/{batch_id}/iou-review.csv?iou=0.5")
        self.assertEqual(status, 400)
        status, print_page = day.get(f"/batch/{batch_id}/iou-review/print?iou=0.5")
        self.assertEqual(status, 400)
        self.assertIn("detection", print_page)
        status, _ = day.get(f"/batch/{batch_id}/iou-review/print")
        self.assertEqual(status, 400)
        # Box agreement print is likewise for detection batches:
        # this classification week batch is refused by name, and
        # print without a threshold refuses instead of inventing one.
        status, print_page = day.get(f"/batch/{batch_id}/boxes/print?iou=0.5")
        self.assertEqual(status, 400)
        self.assertIn("detection", print_page)
        status, _ = day.get(f"/batch/{batch_id}/boxes/print")
        self.assertEqual(status, 400)
        # Printable labeler report for the week: Lina's page and CSV
        # read her queue, with no controls on the printed page.
        lina_id = labelers["Lina"]["id"]
        status, labeler_print = day.get(f"/labeler/{lina_id}/print")
        self.assertEqual(status, 200)
        self.assertIn("Labeler report: Lina", labeler_print)
        self.assertNotIn("<form", labeler_print)
        status, raw_bytes, _ = day.request("GET", f"/labeler/{lina_id}/print.csv")
        self.assertEqual(status, 200)
        self.assertIn(b"summary,Lina", raw_bytes)
        quality = store.quality(batch_id)
        self.assertEqual(quality["items_total"], 14)
        raw_original = quality["original"]["raw_agreement"]
        assert raw_original is not None
        self.assertAlmostEqual(raw_original, 6 / 10, places=9)

        # Change: Yara corrects W09. Cancel: Yara withdraws W10.
        self.post(
            f"/assignment/{assignment('Yara', 'W09')['id']}/submit",
            {"label": "negative"},
        )
        self.post(
            f"/assignment/{assignment('Yara', 'W10')['id']}/withdraw",
            {"actor": "Yara"},
        )
        quality = store.quality(batch_id)
        raw_current = quality["raw_agreement"]
        kappa_current = quality["pairwise"][0]["kappa"]
        raw_original = quality["original"]["raw_agreement"]
        assert raw_current is not None and kappa_current is not None
        assert raw_original is not None
        self.assertAlmostEqual(raw_current, 4 / 9, places=9)
        self.assertAlmostEqual(kappa_current, 0.1, places=9)
        # Originals survive the change and the cancellation.
        self.assertAlmostEqual(raw_original, 6 / 10, places=9)

        # Triage the queue before adjudicating: W05-W09 block
        # delivery (5); W10 is single after the withdrawal. By label
        # pair: W08, then W05/W06/W09, then W07.
        _, triage_page = day.get(f"/batch/{batch_id}/triage")
        self.assertIn("5 disagreement(s) blocking delivery", triage_page)
        self.assertNotIn("checked", triage_page)
        triage = store.disagreement_triage(batch_id, "label")
        self.assertEqual(triage["blocking_count"], 5)
        self.assertEqual(
            [row["external_id"] for row in triage["rows"]],
            ["W08", "W05", "W06", "W09", "W07"],
        )
        status, triage_raw, _ = day.request(
            "GET", f"/batch/{batch_id}/triage.csv?order=label"
        )
        self.assertEqual(status, 200)
        triage_rows = list(csv.DictReader(io.StringIO(triage_raw.decode())))
        self.assertEqual(
            [row["external_id"] for row in triage_rows],
            ["W08", "W05", "W06", "W09", "W07"],
        )
        self.assertEqual({row["criterion"] for row in triage_rows}, {"label"})
        # Printable triage sheet: same queue and order, no form.
        status, triage_print = day.get(f"/batch/{batch_id}/triage/print?order=label")
        self.assertEqual(status, 200)
        self.assertIn("5 disagreement(s) blocking delivery", triage_print)
        self.assertLess(triage_print.index("W08"), triage_print.index("W07"))
        self.assertNotIn("<form", triage_print)

        # Duplicate check before adjudicating: no threshold, no list;
        # at 0.5 every pair of the 14 week texts matches (91 pairs).
        _, dup_page = day.get(f"/batch/{batch_id}/duplicates")
        self.assertIn("no default", dup_page)
        self.assertNotIn("pair(s) at or above", dup_page)
        dup = store.duplicate_tasks(batch_id, 0.5)
        self.assertEqual(len(dup["pairs"]), 91)
        self.assertEqual(dup["tasks_involved"], 14)
        self.assertEqual(dup["not_compared"], [])
        status, dup_raw, _ = day.request(
            "GET", f"/batch/{batch_id}/duplicates.csv?similarity=0.5"
        )
        self.assertEqual(status, 200)
        dup_rows = list(csv.DictReader(io.StringIO(dup_raw.decode())))
        self.assertEqual(len(dup_rows), 91)
        self.assertEqual({row["similarity"] for row in dup_rows}, {"0.5000"})
        # Printable duplicate sheet carries the week pairs (91 at
        # 0.5000), no form, and refuses without a chosen threshold.
        status, dup_sheet = day.get(
            f"/batch/{batch_id}/duplicates/print?similarity=0.5"
        )
        self.assertEqual(status, 200)
        self.assertIn("91 pair(s)", dup_sheet)
        self.assertIn("0.5000", dup_sheet)
        self.assertNotIn("<form", dup_sheet)
        status, raw_bytes, _ = day.request("GET", f"/batch/{batch_id}/duplicates/print")
        self.assertEqual(status, 400)
        self.assertIn("no default", raw_bytes.decode("utf-8"))

        # Printable agreement sheet: original 6/10 = 0.6000 and the
        # original disagreement list (W05 among them), no form.
        status, agree_sheet = day.get(f"/batch/{batch_id}/disagreements/print")
        self.assertEqual(status, 200)
        self.assertIn("6/10 = 0.6000", agree_sheet)
        self.assertIn("W05", agree_sheet)
        self.assertNotIn("<form", agree_sheet)
        # Printable per-labeler quality: at this point the agreed
        # finals are W01-W04, so Lina and Yara each match 4/4.
        status, quality_sheet = day.get(f"/batch/{batch_id}/quality/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable per-labeler quality", quality_sheet)
        self.assertIn("Lina", quality_sheet)
        self.assertIn("Yara", quality_sheet)
        self.assertIn("4/4 = 1.0000", quality_sheet)
        self.assertNotIn("<form", quality_sheet)
        status, quality_raw, _ = day.request("GET", f"/batch/{batch_id}/quality.csv")
        self.assertEqual(status, 200)
        quality_rows = list(csv.DictReader(io.StringIO(quality_raw.decode())))
        self.assertEqual({row["labeler"] for row in quality_rows}, {"Lina", "Yara"})
        self.assertEqual({row["match_rate"] for row in quality_rows}, {"1.0000"})
        # Printable agreement sheet carries the week numbers: original
        # 6/10, current 4/9, disagreement list, no form; CSV one row
        # per original disagreement with the summary on every row.
        status, agree_sheet = day.get(f"/batch/{batch_id}/disagreements/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable agreement", agree_sheet)
        self.assertIn("6/10 = 0.6000", agree_sheet)
        self.assertIn("4/9", agree_sheet)
        self.assertNotIn("<form", agree_sheet)
        status, agree_raw, _ = day.request(
            "GET", f"/batch/{batch_id}/disagreements.csv"
        )
        self.assertEqual(status, 200)
        agree_rows = list(csv.DictReader(io.StringIO(agree_raw.decode())))
        self.assertEqual({row["raw_agreed"] for row in agree_rows}, {"6"})
        self.assertEqual({row["raw_compared"] for row in agree_rows}, {"10"})

        # Adjudicate three disagreements, accept the two singles, then a
        # partial delivery explicitly excluding the other five.
        for ext, label in (
            ("W05", "negative"),
            ("W06", "negative"),
            ("W07", "positive"),
        ):
            self.post(
                f"/item/{items[ext]['id']}/adjudicate",
                {
                    "final_label": label,
                    "reason": "Week review.",
                    "adjudicator": "QA lead",
                },
                f"/item/{items[ext]['id']}",
            )
        for ext in ("W11", "W12"):
            self.post(
                f"/item/{items[ext]['id']}/accept-single",
                {"accepted_by": "QA lead", "reason": "Single accepted."},
                f"/item/{items[ext]['id']}",
            )
        partial = self.deliver(batch_id, exclude=True)
        self.assertEqual(
            (partial["delivered_count"], partial["excluded_count"]), (9, 5)
        )
        status, partial_raw, _ = day.request(
            "GET", f"/delivery/{partial['id']}/download"
        )
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(partial_raw.decode())))
        self.assertEqual(len(rows), 9)

        # Confusion matrices against the 9 current finals.
        confusion = {
            r["labeler_name"]: r for r in store.confusion_matrices(batch_id)["labelers"]
        }
        lina = confusion["Lina"]
        self.assertEqual((lina["compared"], lina["correct"]), (8, 7))
        self.assertEqual(lina["matrix"]["positive"]["positive"], 4)
        self.assertEqual(lina["matrix"]["negative"]["positive"], 1)
        lper = {p["label"]: p for p in lina["per_label"]}
        self.assertAlmostEqual(lper["positive"]["precision"], 0.8)
        self.assertAlmostEqual(lper["negative"]["recall"], 0.75)
        self.assertIsNone(lper["neutral"]["precision"])
        self.assertIsNone(lper["neutral"]["recall"])
        yara = confusion["Yara"]
        self.assertEqual((yara["compared"], yara["correct"]), (8, 6))
        yper = {p["label"]: p for p in yara["per_label"]}
        self.assertAlmostEqual(yper["positive"]["precision"], 2 / 3)
        self.assertAlmostEqual(yper["negative"]["recall"], 0.8)
        self.assertEqual(yper["neutral"]["precision"], 0.0)
        self.assertIsNone(yper["neutral"]["recall"])
        status, confusion_page = day.get(f"/batch/{batch_id}/confusion")
        self.assertEqual(status, 200)
        self.assertIn("undefined", confusion_page)
        self.assertIn(f"/batch/{batch_id}/confusion/print", confusion_page)
        status, confusion_print = day.get(f"/batch/{batch_id}/confusion/print")
        self.assertEqual(status, 200)
        self.assertIn("Lina", confusion_print)
        self.assertIn("accuracy 0.8750", confusion_print)
        self.assertIn("undefined", confusion_print)
        self.assertNotIn("<form", confusion_print)

        # Finish the week: adjudicate W08/W09, redo withdrawn W10,
        # whoever was assigned W13 labels it and it is accepted, and
        # W14 is excluded by decision.
        for ext, label in (("W08", "negative"), ("W09", "positive")):
            self.post(
                f"/item/{items[ext]['id']}/adjudicate",
                {
                    "final_label": label,
                    "reason": "Week review.",
                    "adjudicator": "QA lead",
                },
                f"/item/{items[ext]['id']}",
            )
        # The withdrawn W10 label returns to Yara's queue; she redoes it,
        # so W10 ends agreed, not single.
        self.post(
            f"/assignment/{assignment('Yara', 'W10')['id']}/submit",
            {"label": "negative"},
        )
        w13: LabelerQueueRow | None = None
        for name in ("Lina", "Yara"):
            for a in store.assignments_for_labeler(labelers[name]["id"]):
                if a["external_id"] == "W13" and a["status"] == "pending":
                    w13 = a
        assert w13 is not None, "W13 assignment must be pending for someone"
        self.post(f"/assignment/{w13['id']}/submit", {"label": "positive"})
        self.post(
            f"/item/{items['W13']['id']}/accept-single",
            {"accepted_by": "QA lead", "reason": "Single accepted."},
            f"/item/{items['W13']['id']}",
        )
        self.post(
            f"/item/{items['W14']['id']}/exclude",
            {
                "reason": "Duplicate of W13, decided in week review.",
                "excluded_by": "QA lead",
            },
            f"/item/{items['W14']['id']}",
        )

        quality = store.quality(batch_id)
        self.assertEqual(quality["final_total"], 13)
        self.assertEqual(
            quality["per_label_final"], {"positive": 6, "negative": 7, "neutral": 0}
        )
        self.assertEqual(
            quality["final_counts"],
            {"agreed": 5, "adjudicated": 5, "single-labeled": 3},
        )
        final = self.deliver(batch_id)
        self.assertEqual((final["delivered_count"], final["excluded_count"]), (13, 1))
        self.assertEqual(final["delivered_count"] + final["excluded_count"], 14)

        # Correct one delivered final; counts move by exactly one and
        # the partial delivery file stays frozen byte for byte.
        self.post(
            f"/item/{items['W13']['id']}/correct-final",
            {
                "final_label": "neutral",
                "new_fact": "Sender clarified it was a question.",
                "reason": "Week review correction.",
                "corrected_by": "QA lead",
            },
            f"/item/{items['W13']['id']}",
        )
        quality = store.quality(batch_id)
        self.assertEqual(quality["final_total"], 13)
        self.assertEqual(
            quality["per_label_final"],
            {"positive": 5, "negative": 7, "neutral": 1},
        )
        status, again, _ = day.request("GET", f"/delivery/{partial['id']}/download")
        self.assertEqual(status, 200)
        self.assertEqual(again, partial_raw)

        # End of week: draw a review sample of the 13 finals with a
        # declared size and seed, review all four, one is an error.
        self.post(
            f"/batch/{batch_id}/review-sample",
            {
                "size": "4",
                "seed": "3",
                "confidence": "95",
                "drawn_by": "QA lead",
            },
            f"/batch/{batch_id}/review-sample",
        )
        sample = store.list_review_samples(batch_id)[-1]
        self.assertEqual(sample["population"], 13)
        full_sample = store.get_review_sample(sample["id"])
        assert full_sample is not None
        for index, row in enumerate(full_sample["items"]):
            self.post(
                f"/batch/{batch_id}/review-sample/{sample['id']}/verdict",
                {
                    "item_id": str(row["item_id"]),
                    "verdict": "error" if index == 0 else "correct",
                    "reviewer": "QA lead",
                    "note": "",
                },
                f"/batch/{batch_id}/review-sample",
            )
        _, sample_page = day.get(f"/batch/{batch_id}/review-sample")
        self.assertIn("1/4 = 0.2500", sample_page)
        self.assertIn("0.0456", sample_page)
        self.assertIn("0.6994", sample_page)
        status, sample_csv, _ = day.request(
            "GET", f"/batch/{batch_id}/review-sample/{sample['id']}.csv"
        )
        self.assertEqual(status, 200)
        self.assertIn("0.2500", sample_csv.decode())
        # The same sample as a printed audit sheet: same rate and
        # interval, declared seed, no editing controls.
        status, sample_print = day.get(
            f"/batch/{batch_id}/review-sample/{sample['id']}/print"
        )
        self.assertEqual(status, 200)
        self.assertIn("1/4 = 0.2500", sample_print)
        self.assertIn("0.0456", sample_print)
        self.assertIn("0.6994", sample_print)
        self.assertIn("seed 3", sample_print)
        self.assertNotIn("<form", sample_print)
        # The batch's sample list prints and exports the same rows:
        # one active sample, 4 reviewed, 1 error, no form.
        status, samples_print = day.get(f"/batch/{batch_id}/review-sample/print")
        self.assertEqual(status, 200)
        self.assertIn("Samples 1", samples_print)
        self.assertIn("Active 1", samples_print)
        self.assertIn("Reviewed on active samples 4", samples_print)
        self.assertIn("Errors on active samples 1", samples_print)
        self.assertIn("1/4 = 0.2500", samples_print)
        self.assertNotIn("<form", samples_print)
        status, samples_csv, _ = day.request(
            "GET", f"/batch/{batch_id}/review-sample.csv"
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(samples_csv.decode().strip().splitlines()), 2)
        self.assertIn("0.2500", samples_csv.decode())
        # No verdict was cleared in the week, so the cleared
        # verdicts register prints 0 named empty, CSV header only.
        status, cleared_print = day.get(f"/batch/{batch_id}/cleared-verdicts/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable cleared review verdicts", cleared_print)
        self.assertIn("Cleared verdicts 0", cleared_print)
        self.assertNotIn("<form", cleared_print)
        status, cleared_csv = day.get(f"/batch/{batch_id}/cleared-verdicts.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(cleared_csv.strip().splitlines()), 1)
        # The week's four verdicts (1 error, 3 correct, all by QA
        # lead) are on the review verdicts register, CSV header + 4.
        status, verdicts_print = day.get(f"/batch/{batch_id}/review-verdicts/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable review verdicts", verdicts_print)
        self.assertIn("Review verdicts 4", verdicts_print)
        self.assertIn(f"sample {sample['id']}: error", verdicts_print)
        self.assertNotIn("<form", verdicts_print)
        status, verdicts_csv = day.get(f"/batch/{batch_id}/review-verdicts.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(verdicts_csv.strip().splitlines()), 1 + 4)
        # End of the week: hours and pay from the leader's own rates.
        # Lina 20 h x 50 = 1000.00; Yara 18.5 h x 40 = 740.00;
        # total 38.5 hours, 1740.00 EGP (currency and 2 places are
        # the leader's declared choices, nothing preselected).
        self.post(
            "/wages",
            {
                "period_start": "2026-12-21",
                "period_end": "2026-12-27",
                "currency": "EGP",
                "decimal_places": "2",
                "created_by": "QA lead",
            },
            "/wages",
        )
        statement_id = store.list_wage_statements()[0]["id"]
        for name, hours, rate in (("Lina", "20", "50"), ("Yara", "18.5", "40")):
            self.post(
                f"/wages/{statement_id}/entries",
                {
                    "labeler_id": str(labelers[name]["id"]),
                    "hours": hours,
                    "hourly_rate": rate,
                    "recorded_by": "QA lead",
                },
                f"/wages/{statement_id}",
            )
        self.statement_id = statement_id
