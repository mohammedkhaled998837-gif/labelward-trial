"""Tasks CSV carries the full task content, not the 90-char preview.

Hand expectation: the task text is 90 x's followed by TAIL-MARKER
(101 characters). The screen row is a 90-character preview, but the
CSV download is the data copy, so it must contain all 101
characters including TAIL-MARKER; silently dropping the tail loses
task content the QA lead downloaded to work from.
"""

import unittest
from typing import cast

from labelward.items_sheet import task_page_rows, tasks_csv
from labelward.store_quality_agreement import ItemStateRow


def _state(text: str) -> ItemStateRow:
    return cast(
        ItemStateRow,
        {
            "item": {"external_id": "t1", "text": text, "image": None},
            "final": None,
            "exclusion": None,
            "no_final_reason": "no final",
            "all_submissions": [],
            "active_submissions": [],
        },
    )


class TasksCsvFullContentTest(unittest.TestCase):
    def test_csv_keeps_full_content_screen_keeps_preview(self) -> None:
        text = "x" * 90 + "TAIL-MARKER"
        states = [_state(text)]
        self.assertEqual(task_page_rows(states)[0]["content"], "x" * 90)
        self.assertIn(text, tasks_csv(states).decode())


if __name__ == "__main__":
    unittest.main()
