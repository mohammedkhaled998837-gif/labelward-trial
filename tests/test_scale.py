"""Scale behaviour: agreement over many tasks
must not issue per-task queries.
"""

import json
import unittest

from labelward.importers import parse_label_studio
from labelward.store import Store


def scale_content(tasks: int = 300) -> str:
    labels = ["positive", "negative", "neutral"]
    data = []
    for i in range(tasks):
        anns = []
        for labeler, wrong in ((11, i % 10 == 9), (12, i % 5 == 4)):
            label = labels[(i + 1) % 3] if wrong else labels[i % 3]
            anns.append(
                {
                    "id": i * 2 + labeler,
                    "completed_by": labeler,
                    "was_cancelled": False,
                    "result": [
                        {
                            "from_name": "sentiment",
                            "type": "choices",
                            "value": {"choices": [label]},
                        }
                    ],
                }
            )
        data.append(
            {
                "id": i + 1,
                "data": {"text": f"task {i + 1}"},
                "annotations": anns,
                "predictions": [],
            }
        )
    return json.dumps(data)


class ScaleQualityTest(unittest.TestCase):
    def test_quality_query_count_does_not_grow_per_task(self) -> None:
        result = parse_label_studio(
            scale_content(),
            ["positive", "negative", "neutral"],
            "classification",
            annotator_map={"11": "Sara", "12": "Omar"},
        )
        store = Store(":memory:")
        batch_id, _ = store.create_batch_from_import(
            "scale-check",
            "classification",
            ["positive", "negative", "neutral"],
            "label_studio",
            result,
        )
        queries: list[str] = []
        store.db.set_trace_callback(queries.append)
        quality = store.quality(batch_id)
        store.db.set_trace_callback(None)
        self.assertEqual(quality["double_finished"], 300)
        self.assertEqual(quality["raw_agreed"], 270)
        self.assertEqual(quality["raw_compared"], 300)
        # Bulk loading: a fixed handful of queries, not ~7 per task.
        self.assertLess(len(queries), 40, f"{len(queries)} queries")
        # The raw source record is not loaded for a whole batch list;
        # at 50,000 labels it is the file again in memory.
        self.assertIsNone(store.list_items(batch_id)[0]["source"])
        store.close()


if __name__ == "__main__":
    unittest.main()
