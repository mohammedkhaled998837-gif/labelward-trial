"""Month JSON key names what it counts: delivery versions, not files.

Hand example first: one batch, 2 tasks, both singles accepted, then
the batch is delivered twice with no change in between. That is
2 delivery files recorded but only 1 delivery version, because the
second file joins the current version. The month dict and the
downloaded month JSON must therefore carry the count under
``delivery_versions`` (totals and per batch), never ``deliveries``.

Stored data: issued periods written before the rename hold the old
``deliveries`` key in totals_json forever. Reading an old-shape
totals_json (only ``deliveries``) must still return its count under
``delivery_versions`` instead of silently reading 0; when both keys
are present the new name wins.
"""

import json
import unittest

from labelward import exporters
from labelward.import_csv import parse_csv
from labelward.store_periods_snapshot_types import snapshot_totals
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class MonthJsonDeliveryVersionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        sara, _ = self.store.add_labeler("Sara")
        result = parse_csv("id,text\nt-0,first\nt-1,second\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "delivery-count", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        self.store.assign_batch(batch_id, [sara["id"]], 0)
        for assignment in self.store.assignments_for_labeler(sara["id"]):
            self.store.submit(assignment["id"], [{"label": "positive"}])
        self.store.accept_all_singles(batch_id, "QA lead", "Singles checked.")
        exporters.make_delivery(self.store, batch_id, "csv", created_by="QA lead")
        exporters.make_delivery(self.store, batch_id, "report", created_by="QA lead")

    def tearDown(self) -> None:
        self.day.close()

    def test_two_files_one_version_under_delivery_versions_key(self) -> None:
        # Hand count: 2 recorded delivery files, 1 delivery version.
        self.assertEqual(len(self.store.list_deliveries(self.batch_id)), 2)
        self.assertEqual(len(self.store.list_delivery_versions(self.batch_id)), 1)

        month = self.store.month("2000-01-01", "2100-01-01")
        self.assertEqual(month["totals"]["delivery_versions"], 1)
        self.assertEqual(month["batches"][0]["delivery_versions"], 1)
        self.assertNotIn("deliveries", month["totals"])
        self.assertNotIn("deliveries", month["batches"][0])

        payload = json.loads(
            exporters.monthly_report_json(self.store, "2000-01-01", "2100-01-01")
        )
        self.assertEqual(payload["totals"]["delivery_versions"], 1)
        self.assertEqual(payload["batches"][0]["delivery_versions"], 1)
        self.assertNotIn("deliveries", payload["totals"])
        self.assertNotIn("deliveries", payload["batches"][0])

    def test_old_shape_totals_json_still_reads_its_count(self) -> None:
        old_shape = json.dumps({"deliveries": 3})
        totals = snapshot_totals(old_shape)
        self.assertEqual(totals["delivery_versions"], 3)
        self.assertNotIn("deliveries", totals)

        both = json.dumps({"delivery_versions": 5, "deliveries": 3})
        self.assertEqual(snapshot_totals(both)["delivery_versions"], 5)

        neither = json.dumps({})
        self.assertEqual(snapshot_totals(neither)["delivery_versions"], 0)


if __name__ == "__main__":
    unittest.main()
