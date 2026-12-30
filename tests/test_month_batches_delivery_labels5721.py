"""Month batches print/CSV delivery count is versions, labelled so.

Hand example first: one batch delivered in 2 formats with no
change between (final CSV + quality report) records 2 delivery
files but 1 delivery version, because the second file joins the
current version. So the month batches sheet and batches.csv must
show that batch's count as 1 under a "Delivery versions" header /
`delivery_versions` column, never 1 under "Deliveries" /
`deliveries`, which reads as a file count. The number itself is
unchanged: store.month already counts distinct versions.
"""

import csv
import io
import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]
PERIOD = "start=2000-01-01&end=2100-01-01"


class MonthBatchesDeliveryLabels5721Test(unittest.TestCase):
    def test_two_files_one_version_labelled_delivery_versions(self) -> None:
        day = HttpDay()
        try:
            store = day.store
            result = parse_csv("id,text\nt-1,task 1\n", LABELS)
            self.assertEqual(result["errors"], [])
            batch_id, _ = store.create_batch_from_import(
                "Alpha5721",
                "classification",
                LABELS,
                "csv",
                result,
                project_answer="none",
                project_actor="Lead5721",
            )
            self.assertIsNotNone(batch_id)
            assert batch_id is not None
            store.record_delivery(
                batch_id, "final_csv", "final.csv", b"id,label\n", 0, []
            )
            store.record_delivery(
                batch_id, "quality_report", "quality.md", b"# quality\n", 0, []
            )
            # Hand count: 2 files recorded, 1 version they belong to.
            self.assertEqual(len(store.list_deliveries(batch_id)), 2)
            self.assertEqual(len(store.list_delivery_versions(batch_id)), 1)

            status, sheet = day.get(f"/month/batches/print?{PERIOD}")
            self.assertEqual(status, 200)
            self.assertIn("<th>Delivery versions</th>", sheet)
            self.assertNotIn("<th>Deliveries</th>", sheet)

            status, raw = day.get(f"/month/batches.csv?{PERIOD}")
            self.assertEqual(status, 200)
            rows = list(csv.reader(io.StringIO(raw)))
            header = rows[0]
            self.assertIn("delivery_versions", header)
            self.assertNotIn("deliveries", header)
            by_name = {row[header.index("batch")]: row for row in rows[1:]}
            self.assertEqual(
                by_name["Alpha5721"][header.index("delivery_versions")], "1"
            )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
