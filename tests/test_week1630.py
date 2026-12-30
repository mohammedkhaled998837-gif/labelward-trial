"""One batch's whole week, hand-calculated first, over HTTP.

Expected values, worked out before looking at any program output:
14 tasks. W01-W10 double-labeled, W11/W12 single, W13/W14 unlabeled.
Original agreement 6/10; margins Lina 5/4/1, Yara 4/5/1 (pos/neg/neu),
pe = 41/100, kappa = 19/59.
Change Yara W09 positive->negative and withdraw Yara W10: compared 9,
agreement 4/9; margins Lina 5/3/1, Yara 3/5/1, pe = 31/81, kappa = 0.1.
Partial delivery: 9 delivered + 5 explicitly excluded = 14.
Finished: 13 delivered + 1 excluded = 14; positive 6, negative 7;
agreed 5, adjudicated 5, single-labeled 3.
Gold G1/G2 mid-week: Lina 2/2, Yara 1/2; agreement and delivery
counts stay on the 14 real tasks.
Capacity forecast after assignment: Lina and Yara each have 1
pending task (W13/W14); leader rates Lina 1/day, Yara 0.5/day,
start 2026-12-21 -> Lina finishes 2026-12-21, Yara 2026-12-22,
batch finish 2026-12-22.
Correcting delivered W13 positive->neutral: positive 5, negative 7,
neutral 1, total still 13, earlier delivery files frozen.
Review sample at week's end: population 13 finals, size 4, seed 3,
95% confidence; 1 error in 4 reviewed = 0.2500, Wilson interval
[0.0456, 0.6994].
Triage after the change/cancel: blocking disagreements W05-W09 = 5;
Duplicate check: every week text is "week message Wnn", so each
pair shares 2 of 4 distinct words = 0.5; at threshold 0.5 there
are C(14,2) = 91 pairs over 14 tasks, gold never enters.
by label pair W08 (negative/neutral), W05/W06/W09
(negative/positive, by id), W07 (neutral/positive).
Throughput after assignment: every week annotation carries
lead_time 60 except Lina W01 600 and Yara W02 10. Lina and Yara
each answered 11 current tasks (10 double + 1 single), timed 11;
Lina total 1200, median 60, 33 tasks/hour; Yara total 610,
median 60, 64.9180 tasks/hour.
Lead-time outliers at factor 3: timed 22 (10, 60x20, 600),
median 60; slow Lina W01 600 (ratio 10.0000), fast Yara W02 10
(ratio 0.1667).
Confusion at partial delivery (9 finals W01-W07,W11,W12):
Lina compared 8 correct 7, matrix pos[4,0,0] neg[1,3,0]
neutral[0,0,0], precision pos 0.8 neg 1 neutral undefined,
recall pos 1 neg 0.75 neutral undefined. Yara compared 8
correct 6, matrix pos[2,0,1] neg[1,4,0] neutral[0,0,0],
precision pos 2/3 neg 1 neutral 0, recall pos 2/3 neg 0.8
neutral undefined.
"""

import csv
import io
import json
import tempfile
import unittest
import urllib.parse
from collections.abc import Mapping
from decimal import Decimal
from typing import TypedDict

from labelward.store_batches_assign import LabelerQueueRow
from labelward.store_delivery_types import DeliveryRow
from tests.http_helper import FieldValue, HttpDay


class ChoiceValue(TypedDict):
    choices: list[str]


class ResultEntry(TypedDict):
    id: str
    from_name: str
    to_name: str
    type: str
    value: ChoiceValue


class AnnotationRecord(TypedDict):
    id: int
    result: list[ResultEntry]
    was_cancelled: bool
    completed_by: int
    lead_time: float


class TaskData(TypedDict):
    text: str
    received_date: str


class PredictionRecord(TypedDict, total=False):
    model_version: str
    score: float
    result: list[ResultEntry]


class TaskRecord(TypedDict):
    id: str
    data: TaskData
    annotations: list[AnnotationRecord]
    predictions: list[PredictionRecord]


