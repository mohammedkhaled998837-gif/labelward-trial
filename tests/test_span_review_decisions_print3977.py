"""Printable span review decisions register and CSV.

Hand-calculated first: batch A task 1 (differing span sets) is
assigned open to "=Mona <3977>" and task 4 open to Karim3977. The
task 1 entry is corrected to done by Mona3977, actor
"=Lead <3977>", reason "=boundary <3977> checked"; the task 4 entry
is withdrawn by Dana3977 and restored by Lina3977; batch B's task 1
entry is withdrawn by Sara3977. The register is Decisions 4 =
corrected 1 + withdrawn 2 + restored 1, newest first, each row
naming the batch, the task and reviewer as recorded now, the old
and new values, the reason, and who decided. Empty is Decisions 0
named, CSV header only. Markup is escaped and CSV formula cells are
escaped.
"""

import csv
import io
import json
import unittest
from typing import TypedDict

from tests.http_helper import HttpDay


class SpanValue(TypedDict):
    labels: list[str]
    start: int
    end: int
    text: str


class ResultEntry(TypedDict):
    type: str
    value: SpanValue


class AnnotationRecord(TypedDict):
    completed_by_name: str
    result: list[ResultEntry]


class TaskRecord(TypedDict):
    id: int
    data: dict[str, str]
    annotations: list[AnnotationRecord]


def span(label: str, start: int, end: int) -> ResultEntry:
    return {
        "type": "labels",
        "value": {"labels": [label], "start": start, "end": end, "text": "x"},
    }


def ann(name: str, spans: list[ResultEntry]) -> AnnotationRecord:
    return {"completed_by_name": name, "result": spans}


TASKS: list[TaskRecord] = [
    {
        "id": 1,
        "data": {"text": "0123456789abcdefghij"},
        "annotations": [
            ann("Sara", [span("positive", 0, 5), span("negative", 10, 15)]),
            ann("Omar", [span("positive", 0, 5), span("negative", 12, 17)]),
        ],
    },
    {
        "id": 4,
        "data": {"text": "0123456789"},
        "annotations": [
            ann("Sara", [span("positive", 0, 4)]),
            ann("Omar", [span("negative", 0, 4)]),
        ],
    },
]


class SpanReviewDecisionsPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def batch(
        self, name: str, tasks: list[TaskRecord] | None = None
    ) -> tuple[int, dict[str, int]]:
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": name,
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "",
                "date_field": "received_date",
                "annotator_map": "",
                "date_order": "unambiguous",
            },
            "batch_file",
            "spans.json",
            json.dumps(tasks or TASKS).encode(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        batches = [b for b in self.store.list_batches() if b["name"] == name]
        self.assertEqual(len(batches), 1)
        batch_id = batches[0]["id"]
        items = {r["external_id"]: r["id"] for r in self.store.list_items(batch_id)}
        return batch_id, items

    def test_register_counts_newest_first_and_csv(self) -> None:
        store, day = self.store, self.day
        status, sheet = day.get("/span-review/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable span review decisions", sheet)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No span review decision has been recorded", sheet)
        self.assertNotIn("<form", sheet)
        self.assertNotIn("<input", sheet)
        status, raw = day.get("/span-review/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.strip().splitlines()), 1)

        batch_a, items_a = self.batch("span-a3977")
        first = store.add_span_review_item(
            batch_a,
            items_a["1"],
            "=Mona <3977>",
            "2027-02-01",
            "check negative boundary",
            "open",
            "QA lead",
        )
        second = store.add_span_review_item(
            batch_a,
            items_a["4"],
            "Karim3977",
            "2027-02-01",
            "check label",
            "open",
            "QA lead",
        )
        store.correct_span_review_item(
            batch_a,
            first,
            items_a["1"],
            "Mona3977",
            "2027-02-01",
            "check negative boundary",
            "done",
            "=boundary <3977> checked",
            "=Lead <3977>",
            done_date="2027-02-03",
            done_by="Mona3977",
            done_note="boundary stands",
        )
        store.withdraw_span_review_item(batch_a, second, "assigned twice", "Dana3977")
        store.restore_span_review_item(batch_a, second, "still needed", "Lina3977")
        tasks_b = json.loads(json.dumps(TASKS))
        tasks_b[0]["annotations"][1]["result"][1]["value"]["end"] = 16
        batch_b, items_b = self.batch("span-b3977", tasks_b)
        third = store.add_span_review_item(
            batch_b,
            items_b["1"],
            "Omar3977",
            "2027-02-02",
            "check negative boundary",
            "open",
            "QA lead",
        )
        store.withdraw_span_review_item(batch_b, third, "batch paused", "Sara3977")

        status, sheet = day.get("/span-review/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 4", sheet)
        self.assertIn("Corrected 1", sheet)
        self.assertIn("Withdrawn 2", sheet)
        self.assertIn("Restored 1", sheet)
        self.assertIn("span-a3977", sheet)
        self.assertIn("span-b3977", sheet)
        self.assertIn("=boundary &lt;3977&gt; checked", sheet)
        self.assertIn("=Lead &lt;3977&gt;", sheet)
        self.assertNotIn("<3977>", sheet)
        self.assertNotIn("<form", sheet)
        order = [sheet.index(name) for name in ("Sara3977", "Lina3977", "Dana3977")]
        self.assertEqual(order, sorted(order))

        status, raw = day.get("/span-review/decisions.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(
            rows[0],
            [
                "action",
                "batch",
                "task",
                "reviewer",
                "old_value",
                "new_value",
                "reason",
                "by",
                "when",
                "median_span_review_decisions_per_batch",
                "median_all_span_review_decisions_per_actor",
            ],
        )
        self.assertEqual(len(rows), 5)
        # Batch A recorded 3 decisions, batch B 1; sorted 1/3, the
        # median is (1 + 3) / 2 = 2.00 on every row.
        self.assertEqual([r[-2] for r in rows[1:]], ["2.00"] * 4)
        # Four named actors, one decision each: actor median 1.00.
        self.assertEqual([r[-1] for r in rows[1:]], ["1.00"] * 4)
        self.assertEqual(
            [r[0] for r in rows[1:]],
            ["withdrawn", "restored", "withdrawn", "corrected"],
        )
        self.assertEqual(rows[4][1], "span-a3977")
        self.assertEqual(rows[4][2], "1")
        self.assertEqual(rows[4][3], "Mona3977")
        self.assertTrue(rows[4][4].endswith("open"), rows[4][4])
        self.assertTrue(rows[4][5].endswith("done"), rows[4][5])
        self.assertEqual(rows[4][6], "'=boundary <3977> checked")
        self.assertEqual(rows[4][7], "'=Lead <3977>")

        status, page = day.get(f"/batch/{batch_a}/span-review")
        self.assertEqual(status, 200)
        self.assertIn("/span-review/decisions/print", page)
        self.assertIn("/span-review/decisions.csv", page)


if __name__ == "__main__":
    unittest.main()
