"""Gold tasks never get a final or an exclusion.

Worked example: real R1 agreed positive, R2 disagreed.
Gold G1 expected positive (Sara positive, Omar negative),
G2 expected negative (both negative). Scores Sara 2/2, Omar 1/2.
Adjudicating G1 or excluding G2 by direct POST must be refused
by name: a known-answer task has no final to set and is never
in delivery, so there is nothing to exclude. Scores, agreement
(compared 2) and delivery (2 finals, 0 excluded) stay as counted.
"""

import json
import unittest

from tests.http_helper import HttpDay


def task(ext: str, a: str, b: str) -> dict[str, object]:
    def ann(who: int, label: str) -> dict[str, object]:
        return {
            "id": who,
            "result": [
                {
                    "id": f"r{ext}{who}",
                    "from_name": "sentiment",
                    "to_name": "text",
                    "type": "choices",
                    "value": {"choices": [label]},
                }
            ],
            "was_cancelled": False,
            "completed_by": who,
        }

    return {
        "id": ext,
        "data": {"text": f"real {ext}"},
        "annotations": [ann(11, a), ann(12, b)],
        "predictions": [],
    }


class GoldFinalGuardTest(unittest.TestCase):
    def test_gold_adjudicate_and_exclude_refused(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            status, _, loc = day.post_multipart(
                "/import",
                {
                    "batch_name": "gold-guard",
                    "format": "label_studio",
                    "task_type": "classification",
                    "label_set": "positive\nnegative",
                    "encoding": "utf-8",
                    "text_field": "text",
                    "image_field": "image",
                    "label_from_name": "sentiment",
                    "date_field": "",
                    "annotator_map": "11=Sara\n12=Omar",
                    "date_order": "unambiguous",
                },
                "batch_file",
                "real.json",
                json.dumps(
                    [
                        task("R1", "positive", "positive"),
                        task("R2", "positive", "negative"),
                    ]
                ).encode(),
            )
            self.assertEqual(status, 303, loc)
            self.assertNotIn("err=", loc or "")
            batch_id = store.list_batches()[0]["id"]
            labelers = {e["name"]: e["id"] for e in store.list_labelers()}
            store.import_gold_csv(
                batch_id,
                b"external_id,text,expected_label\n"
                b"G1,g one,positive\nG2,g two,negative\n",
                "QA lead",
            )
            store.assign_gold(batch_id, [labelers["Sara"], labelers["Omar"]], "QA lead")
            answers = {
                "Sara": {"G1": "positive", "G2": "negative"},
                "Omar": {"G1": "negative", "G2": "negative"},
            }
            for name, by_ext in answers.items():
                queue = {
                    a["external_id"]: a
                    for a in store.assignments_for_labeler(labelers[name])
                }
                for ext, label in by_ext.items():
                    status, _, loc = day.post_form(
                        f"/assignment/{queue[ext]['id']}/submit", {"label": label}
                    )
                    self.assertEqual(status, 303, loc)
                    self.assertNotIn("err=", loc or "")
            gold = {g["external_id"]: g for g in store.list_gold(batch_id)}

            status, _, loc = day.post_form(
                f"/item/{gold['G1']['item_id']}/adjudicate",
                {"final_label": "positive", "reason": "x", "adjudicator": "QA lead"},
                f"/item/{gold['G1']['item_id']}",
            )
            self.assertEqual(status, 303, loc)
            self.assertIn("err=", loc or "")
            _, page = day.follow(loc)
            self.assertIn("known-answer", page)

            status, _, loc = day.post_form(
                f"/item/{gold['G2']['item_id']}/exclude",
                {"reason": "x", "excluded_by": "QA lead"},
                f"/item/{gold['G2']['item_id']}",
            )
            self.assertEqual(status, 303, loc)
            self.assertIn("err=", loc or "")
            _, page = day.follow(loc)
            self.assertIn("known-answer", page)

            with self.assertRaisesRegex(Exception, "known-answer"):
                store.accept_single(gold["G2"]["item_id"], "QA lead", "x")

            scores = {s["labeler_name"]: s for s in store.gold_scores(batch_id)}
            self.assertEqual(
                (scores["Sara"]["correct"], scores["Omar"]["correct"]), (2, 1)
            )
            self.assertEqual(store.quality(batch_id)["raw_compared"], 2)

            items = {i["external_id"]: i for i in store.list_items(batch_id)}
            status, _, loc = day.post_form(
                f"/item/{items['R2']['id']}/adjudicate",
                {
                    "final_label": "positive",
                    "reason": "review",
                    "adjudicator": "QA lead",
                },
                f"/item/{items['R2']['id']}",
            )
            self.assertEqual(status, 303, loc)
            self.assertNotIn("err=", loc or "")
            status, _, loc = day.post_form(
                f"/batch/{batch_id}/deliver",
                {"format": "csv", "created_by": "QA lead"},
                f"/batch/{batch_id}/deliver",
            )
            self.assertEqual(status, 303, loc)
            self.assertNotIn("err=", loc or "")
            delivery = store.list_deliveries(batch_id)[-1]
            self.assertEqual(
                (delivery["delivered_count"], delivery["excluded_count"]), (2, 0)
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
