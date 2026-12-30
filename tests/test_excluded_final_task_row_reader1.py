"""An excluded task with a final is still named excluded.

Hand expectation: the task reached an agreed final, then the lead
excluded it before delivery, so delivery leaves it out. The tasks
screen, print sheet and CSV share one row, and that row must name
the exclusion with who and why instead of showing only "agreed",
which reads as deliverable.
"""

import unittest
from typing import cast

from labelward.items_sheet import task_page_rows, tasks_csv
from labelward.store_quality_agreement import ItemStateRow


def _state() -> ItemStateRow:
    return cast(
        ItemStateRow,
        {
            "item": {"external_id": "t1", "text": "hello", "image": None},
            "final": {
                "label": "positive",
                "annotations": [],
                "provenance": "agreed",
            },
            "exclusion": {"reason": "duplicate source", "excluded_by": "Lead"},
            "no_final_reason": None,
            "all_submissions": [],
            "active_submissions": [],
        },
    )


class ExcludedFinalTaskRowTest(unittest.TestCase):
    def test_excluded_final_task_row_names_exclusion(self) -> None:
        states = [_state()]
        self.assertEqual(
            task_page_rows(states)[0]["provenance_or_why_no_final"],
            "excluded: duplicate source by Lead",
        )
        self.assertIn("excluded: duplicate source by Lead", tasks_csv(states).decode())


if __name__ == "__main__":
    unittest.main()
