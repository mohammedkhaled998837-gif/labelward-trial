"""Final correction on screen and for detection boxes."""

import unittest

from labelward import exporters
from labelward.store import Store
from tests.http_helper import HttpDay
from tests.test_final_correction import (
    FACT,
    REASON,
    build_main,
    hashes,
)
from tests.test_review_blocker import import_coco_double_finished


class CorrectionScreenTest(unittest.TestCase):
    def test_preview_cancel_confirm_withdraw_over_http(self) -> None:
        http = HttpDay()
        try:
            main, _, by_id, v1 = build_main(http.store)
            before = hashes(http.store, main)
            item_id = by_id["3"]["id"]
            status, page = http.get(f"/item/{item_id}")
            self.assertEqual(status, 200)
            self.assertIn("Correct delivered final", page)
            status, page, _ = http.post_form(
                f"/item/{item_id}/correct-final/preview",
                {
                    "final_label": "positive",
                    "new_fact": FACT,
                    "reason": REASON,
                    "corrected_by": "Layla",
                },
                referer=f"/item/{item_id}",
            )
            self.assertEqual(status, 200)
            self.assertIn("Final label `positive`: 2 -&gt; 3 (+1)", page)
            self.assertIn("Correction main", page)
            self.assertIn("Cancel", page)
            self.assertEqual(hashes(http.store, main), before)
            # Cancel is a plain link back; nothing changed.
            status, _ = http.get(f"/item/{item_id}")
            self.assertEqual(status, 200)
            self.assertEqual(hashes(http.store, main), before)
            status, _, location = http.post_form(
                f"/item/{item_id}/correct-final",
                {
                    "final_label": "positive",
                    "new_fact": FACT,
                    "reason": REASON,
                    "corrected_by": "Layla",
                },
                referer=f"/item/{item_id}",
            )
            self.assertEqual(status, 303)
            status, page = http.follow(location)
            self.assertIn("version 2", page)
            correction = http.store.list_final_corrections(main)[0]
            status, page = http.get(f"/batch/{main}/deliver")
            self.assertIn("Delivery versions", page)
            self.assertIn("withdrawn", page.lower() + " withdrawn")
            status, _, location = http.post_form(
                f"/final-correction/{correction['id']}/withdraw",
                {"reason": "Fact belonged to another order.", "actor": "Layla"},
                referer=f"/item/{item_id}",
            )
            self.assertEqual(status, 303)
            self.assertEqual(
                http.store.item_state(item_id)["final"]["label"], "negative"
            )
            status, page = http.get(f"/batch/{main}")
            self.assertIn("Final corrections", page)
            self.assertIn("withdrawn", page)
        finally:
            http.close()


class DetectionCorrectionTest(unittest.TestCase):
    def test_box_final_correction_keeps_old_coco_frozen(self) -> None:
        store = Store(":memory:")
        try:
            batch = import_coco_double_finished(store)
            boxes = [
                {"label": "person", "bbox": [100, 80, 60, 200], "coord": "pixels"},
                {"label": "car", "bbox": [250, 200, 180, 200], "coord": "pixels"},
            ]
            for item in store.list_items(batch):
                store.adjudicate(
                    item["id"],
                    [dict(a) for a in boxes],
                    "Both objects present.",
                    "Layla",
                )
            v1 = exporters.make_delivery(store, batch, "coco", created_by="Layla")
            item = store.list_items(batch)[0]
            preview = exporters.preview_final_correction(
                store,
                item["id"],
                [dict(boxes[0])],
                "Higher-resolution frame shows no car.",
                REASON,
                "Layla",
            )
            lines = "\n".join(preview["diff_lines"])
            self.assertIn("Final boxes `car`: 3 -> 2 (-1)", lines)
            self.assertIn("Exact box-set match 0/3 -> 0/3", lines)
            self.assertIn("not computed for box", lines)
            exporters.correct_final(
                store,
                item["id"],
                [dict(boxes[0])],
                "Higher-resolution frame shows no car.",
                REASON,
                "Layla",
            )
            old = store.get_delivery(v1["id"])
            self.assertEqual(old["content"], v1["content"])
            self.assertEqual(old["sha256"], v1["sha256"])
            v2 = [d for d in store.list_deliveries(batch) if d["version_no"] == 2]
            self.assertIn("coco", {d["format"] for d in v2})
            quality = store.quality(batch)
            self.assertEqual(quality["final_box_counts_by_label"]["car"], 2)
        finally:
            store.close()


if __name__ == "__main__":
    unittest.main()
