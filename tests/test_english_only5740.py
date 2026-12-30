"""English only inside the repo code (guide-1810, sheet 5740).

Screens, messages, and code are English. Arabic stays only in tests
that test Arabic reading, Arabic numerals, or translation -- this
file is one of those: it proves Arabic-Indic numerals are still read
while no Arabic text remains in the shipped package source.
"""

import pathlib
import unittest

from labelward import store_review_sla, store_wages
from labelward.store_work_manage_checks import _typed_quality_bar_percent

ROOT = pathlib.Path(__file__).resolve().parent.parent

# Arabic, Arabic Supplement, Arabic Extended-A, and the two Arabic
# presentation-form blocks.
ARABIC_BLOCKS = (
    (0x0600, 0x06FF),
    (0x0750, 0x077F),
    (0x08A0, 0x08FF),
    (0xFB50, 0xFDFF),
    (0xFE70, 0xFEFF),
)


def _is_arabic(char: str) -> bool:
    return any(low <= ord(char) <= high for low, high in ARABIC_BLOCKS)


class EnglishOnly5740(unittest.TestCase):
    def test_no_arabic_text_in_package_source(self) -> None:
        offenders = []
        for path in sorted((ROOT / "labelward").rglob("*.py")):
            for number, line in enumerate(
                path.read_text(encoding="utf-8").splitlines(), start=1
            ):
                if any(_is_arabic(char) for char in line):
                    offenders.append(
                        f"{path.relative_to(ROOT)}:{number}: {line.strip()}"
                    )
        self.assertEqual(offenders, [])

    def test_arabic_indic_numerals_still_read(self) -> None:
        # Arabic numeral reading is a feature; only the literal
        # Arabic text left the source, written as unicode escapes.
        self.assertEqual(_typed_quality_bar_percent("٨٠"), 80.0)
        for module in (store_review_sla, store_wages):
            self.assertEqual("٠١٢٣٤٥٦٧٨٩".translate(module._ARABIC_INDIC), "0123456789")


if __name__ == "__main__":
    unittest.main()
