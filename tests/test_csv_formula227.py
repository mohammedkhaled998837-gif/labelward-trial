import csv
import io
import unittest

from labelward.exporters import export_csv


def state(
    external_id: str,
    text: str,
    image: str,
    label: str,
    reason: str,
    by: str,
    metadata: dict[str, str],
) -> dict[str, object]:
    return {
        "item": {
            "external_id": external_id,
            "text": text,
            "image": image,
            "metadata": metadata,
        },
        "final": {
            "label": label,
            "provenance": "adjudicated",
            "reason": reason,
            "by": by,
        },
    }


class CsvFormulaInjectionTest(unittest.TestCase):
    def test_formula_cells_prefixed_in_delivery_csv(self) -> None:
        deliverable = [
            state(
                "=2+5+cmd|calc",
                "+SUM(A1:A9)",
                "@evil",
                "-2+3",
                "\t=cmd",
                "\r=cmd",
                {"=meta": " =spaced", "note": "hello, =world", "arabic": "نص عربي"},
            ),
            state("F2", "plain text", "", "pos", "ok", "Sara", {}),
        ]
        raw = export_csv(None, 1, deliverable).decode("utf-8")
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(rows[0][-3:], ["'=meta", "note", "arabic"])
        self.assertEqual(
            rows[1],
            [
                "'=2+5+cmd|calc",
                "'+SUM(A1:A9)",
                "'@evil",
                "'-2+3",
                "adjudicated",
                "'\t=cmd",
                "'\r=cmd",
                "' =spaced",
                "hello, =world",
                "نص عربي",
            ],
        )
        self.assertEqual(
            rows[2][:7], ["F2", "plain text", "", "pos", "adjudicated", "ok", "Sara"]
        )
        for row in rows:
            for cell in row:
                self.assertNotIn(cell[:1], ("=", "+", "-", "@", "\t", "\r"))


if __name__ == "__main__":
    unittest.main()
