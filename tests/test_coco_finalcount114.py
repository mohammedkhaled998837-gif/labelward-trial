"""Detection final counts on batch/deliver screens.

A delivery with 3 adjudicated final box sets must not show 0 on
either screen: the screens once read the web pages read the
classification ``final_counts`` instead of the detection
``final_box_provenance`` / decided count.
The screens must match the delivered file; classification wording and
counts must stay as they are.
"""

import re
import unittest

from tests.http_helper import HttpDay
from tests.test_review_blocker import import_coco_double_finished
from tests.test_store import import_clean

FINAL_BOXES = [
    {"label": "person", "bbox": [100, 80, 60, 200], "coord": "pixels"},
    {"label": "car", "bbox": [250, 200, 180, 200], "coord": "pixels"},
]


def flat(page: str) -> str:
    return re.sub(r"\s+", " ", page)


class DetectionFinalCountScreenTest(unittest.TestCase):
    def test_batch_and_deliver_pages_show_adjudicated_box_sets(self) -> None:
        day = HttpDay()
        try:
            batch_id = import_coco_double_finished(day.store)
            items = day.store.list_items(batch_id)
            self.assertEqual(len(items), 3)
            for item in items:
                day.store.adjudicate(
                    item["id"],
                    [dict(a) for a in FINAL_BOXES],
                    "final boxes checked",
                    "QA lead",
                )
            quality = day.store.quality(batch_id)
            self.assertEqual(quality["final_box_provenance"], {"adjudicated": 3})
            self.assertEqual(quality["final_box_sets_decided"], 3)
            self.assertEqual(quality["final_counts"], {})

            status, page = day.get(f"/batch/{batch_id}")
            self.assertEqual(status, 200)
            self.assertIn(
                "Final box sets: 3 of 3 (agreed 0, adjudicated 3, single-labeled 0)",
                flat(page),
            )
            self.assertNotIn("Final box sets: 0 of 3", flat(page))

            status, page = day.get(f"/batch/{batch_id}/deliver")
            self.assertEqual(status, 200)
            self.assertIn(
                "Final box sets: agreed 0, adjudicated 3, single-labeled 0.",
                flat(page),
            )
        finally:
            day.close()

    def test_classification_pages_still_show_final_labels(self) -> None:
        day = HttpDay()
        try:
            batch_id, _ = import_clean(day.store)
            quality = day.store.quality(batch_id)
            agreed = quality["final_counts"].get("agreed", 0)
            self.assertGreater(agreed, 0)
            self.assertIsNone(quality["final_box_provenance"])

            status, page = day.get(f"/batch/{batch_id}")
            self.assertEqual(status, 200)
            self.assertIn(
                f"Final labels: {quality['final_total']} of "
                f"{quality['items_total']} (agreed {agreed},",
                flat(page),
            )

            status, page = day.get(f"/batch/{batch_id}/deliver")
            self.assertEqual(status, 200)
            self.assertIn(
                f"Final labels: agreed {agreed},",
                flat(page),
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
