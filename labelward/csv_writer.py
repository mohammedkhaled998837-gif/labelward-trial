"""The one CSV writer every download uses.

Python 3.10's csv writer with lineterminator="\\n" leaves a cell
holding a lone CR unquoted, and its own reader then refuses the
file; 3.12 quotes it. Quoting is done here instead, explicitly:
a cell is quoted when it holds a comma, a quote, CR, or LF, on
every version, so the same rows produce the same bytes anywhere.
"""

from collections.abc import Iterable, Sequence
from typing import TextIO


def _cell(value: object) -> str:
    if value is None:
        return ""
    text = str(value)
    if any(mark in text for mark in (",", '"', "\r", "\n")):
        return '"' + text.replace('"', '""') + '"'
    return text


class CsvWriter:
    """Minimal-quoting CSV writer with CR/LF always quoted."""

    def __init__(self, out: TextIO, *, lineterminator: str = "\r\n") -> None:
        self._out = out
        self._lineterminator = lineterminator

    def writerow(self, row: Sequence[object]) -> None:
        cells = [_cell(value) for value in row]
        if cells == [""]:
            # One empty field is written quoted, as csv.writer does,
            # so it does not read back as an empty row.
            cells = ['""']
        self._out.write(",".join(cells) + self._lineterminator)

    def writerows(self, rows: Iterable[Sequence[object]]) -> None:
        for row in rows:
            self.writerow(row)


def csv_writer(out: TextIO, *, lineterminator: str = "\r\n") -> CsvWriter:
    """A CsvWriter over ``out``; the only CSV writer in the program."""
    return CsvWriter(out, lineterminator=lineterminator)
