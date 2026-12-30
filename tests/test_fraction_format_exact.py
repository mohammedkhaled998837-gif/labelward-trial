"""Fraction writing must work on Python 3.10 and stay exact.

Hand calculations, before running anything:
- 1/3 = 0.333... writes 0.33; 2/3 = 0.666... writes 0.67.
- 1/8 = 0.125 exactly: half-even writes 0.12, half-up 0.13.
- 3/8 = 0.375 exactly: half-even writes 0.38 (8 is even).
- Decimal 2.345: half-even 2.34, half-up 2.35.
- (10**30 + 1) / 3 = 333...333.666... with thirty 3s before
  the point, so two places writes thirty 3s then .67; float
  would lose the tail digits entirely.
- Median age of ages [1, 2] is 3/2 = 1.50, the page that
  crashed with a 500 on Python 3.10 and 3.11.
"""

import ast
import unittest
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path

from labelward.median_common import median_count_text, median_of_counts
from labelward.number_text import exact_decimal, exact_decimal_text
from labelward.pages.all_adjudication_aging_print import _age_text4075

ROOT = Path(__file__).resolve().parent.parent / "labelward"


class ExactDecimalTextTest(unittest.TestCase):
    def test_fraction_two_places(self) -> None:
        self.assertEqual(exact_decimal_text(Fraction(1, 3)), "0.33")
        self.assertEqual(exact_decimal_text(Fraction(2, 3)), "0.67")
        self.assertEqual(exact_decimal_text(Fraction(3, 2)), "1.50")
        self.assertEqual(exact_decimal_text(Fraction(-3, 2)), "-1.50")

    def test_ties_follow_the_named_rounding(self) -> None:
        self.assertEqual(exact_decimal_text(Fraction(1, 8)), "0.12")
        self.assertEqual(
            exact_decimal_text(Fraction(1, 8), rounding=ROUND_HALF_UP), "0.13"
        )
        self.assertEqual(exact_decimal_text(Fraction(3, 8)), "0.38")
        self.assertEqual(exact_decimal_text(Decimal("2.345")), "2.34")
        self.assertEqual(
            exact_decimal_text(Decimal("2.345"), rounding=ROUND_HALF_UP),
            "2.35",
        )

    def test_places_signed_and_zero(self) -> None:
        self.assertEqual(exact_decimal_text(Fraction(1, 3) * 100, 1), "33.3")
        self.assertEqual(exact_decimal_text(Fraction(1, 3), 4), "0.3333")
        self.assertEqual(exact_decimal_text(Fraction(0), signed=True), "+0.00")
        self.assertEqual(exact_decimal_text(Fraction(-1, 1000)), "-0.00")
        self.assertEqual(exact_decimal_text(Decimal("-0.001")), "-0.00")
        self.assertEqual(exact_decimal_text(7), "7.00")

    def test_huge_fraction_stays_exact(self) -> None:
        value = Fraction(10**30 + 1, 3)
        self.assertEqual(exact_decimal_text(value), "3" * 30 + ".67")

    def test_exact_decimal_value(self) -> None:
        self.assertEqual(exact_decimal(Fraction(2, 3)), Decimal("0.67"))
        self.assertEqual(
            exact_decimal(Fraction(1, 8), rounding=ROUND_HALF_UP),
            Decimal("0.13"),
        )

    def test_aging_page_median_age(self) -> None:
        self.assertEqual(_age_text4075(median_of_counts([1, 2])), "1.50")
        self.assertEqual(_age_text4075(None), "undefined")
        self.assertEqual(median_count_text(Fraction(3, 2)), "1.50")


def _decimal_spec(node: ast.FormattedValue) -> bool:
    if not isinstance(node.format_spec, ast.JoinedStr):
        return False
    spec = "".join(
        part.value
        for part in node.format_spec.values
        if isinstance(part, ast.Constant) and isinstance(part.value, str)
    )
    return spec.endswith("f") and "." in spec


class NoFractionFormatSpecTest(unittest.TestCase):
    """No page may format a Fraction with a decimal spec again.

    That spec only exists from Python 3.12; the float() and
    numerator/denominator detours around it lose exactness.
    Every such number goes through exact_decimal_text instead.
    """

    def test_no_float_or_fraction_detour_in_decimal_spec(self) -> None:
        offenders: list[str] = []
        for path in sorted(ROOT.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for function in ast.walk(tree):
                if not isinstance(function, ast.FunctionDef):
                    continue
                fraction_names: set[str] = set()
                for arg in function.args.args + function.args.kwonlyargs:
                    if arg.annotation is not None and "Fraction" in ast.unparse(
                        arg.annotation
                    ):
                        fraction_names.add(arg.arg)
                for node in ast.walk(function):
                    if isinstance(node, ast.Assign) and isinstance(
                        node.value, ast.Call
                    ):
                        called = ast.unparse(node.value.func)
                        if called.split(".")[-1] in {
                            "median_of_counts",
                            "median_of_fractions",
                            "median_per_name",
                        }:
                            for target in node.targets:
                                if isinstance(target, ast.Name):
                                    fraction_names.add(target.id)
                float_guarded = {
                    node.test.args[0].id
                    for node in ast.walk(function)
                    if isinstance(node, ast.If)
                    and isinstance(node.test, ast.Call)
                    and ast.unparse(node.test.func) == "isinstance"
                    and len(node.test.args) == 2
                    and ast.unparse(node.test.args[1]) == "float"
                    and isinstance(node.test.args[0], ast.Name)
                }
                for node in ast.walk(function):
                    if isinstance(node, ast.FormattedValue) and _decimal_spec(node):
                        source = ast.unparse(node.value)
                        if (
                            "float(" in source
                            or ".numerator" in source
                            or (
                                source in fraction_names and source not in float_guarded
                            )
                        ):
                            offenders.append(f"{path.name}:{node.lineno} {source}")
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == "format"
                    and len(node.args) == 2
                ):
                    spec = node.args[1]
                    if (
                        isinstance(spec, ast.Constant)
                        and isinstance(spec.value, str)
                        and spec.value.startswith(".")
                        and spec.value.endswith("f")
                    ):
                        source = ast.unparse(node.args[0])
                        if "numerator" in source or "float(" in source:
                            offenders.append(f"{path.name}:{node.lineno} {source}")
                if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
                    source = ast.unparse(node)
                    if ".numerator" in source and "Decimal(" in source:
                        offenders.append(f"{path.name}:{node.lineno} {source}")
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
