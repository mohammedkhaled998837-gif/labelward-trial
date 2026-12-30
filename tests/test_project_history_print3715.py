"""Printable project history register.

Hand-calculated first: create "=Alpha <3715>" by "=Lead <3715>",
create "Beta3715", rename Alpha to "Alpha Prime" (reason
"Client <renamed>."), withdraw Beta3715 (reason
"Pilot <over>."), restore Beta3715 (reason "Pilot <back>."):
history entries 5 = create 2 + rename 1 + withdraw 1 +
restore 1, merge 0, unmerge 0. An empty register names entries
0 and its CSV is the header only.
"""

import csv
import io
import unittest

from tests.http_helper import HttpDay


class ProjectHistoryPrintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.store = self.day.store

    def tearDown(self) -> None:
        self.day.close()

    def test_empty_register_named(self) -> None:
        status, sheet = self.day.get("/projects/history/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable project history", sheet)
        self.assertIn("Entries 0", sheet)
        self.assertIn("No project changes yet", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)
        status, raw = self.day.get("/projects/history.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 1)

    def test_history_print_and_csv(self) -> None:
        alpha = self.store.create_project("=Alpha <3715>", "=Lead <3715>")
        beta = self.store.create_project("Beta3715", "Lead")
        self.store.rename_project(
            alpha["id"], "Alpha Prime", "=Lead <3715>", "Client <renamed>."
        )
        self.store.withdraw_project(beta["id"], "Lead", "Pilot <over>.")
        self.store.restore_project(beta["id"], "Lead", "Pilot <back>.")

        # Screen first: the Projects history matches the hand
        # calc and links the printable sheet and CSV.
        status, page = self.day.get("/projects")
        self.assertEqual(status, 200)
        self.assertIn("Alpha Prime", page)
        self.assertIn("Pilot &lt;over&gt;.", page)
        self.assertIn("/projects/history/print", page)
        self.assertIn("/projects/history.csv", page)

        status, sheet = self.day.get("/projects/history/print")
        self.assertEqual(status, 200)
        self.assertIn("Printable project history", sheet)
        self.assertIn("Entries 5", sheet)
        self.assertIn("create 2", sheet)
        self.assertIn("rename 1", sheet)
        self.assertIn("withdraw 1", sheet)
        self.assertIn("restore 1", sheet)
        self.assertIn("merge 0", sheet)
        self.assertIn("unmerge 0", sheet)
        self.assertIn("=Alpha &lt;3715&gt;", sheet)
        self.assertIn("Alpha Prime", sheet)
        self.assertIn("Client &lt;renamed&gt;.", sheet)
        self.assertIn("Pilot &lt;over&gt;.", sheet)
        self.assertIn("Pilot &lt;back&gt;.", sheet)
        self.assertNotIn("No project changes yet", sheet)
        for tag in ("<form", "<input", "<button", "<select", "<textarea"):
            self.assertNotIn(tag, sheet)

        status, raw = self.day.get("/projects/history.csv")
        self.assertEqual(status, 200)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 6)
        self.assertEqual(rows[0][-1], "median_project_history_entries_per_actor")
        # Two named actors with 2 and 3 entries by hand: median 2.50.
        self.assertEqual([r[-1] for r in rows[1:]], ["2.50"] * 5)
        self.assertEqual(
            [r[3] for r in rows[1:]],
            ["create", "create", "rename", "withdraw", "restore"],
        )
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=Alpha <3715>", flat)
        self.assertIn("'=Lead <3715>", flat)


if __name__ == "__main__":
    unittest.main()
