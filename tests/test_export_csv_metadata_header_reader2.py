"""CSV delivery: source metadata must not shadow the final columns.

Hand expectation: one task, real text "real text", final label
"positive" by hand. Its source file also carried unmapped columns
named ``final_label`` ("source-guess"), ``text`` ("source-note"),
and ``metadata_final_label`` ("older-note"), kept as metadata at
import. The delivered CSV must have each header once, so reading it
back by header name gives final_label "positive" and text
"real text", with the three source values still present under
distinct metadata headers instead of overwriting the final.
"""

import csv
import io
import unittest
from typing import Any, cast

from labelward.export_formats import export_csv
from labelward.export_types import ExportStore
from labelward.store_quality_agreement import ItemStateRow


class ExportCsvMetadataHeaderTests(unittest.TestCase):
    def test_metadata_named_like_final_columns_keeps_both(self) -> None:
        state = cast(
            ItemStateRow,
            cast(
                Any,
                {
                    "item": {
                        "external_id": "task-1",
                        "text": "real text",
                        "image": None,
                        "metadata": {
                            "final_label": "source-guess",
                            "text": "source-note",
                            "metadata_final_label": "older-note",
                        },
                    },
                    "final": {
                        "label": "positive",
                        "provenance": "agreed",
                        "reason": "",
                        "by": "Sara, Omar",
                    },
                },
            ),
        )
        text = export_csv(cast(ExportStore, None), 1, [state]).decode("utf-8")
        rows = list(csv.DictReader(io.StringIO(text)))
        header = text.splitlines()[0].split(",")
        self.assertEqual(len(header), len(set(header)), header)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["final_label"], "positive")
        self.assertEqual(row["text"], "real text")
        self.assertEqual(
            sorted(
                value
                for key, value in row.items()
                if key not in {"final_label", "text"}
            ),
            sorted(
                [
                    "task-1",
                    "",
                    "agreed",
                    "",
                    "Sara, Omar",
                    "source-guess",
                    "source-note",
                    "older-note",
                ]
            ),
        )


if __name__ == "__main__":
    unittest.main()
