"""The QA lead's day, over HTTP."""

import csv
import io
import json
import pathlib
import unittest
import urllib.parse

from tests.http_helper import HttpDay

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"

ADJUDICATIONS = {
    "5": ("negative", "A week with no reply is a complaint, not a neutral statement."),
    "6": ("negative", "Double charge with no refund is a complaint."),
    "7": ("positive", "Explicit thanks and praise for the employee."),
    "8": ("negative", "A broken export button is a defect report, i.e. negative."),
}


def _loc(location: str | None) -> str:
    if location is None:
        raise AssertionError("expected a redirect Location, got none")
    return location


REWORK_NOTE = (
    "Your neutral label on tasks 5, 6 and 7 missed a complaint or praise. "
    "Re-read each message and choose positive, negative, or neutral again; "
    "do not default to neutral when the message complains or praises."
)


class DayRunTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def import_clean(self) -> str:
        raw = (FIXTURES / "clean/label-studio-export.json").read_bytes()
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "support-messages-december",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "received_date",
                "annotator_map": "11=Sara\n12=Omar",
                "date_order": "unambiguous",
            },
            "batch_file",
            "label-studio-export.json",
            raw,
        )
        self.assertEqual(status, 303)
        self.assertTrue(_loc(location).startswith("/import-report/"), location)
        _, report = self.day.follow(location)
        return report

    def test_the_whole_day(self) -> None:
        day, store = self.day, self.store
        # Step 0/1: fresh screen, import.
        status, home = day.get("/")
        self.assertEqual(status, 200)
        self.assertIn("No batches yet", home)
        report = self.import_clean()
        self.assertIn("12 records read, 12 imported, 0 rejected", report)
        self.assertIn("12 / 12 / 0", report)
        self.assertIn("23 / 22 / 0 / 1", report)
        batch = store.list_batches()[0]
        batch_id = batch["id"]
        items = {i["external_id"]: i for i in store.list_items(batch_id)}
        # Arabic and both date formats survived, read-as shown.
        _, item2 = day.get(f"/item/{items['2']['id']}")
        self.assertIn("التطبيق بيقع كل مرة أفتح الفاتورة", item2)
        self.assertIn("20/12/2026", item2)
        self.assertIn("2026-12-20", item2)
        self.assertIn("DD/MM/YYYY", item2)

        # Step 2: assignment already arrived; filling gaps changes nothing.
        labelers = {entry["name"]: entry for entry in store.list_labelers()}
        sara, omar = labelers["Sara"], labelers["Omar"]
        status, _, location = day.post_form(
            f"/batch/{batch_id}/assign",
            {"labeler_id": [str(sara["id"]), str(omar["id"])], "overlap_count": "10"},
            referer=f"/batch/{batch_id}",
        )
        self.assertEqual(status, 303)
        self.assertIn(
            "0 new assignment(s); overlap 10 task(s) (1, 2, 3, 4, 5, 6, 7, 8, 9, 10)",
            urllib.parse.unquote_plus(_loc(location)),
        )
        _, batch_page = day.get(f"/batch/{batch_id}")
        self.assertIn("Sara", batch_page)

        # Step 3: agreement numbers match the expected values.
        _, agreement = day.get(f"/batch/{batch_id}/disagreements")
        for expected in ("6/10 = 0.6000", "0.4118", "0.4286"):
            self.assertIn(expected, agreement)

        # Step 4a: blank reason refused.
        status, _, location = day.post_form(
            f"/item/{items['5']['id']}/adjudicate",
            {"final_label": "negative", "reason": "", "adjudicator": "QA lead"},
            referer=f"/item/{items['5']['id']}",
        )
        self.assertEqual(status, 303)
        self.assertIn("err=", _loc(location))
        self.assertIsNone(store.item_state(items["5"]["id"])["final"])
        # Step 4b: adjudicate all four with verbatim reasons.
        for external_id, (label, reason) in ADJUDICATIONS.items():
            status, _, location = day.post_form(
                f"/item/{items[external_id]['id']}/adjudicate",
                {"final_label": label, "reason": reason, "adjudicator": "QA lead"},
                referer=f"/item/{items[external_id]['id']}",
            )
            self.assertNotIn("err=", _loc(location))
        quality = store.quality(batch_id)
        self.assertEqual(quality["final_counts"], {"agreed": 6, "adjudicated": 4})
        self.assertEqual(
            quality["per_label_final"], {"positive": 4, "negative": 5, "neutral": 1}
        )

        # Step 5: per-labeler profile.
        _, quality_page = day.get(f"/batch/{batch_id}/quality")
        self.assertIn("9/10 = 0.9000", quality_page)
        self.assertIn("7/10 = 0.7000", quality_page)
        self.assertIn("chose neutral x2 when final was negative", quality_page)

        # Step 6: send Omar's 5, 6, 7 back by judgment (no bar set).
        self.assertIsNone(store.get_batch(batch_id)["quality_bar_percent"])
        omar_assignments = {
            a["external_id"]: a for a in store.assignments_for_labeler(omar["id"])
        }
        for external_id in ("5", "6", "7"):
            status, _, location = day.post_form(
                f"/assignment/{omar_assignments[external_id]['id']}/rework",
                {"reason": REWORK_NOTE, "requested_by": "QA lead"},
                referer=f"/item/{items[external_id]['id']}",
            )
            self.assertNotIn("err=", _loc(location))
        # Originals and reasons still on record; a sent-back task has no
        # final until it returns, so final is None while rework is open.
        state5 = store.item_state(items["5"]["id"])
        self.assertIsNone(state5["final"])
        self.assertEqual(state5["adjudication"]["reason"], ADJUDICATIONS["5"][1])
        # 6b: delivery blocked while rework open.
        status, _, location = day.post_form(
            f"/batch/{batch_id}/deliver",
            {"format": "csv", "created_by": "QA lead"},
            referer=f"/batch/{batch_id}/deliver",
        )
        self.assertIn("err=", _loc(location))
        self.assertIn("rework", urllib.parse.unquote_plus(_loc(location)))
        # 6c: Omar reworks through his queue; he never sees Sara's answer.
        for external_id, label in (
            ("5", "negative"),
            ("6", "negative"),
            ("7", "positive"),
        ):
            assignment_id = omar_assignments[external_id]["id"]
            _, page = day.get(f"/assignment/{assignment_id}")
            self.assertIn("Sent back by QA lead", page)
            self.assertNotIn("Sara:", page)
            status, _, location = day.post_form(
                f"/assignment/{assignment_id}/submit",
                {"label": label},
                referer=f"/assignment/{assignment_id}",
            )
            self.assertNotIn("err=", _loc(location))
        quality = store.quality(batch_id)
        self.assertEqual(quality["open_rework"], [])
        self.assertAlmostEqual(quality["raw_agreement"], 0.9, places=9)
        self.assertAlmostEqual(quality["pairwise"][0]["kappa"], 26 / 31, places=9)
        self.assertAlmostEqual(quality["alpha"], 104 / 123, places=9)
        # Original numbers survive.
        self.assertAlmostEqual(
            quality["original"]["pairwise"][0]["kappa"], 7 / 17, places=9
        )
        self.assertAlmostEqual(quality["original"]["alpha"], 3 / 7, places=9)

        # Step 7: accept singles explicitly, then deliver.
        for external_id in ("11", "12"):
            status, _, location = day.post_form(
                f"/item/{items[external_id]['id']}/accept-single",
                {
                    "accepted_by": "QA lead",
                    "reason": "Single-labeled tail accepted for delivery.",
                },
                referer=f"/item/{items[external_id]['id']}",
            )
            self.assertNotIn("err=", _loc(location))
        quality = store.quality(batch_id)
        self.assertEqual(quality["final_total"], 12)
        self.assertEqual(
            quality["per_label_final"], {"positive": 5, "negative": 6, "neutral": 1}
        )
        self.assertEqual(
            quality["final_counts"],
            {"agreed": 6, "adjudicated": 4, "single-labeled": 2},
        )

        downloads = {}
        for fmt in ("label_studio", "csv", "report"):
            status, _, location = day.post_form(
                f"/batch/{batch_id}/deliver",
                {"format": fmt, "created_by": "QA lead"},
                referer=f"/batch/{batch_id}/deliver",
            )
            self.assertNotIn("err=", _loc(location), fmt)
            delivery = store.list_deliveries(batch_id)[-1]
            status, raw, _ = day.request("GET", f"/delivery/{delivery['id']}/download")
            self.assertEqual(status, 200)
            downloads[fmt] = raw
        tasks = json.loads(downloads["label_studio"].decode("utf-8"))
        self.assertEqual(len(tasks), 12)
        final_labels = {
            t["id"]: t["annotations"][0]["result"][0]["value"]["choices"][0]
            for t in tasks
        }
        self.assertEqual(
            final_labels,
            {
                1: "positive",
                2: "negative",
                3: "neutral",
                4: "positive",
                5: "negative",
                6: "negative",
                7: "positive",
                8: "negative",
                9: "positive",
                10: "negative",
                11: "positive",
                12: "negative",
            },
        )
        rows = list(csv.DictReader(io.StringIO(downloads["csv"].decode("utf-8"))))
        self.assertEqual(len(rows), 12)
        adjudicated_rows = [r for r in rows if r["provenance"] == "adjudicated"]
        self.assertEqual(len(adjudicated_rows), 4)
        for row in adjudicated_rows:
            self.assertEqual(
                row["adjudication_reason"], ADJUDICATIONS[row["task_id"]][1]
            )
        self.assertEqual(
            len([r for r in rows if r["provenance"] == "single-labeled"]), 2
        )
        report_text = downloads["report"].decode("utf-8")
        for expected in (
            "support-messages-december",
            "Tasks imported: 12",
            "Tasks delivered: 12",
            "Tasks excluded: 0",
            "6/10 = 0.6000",
            "0.4118",
            "0.4286",
            "9/10 = 0.9000",
            "0.8387",
            "0.8455",
            "10/10 = 1.0000",
        ):
            self.assertIn(expected, report_text)
        for _, reason in ADJUDICATIONS.values():
            self.assertIn(reason, report_text)

        # 7d: exporting twice gives identical batch files, and the
        # second identical delivery says already done instead of
        # creating a duplicate row.
        delivery_ids = {d["format"]: d["id"] for d in store.list_deliveries(batch_id)}
        for fmt in ("label_studio", "csv"):
            day.post_form(
                f"/batch/{batch_id}/deliver",
                {"format": fmt, "created_by": "QA lead"},
                referer=f"/batch/{batch_id}/deliver",
            )
            delivery = [
                d for d in store.list_deliveries(batch_id) if d["format"] == fmt
            ][-1]
            _, raw, _ = day.request("GET", f"/delivery/{delivery['id']}/download")
            self.assertEqual(raw, downloads[fmt], fmt)
            self.assertEqual(delivery["id"], delivery_ids[fmt])


if __name__ == "__main__":
    unittest.main()
