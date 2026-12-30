"""A project named Total or Unassigned keeps its own split row.

Hand-calculated first: a project batch of 3 tasks beside a
no-project batch of 2 tasks splits as the project row 3,
Unassigned 2, Total 5. That holds when the project's own name
is "Total" (its row reads "Total (project)") and when it is
"Unassigned" (its row reads "Unassigned (project)"), so the
project's 3 never merge into the synthetic rows and the month
report never refuses to reconcile.
"""

import unittest

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


class ProjectNamedTotalUnassignedTest(unittest.TestCase):
    def _split(self, project_name: str) -> list[tuple[str, int]]:
        day = HttpDay()
        try:
            store = day.store
            project = store.create_project(project_name, "Lead")
            for name, tasks, answer in (
                ("Project batch", 3, f"existing:{project['id']}"),
                ("Plain batch", 2, "none"),
            ):
                text = "id,text\n" + "".join(
                    f"{name}-{n},task {n}\n" for n in range(1, tasks + 1)
                )
                result = parse_csv(text, LABELS)
                self.assertEqual(result["errors"], [])
                store.create_batch_from_import(
                    name,
                    "classification",
                    LABELS,
                    "csv",
                    result,
                    project_answer=answer,
                    project_actor="Lead",
                )
            month = store.month("2000-01-01", "2100-01-01")
            return [(row["project"], row["imported"]) for row in month["project_split"]]
        finally:
            day.close()

    def test_project_named_total_or_unassigned_keeps_its_row(self) -> None:
        # By hand: project 3 + no-project 2 = Total 5, either name.
        self.assertEqual(
            sorted(self._split("Total")),
            sorted([("Total (project)", 3), ("Unassigned", 2), ("Total", 5)]),
        )
        self.assertEqual(
            sorted(self._split("Unassigned")),
            sorted([("Unassigned (project)", 3), ("Unassigned", 2), ("Total", 5)]),
        )


if __name__ == "__main__":
    unittest.main()
