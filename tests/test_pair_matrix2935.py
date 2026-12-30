"""All labeler pairs agreement/kappa matrix, zero pairs included.

Hand-calculated first (sheet 2935): A-B 4 tasks
(pos,pos)(pos,neg)(neg,neg)(neg,pos): agreed 2/4 = 0.5000, both
marginals 2 positive / 2 negative, pe = 0.5, kappa = 0.0000.
A-C 2 tasks (pos,pos)(neg,neg): agreed 2/2 = 1.0000, pe = 0.5,
kappa = 1.0000. B-C and every pair with D share no finished task:
compared 0, raw agreement and kappa undefined, never 0 or 1.
Four labelers make 6 pairs; CSV is a header plus 6 rows.
"""

import csv
import io
import json
import unittest

from tests.http_helper import HttpDay

# (task, [(annotator, label), ...])
TASKS = [
    ("T1", [(11, "positive"), (12, "positive")]),
    ("T2", [(11, "positive"), (12, "negative")]),
    ("T3", [(11, "negative"), (12, "negative")]),
    ("T4", [(11, "negative"), (12, "positive")]),
    ("T5", [(11, "positive"), (13, "positive")]),
    ("T6", [(11, "negative"), (13, "negative")]),
    ("T7", [(14, "positive")]),
]


def pair_file() -> bytes:
    tasks = []
    for no, (task_id, answers) in enumerate(TASKS, start=1):
        tasks.append(
            {
                "id": task_id,
                "data": {"text": f"message {no}"},
                "annotations": [
                    {
                        "id": no * 100 + who,
                        "result": [
                            {
                                "id": f"r{no}-{who}",
                                "from_name": "sentiment",
                                "to_name": "text",
                                "type": "choices",
                                "value": {"choices": [label]},
                            }
                        ],
                        "was_cancelled": False,
                        "completed_by": who,
                    }
                    for who, label in answers
                ],
                "predictions": [],
            }
        )
    return json.dumps(tasks).encode()


class PairMatrixTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        status, _, location = self.day.post_multipart(
            "/import",
            {
                "batch_name": "pair-batch",
                "format": "label_studio",
                "task_type": "classification",
                "label_set": "positive\nnegative",
                "encoding": "utf-8",
                "text_field": "text",
                "image_field": "image",
                "label_from_name": "sentiment",
                "date_field": "",
                "annotator_map": "11=Amina\n12=Bilal\n13=Carmen\n14=Dalia",
                "date_order": "unambiguous",
            },
            "batch_file",
            "pairs.json",
            pair_file(),
        )
        self.assertEqual(status, 303, location)
        self.assertNotIn("err=", location or "")
        self.batch_id = self.store.list_batches()[0]["id"]

    def tearDown(self) -> None:
        self.day.close()

    def test_matrix_counts_and_undefined(self) -> None:
        report = self.store.pair_matrix(self.batch_id)
        self.assertEqual(report["labelers"], ["Amina", "Bilal", "Carmen", "Dalia"])
        pairs = {(p["labeler_a"], p["labeler_b"]): p for p in report["pairs"]}
        self.assertEqual(len(pairs), 6)
        ab = pairs[("Amina", "Bilal")]
        self.assertEqual((ab["compared"], ab["agreed"], ab["disagreed"]), (4, 2, 2))
        self.assertEqual(ab["raw_agreement"], 0.5)
        self.assertEqual(ab["kappa"], 0.0)
        ac = pairs[("Amina", "Carmen")]
        self.assertEqual((ac["compared"], ac["agreed"]), (2, 2))
        self.assertEqual(ac["raw_agreement"], 1.0)
        self.assertEqual(ac["kappa"], 1.0)
        for key in (
            ("Bilal", "Carmen"),
            ("Amina", "Dalia"),
            ("Bilal", "Dalia"),
            ("Carmen", "Dalia"),
        ):
            self.assertEqual(pairs[key]["compared"], 0, key)
            self.assertIsNone(pairs[key]["raw_agreement"], key)
            self.assertIsNone(pairs[key]["kappa"], key)

    def test_screen_and_csv(self) -> None:
        status, page = self.day.get(f"/batch/{self.batch_id}/pairs")
        self.assertEqual(status, 200)
        for text in ("Amina", "Dalia", "0.0000", "1.0000", "undefined", "2/4"):
            self.assertIn(text, page)
        status, raw, _ = self.day.request("GET", f"/batch/{self.batch_id}/pairs.csv")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(len(rows), 6)
        by_pair = {(r["labeler_a"], r["labeler_b"]): r for r in rows}
        self.assertEqual(by_pair[("Amina", "Bilal")]["compared"], "4")
        self.assertEqual(by_pair[("Amina", "Bilal")]["cohens_kappa"], "0.0000")
        self.assertEqual(by_pair[("Amina", "Carmen")]["cohens_kappa"], "1.0000")
        self.assertEqual(by_pair[("Bilal", "Carmen")]["compared"], "0")
        self.assertEqual(by_pair[("Bilal", "Carmen")]["cohens_kappa"], "undefined")
        self.assertEqual(by_pair[("Bilal", "Carmen")]["raw_agreement"], "undefined")
        # The agreement page links here.
        status, page = self.day.get(f"/batch/{self.batch_id}/disagreements")
        self.assertEqual(status, 200)
        self.assertIn(f"/batch/{self.batch_id}/pairs", page)


if __name__ == "__main__":
    unittest.main()
