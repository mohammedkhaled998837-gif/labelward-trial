"""No assert statements in program code.

An assert vanishes under ``python -O``, so a check the program
relies on must raise a real, named error instead. The narrowing
sites (a control character named by a fault, a checked annotation
returned without an error, a final label on a deliverable task)
go through ``required`` / ``required_mapping``, which refuse by
name when the value the producer promised is missing.
"""

import ast
import unittest
from pathlib import Path

from labelward.import_common_fields import required, required_mapping

ROOT = Path(__file__).resolve().parent.parent


class ProgramAssertsTest(unittest.TestCase):
    def test_no_assert_statements_in_program_code(self) -> None:
        found: list[str] = []
        for path in sorted((ROOT / "labelward").rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Assert):
                    found.append(f"{path.relative_to(ROOT)}:{node.lineno}")
        self.assertEqual(found, [])

    def test_required_returns_the_value_it_was_promised(self) -> None:
        self.assertEqual(required("Sara", "annotator name"), "Sara")
        self.assertEqual(required(0, "checked count"), 0)

    def test_required_refuses_a_missing_value_by_name(self) -> None:
        with self.assertRaises(ValueError) as caught:
            required(None, "control character in a field fault")
        self.assertIn("control character in a field fault", str(caught.exception))

    def test_required_mapping_refuses_a_non_mapping_by_name(self) -> None:
        self.assertEqual(
            required_mapping({"positive": 3}, "per-label final counts"),
            {"positive": 3},
        )
        with self.assertRaises(ValueError) as caught:
            required_mapping([("positive", 3)], "per-label final counts")
        self.assertIn("per-label final counts", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
