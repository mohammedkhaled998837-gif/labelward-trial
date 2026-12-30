"""Printable guideline decisions register and CSV.

Hand-calculated first: version =v9 <3959> effective 2027-02-01,
Sara acknowledged 2027-02-02. Correct the version to v10 /
2027-02-03, withdraw Sara's acknowledgement, restore it, withdraw
the version, restore it. That is Decisions 5 = version corrected 1
+ version withdrawn 1 + version restored 1 + acknowledgement
corrected 0 + acknowledgement withdrawn 1 + acknowledgement
restored 1, newest first. Empty register is Decisions 0 named, CSV
header only. The sheet has no form.
"""

import unittest

from labelward.import_csv import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class GuidelineDecisionsPrint3959Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store
        result = parse_csv("id,text\nt-1,one\nt-2,two\n", LABELS)
        self.assertFalse(result["errors"])
        batch_id, _ = self.store.create_batch_from_import(
            "guide3959", "classification", LABELS, "csv", result
        )
        assert isinstance(batch_id, int)
        self.batch_id = batch_id
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 2)

    def tearDown(self) -> None:
        self.day.close()

    def test_decisions_register_hand_calc(self) -> None:
        day, store, batch_id = self.day, self.store, self.batch_id
        status, sheet = day.get("/guideline/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 0", sheet)
        self.assertIn("No guideline version or acknowledgement", sheet)
        status, raw, _ = day.request("GET", "/guideline/decisions.csv")
        self.assertEqual(status, 200)
        self.assertEqual(len(raw.decode().strip().splitlines()), 1)

        version = store.add_guideline_version(
            batch_id, "=v9 <3959>", "2027-02-01", "Rules", "=Lead <3959>"
        )
        ack = store.add_guideline_ack(
            batch_id,
            version,
            "Sara",
            "acknowledged",
            "=Lead <3959>",
            ack_date="2027-02-02",
        )
        store.correct_guideline_version(
            batch_id,
            version,
            "v10",
            "2027-02-03",
            "Rules clarified",
            "=clarified <3959>",
            "Mona3959",
        )
        store.withdraw_guideline_ack(batch_id, ack, "wrong date", "Karim3959")
        store.restore_guideline_ack(batch_id, ack, "date confirmed", "Dana3959")
        store.withdraw_guideline_version(batch_id, version, "superseded", "Lina3959")
        store.restore_guideline_version(batch_id, version, "still current", "Omar3959")

        status, page = day.get(f"/batch/{batch_id}/guideline-version")
        self.assertEqual(status, 200)
        self.assertIn("/guideline/decisions/print", page)
        self.assertIn("/guideline/decisions.csv", page)

        status, sheet = day.get("/guideline/decisions/print")
        self.assertEqual(status, 200)
        self.assertIn("Decisions 5", sheet)
        self.assertIn("version corrected 1", sheet)
        self.assertIn("version withdrawn 1", sheet)
        self.assertIn("version restored 1", sheet)
        self.assertIn("acknowledgement corrected 0", sheet)
        self.assertIn("acknowledgement withdrawn 1", sheet)
        self.assertIn("acknowledgement restored 1", sheet)
        self.assertIn("guide3959", sheet)
        self.assertIn("v10", sheet)
        self.assertIn("Sara", sheet)
        self.assertIn("=clarified &lt;3959&gt;", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        order = [
            sheet.index(name)
            for name in ("Omar3959", "Lina3959", "Dana3959", "Karim3959", "Mona3959")
        ]
        self.assertEqual(order, sorted(order))

        status, raw, _ = day.request("GET", "/guideline/decisions.csv")
        self.assertEqual(status, 200)
        lines = raw.decode().strip().splitlines()
        self.assertEqual(len(lines), 6)
        self.assertIn("'=clarified <3959>", raw.decode())


if __name__ == "__main__":
    unittest.main()