DOUBLE = {
    "W01": ("positive", "positive"),
    "W02": ("positive", "positive"),
    "W03": ("negative", "negative"),
    "W04": ("negative", "negative"),
    "W05": ("positive", "negative"),
    "W06": ("negative", "positive"),
    "W07": ("positive", "neutral"),
    "W08": ("neutral", "negative"),
    "W09": ("positive", "positive"),
    "W10": ("negative", "negative"),
}
SINGLE = {"W11": (11, "positive"), "W12": (12, "negative")}


def annotation(task_no: int, labeler: int, label: str) -> AnnotationRecord:
    return {
        "id": task_no * 100 + labeler,
        "result": [
            {
                "id": f"r{task_no}-{labeler}",
                "from_name": "sentiment",
                "to_name": "text",
                "type": "choices",
                "value": {"choices": [label]},
            }
        ],
        "was_cancelled": False,
        "completed_by": labeler,
        # Recorded seconds: 60 everywhere except Lina (11) on W01
        # at 600 and Yara (12) on W02 at 10, the week's outliers.
        "lead_time": 600.0
        if (task_no, labeler) == (1, 11)
        else 10.0
        if (task_no, labeler) == (2, 12)
        else 60.0,
    }


def week_file() -> bytes:
    tasks: list[TaskRecord] = []
    for no in range(1, 15):
        ext = f"W{no:02d}"
        annotations: list[AnnotationRecord] = []
        if ext in DOUBLE:
            annotations = [
                annotation(no, 11, DOUBLE[ext][0]),
                annotation(no, 12, DOUBLE[ext][1]),
            ]
        elif ext in SINGLE:
            annotations = [annotation(no, *SINGLE[ext])]
        week_predictions: dict[str, list[PredictionRecord]] = {
            "W01": [
                {
                    "model_version": "week-model",
                    "score": 0.42,
                    "result": [
                        {
                            "id": "p1",
                            "from_name": "sentiment",
                            "to_name": "text",
                            "type": "choices",
                            "value": {"choices": ["positive"]},
                        }
                    ],
                }
            ],
            "W02": [
                {
                    "model_version": "week-model",
                    "score": 0.55,
                    "result": [
                        {
                            "id": "p2",
                            "from_name": "sentiment",
                            "to_name": "text",
                            "type": "choices",
                            "value": {"choices": ["negative"]},
                        }
                    ],
                }
            ],
            "W03": [
                {
                    "model_version": "week-model",
                    "score": 0.90,
                    "result": [
                        {
                            "id": "p3",
                            "from_name": "sentiment",
                            "to_name": "text",
                            "type": "choices",
                            "value": {"choices": ["positive"]},
                        }
                    ],
                }
            ],
        }
        tasks.append(
            {
                "id": ext,
                "data": {"text": f"week message {ext}", "received_date": "2026-12-20"},
                "annotations": annotations,
                "predictions": week_predictions.get(ext, []),
            }
        )
    return json.dumps(tasks).encode()


class WeekTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def post(
        self, path: str, fields: Mapping[str, FieldValue], referer: str | None = None
    ) -> str | None:
        status, _, location = self.day.post_form(path, fields, referer=referer)
        self.assertEqual(status, 303, path)
        self.assertNotIn("err=", location or "", path)
        return location

    def import_file(
        self, raw: bytes, filename: str = "week.json"
    ) -> tuple[int, str, str | None]:
        result: tuple[int, str, str | None] = self.day.post_multipart(
            "/import",
            {
                "batch_name": "week-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative\nneutral",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "received_date",
                "annotator_map": "11=Lina\n12=Yara",
                "date_order": "unambiguous",
            },
            "batch_file",
            filename,
            raw,
        )
        return result

    def deliver(self, batch_id: int, exclude: bool = False) -> DeliveryRow:
        fields: dict[str, str] = {"format": "csv", "created_by": "QA lead"}
        if exclude:
            fields["exclude_unfinished"] = "1"
        self.post(f"/batch/{batch_id}/deliver", fields, f"/batch/{batch_id}/deliver")
        return self.store.list_deliveries(batch_id)[-1]

    def test_the_whole_week(self) -> None:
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
            ("Lina", 1200.0, 33.0),
            ("Yara", 610.0, 39600 / 610),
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
            self.assertEqual(throughput[name]["median_seconds"], 60.0)
            self.assertAlmostEqual(
                throughput[name]["tasks_per_hour"] or 0.0, per_hour, places=9
            )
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


if __name__ == "__main__":
    unittest.main()
