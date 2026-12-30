"""Golden pins for the rework/span queue family (sheet 4351).

Captured from main e0570a6 before the shared-orchestration refactor:
every refusal message byte-exact (entry labels included, which no
older test pinned), history old/new values, decision-event shape
(item vs task key), report dicts and CSV text populated (Arabic,
markup, formula-looking names, done + withdrawn rows) and empty.
Check order is pinned where two refusals could fire: eligibility
before recorded-by, withdrawn before correction reason, withdraw
reason before already-withdrawn.
"""

import json
import unittest
from decimal import Decimal

from labelward.import_csv import parse_csv
from labelward.store_common import StoreError
from tests.http_helper import HttpDay
from tests.test_span_review3220 import TASKS

LABELS = ["positive", "negative"]


class ReworkGoldenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\nt-3,three\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "rework-batch", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 3)
        self.items = {
            row["external_id"]: row["id"] for row in self.store.list_items(batch_id)
        }
        answers = {
            "t-1": ("positive", "negative"),
            "t-2": ("negative", "positive"),
            "t-3": ("positive", "positive"),
        }
        for external, (sara_label, omar_label) in answers.items():
            for labeler, label in (
                (sara["id"], sara_label),
                (omar["id"], omar_label),
            ):
                assignment = self.store.db.execute(
                    "SELECT id FROM assignments WHERE item_id = ? AND labeler_id = ?",
                    (self.items[external], labeler),
                ).fetchone()
                self.store.submit(int(assignment["id"]), [{"label": label}])
        for external, final in (("t-1", "positive"), ("t-2", "negative")):
            self.store.adjudicate(
                self.items[external], [{"label": final}], "lead decision", "QA lead"
            )

    def tearDown(self) -> None:
        self.day.close()

    def refused(self, message: str, call: object) -> None:
        assert callable(call)
        with self.assertRaises(StoreError) as caught:
            call()
        self.assertEqual(str(caught.exception), message)

    def test_rework_golden(self) -> None:
        store, batch_id, items = self.store, self.batch_id, self.items
        empty = store.rework_queue(batch_id)
        self.assertEqual(empty["rows"], [])
        self.assertIsNone(empty["percent_done"])
        self.assertEqual(empty["open_by_assignee"], {})
        self.assertEqual(
            store.rework_queue_csv(batch_id),
            "external_id,final_label,assignee,assigned_date,note,state,"
            "done_date,done_by,done_note,withdrawn,standing,open,done,"
            "percent_done,median_days_to_finish\n",
        )
        self.refused(
            "batch 999999 not found; nothing was changed",
            lambda: store.rework_queue(999999),
        )
        self.refused(
            "only an adjudicated disagreement can enter the rework "
            "queue; this task is not one, nothing was saved",
            lambda: store.add_rework_queue_item(
                batch_id, items["t-3"], "Omar", "2027-01-15", "redo", "open", ""
            ),
        )
        self.refused(
            "recorded by is blank; nothing was saved",
            lambda: store.add_rework_queue_item(
                batch_id, items["t-1"], "Omar", "2027-01-15", "redo", "open", "  "
            ),
        )
        first = store.add_rework_queue_item(
            batch_id,
            items["t-1"],
            "سارة",
            "2027-01-15",
            "<b>أعد</b> التصنيف",
            "open",
            "QA lead",
        )
        self.refused(
            "this task is already in the rework queue for 'سارة'; nothing was saved",
            lambda: store.add_rework_queue_item(
                batch_id, items["t-1"], "سارة", "2027-01-15", "again", "open", "QA"
            ),
        )
        second = store.add_rework_queue_item(
            batch_id,
            items["t-2"],
            "Omar",
            "2027-01-15",
            "redo t-2",
            "done",
            "QA lead",
            done_date="2027-01-16",
            done_by="Omar",
            done_note="done it",
        )
        third = store.add_rework_queue_item(
            batch_id, items["t-1"], "=Omar", "2027-01-15", "=راجع", "open", "QA lead"
        )
        self.refused(
            "a correction needs a reason and who made it; nothing was changed",
            lambda: store.correct_rework_queue_item(
                batch_id,
                first,
                items["t-1"],
                "ليلى",
                "2027-01-15",
                "<b>أعد</b> التصنيف",
                "open",
                "",
                "QA lead",
            ),
        )
        self.refused(
            "this needs a reason and who did it; nothing was changed",
            lambda: store.withdraw_rework_queue_item(batch_id, second, "", "QA"),
        )
        store.withdraw_rework_queue_item(batch_id, second, "not needed", "QA lead")
        self.refused(
            "this needs a reason and who did it; nothing was changed",
            lambda: store.withdraw_rework_queue_item(batch_id, second, "", "QA"),
        )
        self.refused(
            "this rework queue entry is already withdrawn; nothing was changed",
            lambda: store.withdraw_rework_queue_item(
                batch_id, second, "again", "QA lead"
            ),
        )
        self.refused(
            "this rework queue entry is withdrawn; restore it before "
            "correcting; nothing was changed",
            lambda: store.correct_rework_queue_item(
                batch_id,
                second,
                items["t-2"],
                "Omar",
                "2027-01-15",
                "redo t-2",
                "open",
                "",
                "",
            ),
        )
        store.restore_rework_queue_item(batch_id, second, "needed after all", "QA lead")
        self.refused(
            "this rework queue entry is not withdrawn; nothing was changed",
            lambda: store.restore_rework_queue_item(
                batch_id, second, "again", "QA lead"
            ),
        )
        store.correct_rework_queue_item(
            batch_id,
            first,
            items["t-1"],
            "ليلى",
            "2027-01-15",
            "<b>أعد</b> التصنيف",
            "open",
            "reassigned",
            "QA lead",
        )
        store.withdraw_rework_queue_item(batch_id, third, "duplicate work", "QA lead")

        events = [
            {k: v for k, v in event.items() if k != "created_at"}
            for event in store.list_rework_queue_decision_events()
        ]
        self.assertEqual(
            events,
            [
                {
                    "batch_name": "rework-batch",
                    "item": "t-1",
                    "assignee": "=Omar",
                    "old_value": "standing",
                    "new_value": "withdrawn",
                    "reason": "duplicate work",
                    "actor": "QA lead",
                },
                {
                    "batch_name": "rework-batch",
                    "item": "t-1",
                    "assignee": "ليلى",
                    "old_value": f"{items['t-1']} / سارة / open",
                    "new_value": f"{items['t-1']} / ليلى / open",
                    "reason": "reassigned",
                    "actor": "QA lead",
                },
                {
                    "batch_name": "rework-batch",
                    "item": "t-2",
                    "assignee": "Omar",
                    "old_value": "withdrawn",
                    "new_value": "standing",
                    "reason": "needed after all",
                    "actor": "QA lead",
                },
                {
                    "batch_name": "rework-batch",
                    "item": "t-2",
                    "assignee": "Omar",
                    "old_value": "standing",
                    "new_value": "withdrawn",
                    "reason": "not needed",
                    "actor": "QA lead",
                },
            ],
        )
        report = store.rework_queue(batch_id)
        self.assertEqual(
            report["candidates"],
            [
                {
                    "item_id": items["t-1"],
                    "external_id": "t-1",
                    "final_label": "positive",
                    "answers": "Omar: negative; Sara: positive",
                },
                {
                    "item_id": items["t-2"],
                    "external_id": "t-2",
                    "final_label": "negative",
                    "answers": "Omar: positive; Sara: negative",
                },
            ],
        )
        self.assertEqual(
            (
                report["standing"],
                report["open"],
                report["done"],
                report["withdrawn"],
                report["percent_done"],
                report["median_days_to_finish"],
                report["open_by_assignee"],
                report["open_items"],
            ),
            (2, 1, 1, 1, Decimal("50.00"), Decimal("1.0"), {"ليلى": 1}, ["t-1"]),
        )
        self.assertEqual(
            store.rework_queue_csv(batch_id),
            "external_id,final_label,assignee,assigned_date,note,state,"
            "done_date,done_by,done_note,withdrawn,standing,open,done,"
            "percent_done,median_days_to_finish\n"
            "t-1,positive,ليلى,2027-01-15,<b>أعد</b> التصنيف,open,,,,no,"
            "2,1,1,50.00,1.0\n"
            "t-2,negative,Omar,2027-01-15,redo t-2,done,2027-01-16,Omar,"
            "done it,no,2,1,1,50.00,1.0\n"
            "t-1,positive,'=Omar,2027-01-15,'=راجع,open,,,,yes,2,1,1,50.00,1.0\n",
        )


class SpanGoldenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "span-review",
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
            json.dumps(TASKS).encode(),
        )
        self.assertEqual(status, 303, location)
        self.batch_id = self.store.list_batches()[0]["id"]
        self.items = {
            r["external_id"]: r["id"] for r in self.store.list_items(self.batch_id)
        }

    def tearDown(self) -> None:
        self.day.close()

    def refused(self, message: str, call: object) -> None:
        assert callable(call)
        with self.assertRaises(StoreError) as caught:
            call()
        self.assertEqual(str(caught.exception), message)

    def test_span_golden(self) -> None:
        store, batch_id, items = self.store, self.batch_id, self.items
        empty = store.span_review(batch_id)
        self.assertEqual(empty["rows"], [])
        self.assertIsNone(empty["percent_done"])
        self.assertEqual(empty["open_by_reviewer"], {})
        self.assertEqual(
            store.span_review_csv(batch_id),
            "external_id,answers,reviewer,assigned_date,note,state,"
            "done_date,done_by,done_note,withdrawn,standing,open,done,"
            "percent_done,median_days_to_finish\n",
        )
        self.refused(
            "batch 999999 not found; nothing was changed",
            lambda: store.span_review(999999),
        )
        self.refused(
            "only a task whose span sets differ can enter the span "
            "review queue; this task is not one, nothing was saved",
            lambda: store.add_span_review_item(
                batch_id, items["2"], "Mona", "2027-01-10", "check", "open", ""
            ),
        )
        self.refused(
            "recorded by is blank; nothing was saved",
            lambda: store.add_span_review_item(
                batch_id, items["1"], "Mona", "2027-01-10", "check", "open", " "
            ),
        )
        first = store.add_span_review_item(
            batch_id,
            items["1"],
            "منى",
            "2027-01-10",
            "<i>حدود</i> المقطع",
            "open",
            "QA lead",
        )
        self.refused(
            "this task is already in the span review queue for 'منى'; "
            "nothing was saved",
            lambda: store.add_span_review_item(
                batch_id, items["1"], "منى", "2027-01-10", "again", "open", "QA"
            ),
        )
        second = store.add_span_review_item(
            batch_id,
            items["4"],
            "Lina",
            "2027-01-10",
            "check t4",
            "done",
            "QA lead",
            done_date="2027-01-11",
            done_by="Lina",
            done_note="checked",
        )
        third = store.add_span_review_item(
            batch_id, items["1"], "=Omar", "2027-01-10", "=راجع", "open", "QA lead"
        )
        self.refused(
            "a correction needs a reason and who made it; nothing was changed",
            lambda: store.correct_span_review_item(
                batch_id,
                first,
                items["1"],
                "ليلى",
                "2027-01-10",
                "<i>حدود</i> المقطع",
                "open",
                "",
                "QA lead",
            ),
        )
        self.refused(
            "this needs a reason and who did it; nothing was changed",
            lambda: store.withdraw_span_review_item(batch_id, second, "", "QA"),
        )
        store.withdraw_span_review_item(batch_id, second, "not needed", "QA lead")
        self.refused(
            "this needs a reason and who did it; nothing was changed",
            lambda: store.withdraw_span_review_item(batch_id, second, "", "QA"),
        )
        self.refused(
            "this span review entry is already withdrawn; nothing was changed",
            lambda: store.withdraw_span_review_item(
                batch_id, second, "again", "QA lead"
            ),
        )
        self.refused(
            "this span review entry is withdrawn; restore it before "
            "correcting; nothing was changed",
            lambda: store.correct_span_review_item(
                batch_id,
                second,
                items["4"],
                "Lina",
                "2027-01-10",
                "check t4",
                "open",
                "",
                "",
            ),
        )
        store.restore_span_review_item(batch_id, second, "needed after all", "QA lead")
        self.refused(
            "this span review entry is not withdrawn; nothing was changed",
            lambda: store.restore_span_review_item(
                batch_id, second, "again", "QA lead"
            ),
        )
        store.correct_span_review_item(
            batch_id,
            first,
            items["1"],
            "ليلى",
            "2027-01-10",
            "<i>حدود</i> المقطع",
            "open",
            "reassigned",
            "QA lead",
        )
        store.withdraw_span_review_item(batch_id, third, "duplicate work", "QA lead")

        events = [
            {k: v for k, v in event.items() if k != "created_at"}
            for event in store.list_span_review_decision_events()
        ]
        self.assertEqual(
            events,
            [
                {
                    "batch_name": "span-review",
                    "task": "1",
                    "reviewer": "=Omar",
                    "old_value": "standing",
                    "new_value": "withdrawn",
                    "reason": "duplicate work",
                    "actor": "QA lead",
                },
                {
                    "batch_name": "span-review",
                    "task": "1",
                    "reviewer": "ليلى",
                    "old_value": f"{items['1']} / منى / open",
                    "new_value": f"{items['1']} / ليلى / open",
                    "reason": "reassigned",
                    "actor": "QA lead",
                },
                {
                    "batch_name": "span-review",
                    "task": "4",
                    "reviewer": "Lina",
                    "old_value": "withdrawn",
                    "new_value": "standing",
                    "reason": "needed after all",
                    "actor": "QA lead",
                },
                {
                    "batch_name": "span-review",
                    "task": "4",
                    "reviewer": "Lina",
                    "old_value": "standing",
                    "new_value": "withdrawn",
                    "reason": "not needed",
                    "actor": "QA lead",
                },
            ],
        )
        report = store.span_review(batch_id)
        self.assertEqual(
            report["candidates"],
            [
                {
                    "item_id": items["1"],
                    "external_id": "1",
                    "answers": "Omar: negative[12,17], positive[0,5]; "
                    "Sara: negative[10,15], positive[0,5]",
                },
                {
                    "item_id": items["4"],
                    "external_id": "4",
                    "answers": "Omar: negative[0,4]; Sara: positive[0,4]",
                },
            ],
        )
        self.assertEqual(
            (
                report["standing"],
                report["open"],
                report["done"],
                report["withdrawn"],
                report["percent_done"],
                report["open_by_reviewer"],
                report["open_items"],
            ),
            (2, 1, 1, 1, Decimal("50.00"), {"ليلى": 1}, ["1"]),
        )
        answers1 = (
            '"Omar: negative[12,17], positive[0,5]; '
            'Sara: negative[10,15], positive[0,5]"'
        )
        self.assertEqual(
            store.span_review_csv(batch_id),
            "external_id,answers,reviewer,assigned_date,note,state,"
            "done_date,done_by,done_note,withdrawn,standing,open,done,"
            "percent_done,median_days_to_finish\n"
            f"1,{answers1},ليلى,2027-01-10,<i>حدود</i> المقطع,open,,,,no,"
            "2,1,1,50.00,1.0\n"
            '4,"Omar: negative[0,4]; Sara: positive[0,4]",Lina,2027-01-10,'
            "check t4,done,2027-01-11,Lina,checked,no,2,1,1,50.00,1.0\n"
            f"1,{answers1},'=Omar,2027-01-10,'=راجع,open,,,,yes,2,1,1,50.00,1.0\n",
        )


if __name__ == "__main__":
    unittest.main()
