"""A cell holding CR or LF is quoted on every Python version.

Python 3.10's csv writer with lineterminator="\\n" leaves a lone CR
unquoted, and its own reader then refuses the file ("new-line
character seen in unquoted field"); 3.12 quotes it. The exporter
must quote CR/LF cells itself so the same rows produce the same
bytes on 3.10 and 3.12.
"""

import csv
import io
import unittest
from pathlib import Path

from labelward.csv_writer import csv_writer


class CsvCrLfQuotingTest(unittest.TestCase):
    def test_cr_and_lf_cells_quoted_with_lf_terminator(self) -> None:
        out = io.StringIO()
        writer = csv_writer(out, lineterminator="\n")
        writer.writerow(["a\rb", "c\nd", "e\r\nf", "plain", "x,y", 'q"q'])
        writer.writerow([""])
        writer.writerow([])
        self.assertEqual(
            out.getvalue(),
            '"a\rb","c\nd","e\r\nf",plain,"x,y","q""q"\n""\n\n',
        )
        rows = list(csv.reader(io.StringIO(out.getvalue())))
        self.assertEqual(rows[0], ["a\rb", "c\nd", "e\r\nf", "plain", "x,y", 'q"q'])

    def test_cr_and_lf_cells_quoted_with_crlf_terminator(self) -> None:
        out = io.StringIO()
        writer = csv_writer(out)
        writer.writerows([["a\rb", None, 1], ["c\nd", "", "z"]])
        self.assertEqual(out.getvalue(), '"a\rb",,1\r\n"c\nd",,z\r\n')

    def test_no_direct_csv_writer_outside_helper(self) -> None:
        root = Path(__file__).resolve().parent.parent / "labelward"
        offenders = [
            str(path.relative_to(root))
            for path in sorted(root.rglob("*.py"))
            if path.name != "csv_writer.py"
            and "csv.writer(" in path.read_text(encoding="utf-8")
        ]
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
