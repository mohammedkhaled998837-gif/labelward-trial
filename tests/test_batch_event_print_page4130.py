"""Golden text for the shared batch-event print page (sheet 4130).

The twelve batch-event sheets print through
``batch_event_print_page``; these bytes are the acceptance
decisions sheet exactly as it printed before the unification, so
any drift in the shared scaffolding fails here.

Median by hand from EVENTS: the printed rows are the two
accepted_single rows (the other kind does not print); named
actors are the named lead once and one unrecorded actor, who
stays outside, so counts [1] and the median is 1.00. Empty:
no named actor, so undefined, never 0.
"""

import unittest
from typing import cast

from labelward.pages.acceptance_decisions_print import (
    AcceptanceDecisionsPrintPagesMixin,
)

Entry = dict[str, str | None]

EVENTS: list[Entry] = [
    {
        "kind": "accepted_single",
        "detail": 'task <7> & "quoted" — café',
        "actor": "سارة <lead>",
        "created_at": "2026-12-30 10:00",
    },
    {
        "kind": "accepted_single",
        "detail": None,
        "actor": None,
        "created_at": "2026-12-29 09:00",
    },
    {
        "kind": "other",
        "detail": "must not print",
        "actor": "nobody",
        "created_at": "2026-12-28 08:00",
    },
]


class FakeStore:
    def __init__(self, batch: Entry | None, events: list[Entry]) -> None:
        self._batch = batch
        self._events = events

    def get_batch(self, batch_id: int) -> Entry | None:
        return self._batch

    def count_events(self, batch_id: int) -> int:
        return len(self._events)

    def list_events(self, batch_id: int, limit: int) -> list[Entry]:
        return self._events[:limit]


def sheet(batch: Entry | None, events: list[Entry]) -> bytes | None:
    page = AcceptanceDecisionsPrintPagesMixin()
    page.store = FakeStore(batch, events)
    return cast("bytes | None", page.acceptance_decisions_print_page(42))


BATCH: Entry = {"name": "Batch <A> & B", "archived_at": None, "archived_by": None}


class BatchEventPrintPageGoldenTest(unittest.TestCase):
    def test_populated_sheet_is_byte_identical(self) -> None:
        self.assertEqual(sheet(BATCH, EVENTS), POPULATED.encode())

    def test_empty_sheet_is_byte_identical(self) -> None:
        self.assertEqual(sheet(BATCH, []), EMPTY.encode())

    def test_archived_sheet_is_byte_identical(self) -> None:
        batch = dict(BATCH, archived_at="2026-12-01 12:00", archived_by="ops <admin>")
        self.assertEqual(sheet(batch, EVENTS), ARCHIVED.encode())

    def test_missing_batch_prints_nothing(self) -> None:
        self.assertIsNone(sheet(None, EVENTS))


POPULATED = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">\n<ti'
    "tle>Printable acceptance decisions — Batch &lt;A&gt; &amp; B</ti"
    "tle>\n<style>\nbody{font-family:system-ui,sans-serif;margin:2rem a"
    "uto;max-width:56rem;\npadding:0 1rem;line-height:1.45;color:#1a1a"
    "1a}\ntable{border-collapse:collapse;margin:.6rem 0;width:100%}\ntd"
    ",th{border:1px solid #bbb;padding:.3rem .55rem;text-align:left}\n"
    ".sign{margin-top:2.5rem;display:flex;gap:3rem}\n.sign div{flex:1;"
    "border-top:1px solid #1a1a1a;padding-top:.3rem}\n@media print{\n.n"
    "o-print{display:none}\nbody{margin:0;max-width:none}\n}\n</style></"
    'head><body>\n<p class="no-print"><a href="/batch/42">Back to batc'
    'h</a>\n<a href="/batch/42/acceptance-decisions.csv">Download acce'
    "ptance\ndecisions as CSV</a>\nUse your browser's print command for"
    " a paper or PDF copy; this line\ndoes not print.</p>\n<h1>Printabl"
    "e acceptance decisions — Batch &lt;A&gt; &amp; B</h1>\n<p>Accepta"
    "nce decisions 2. Median acceptance decisio"
    "ns per actor: 1.00 (the middle\nrecorded a"
    "cceptance count per named actor in this ba"
    "tch, each such\nactor weighted equally; NIS"
    "T/SEMATECH e-Handbook 1.3.5.1, no\ntypical "
    "acceptance count imposed). Every recorded\n"
    "decision to accept a single labe"
    "l as final, newest first, including\none later undone; the accept"
    "ed singles register lists the standing\nones only. The same recor"
    "ded decisions as the batch screen's event\nlog, read now; printin"
    "g it accepts and undoes nothing.</p>\n<table><tr><th>Decision (as"
    " recorded)</th>\n<th>Accepted by</th><th>When</th></tr><tr><td di"
    'r="auto">task &lt;7&gt; &amp; &quot;quoted&quot; — café</td><td '
    'dir="auto">سارة &lt;lead&gt;</td><td>2026-12-30 10:00</td></tr><'
    'tr><td dir="auto">not recorded</td><td dir="auto">not recorded</'
    'td><td>2026-12-29 09:00</td></tr></table>\n<div class="sign"><div'
    ">Prepared by / date</div>\n<div>Reviewed by / date</div></div>\n</"
    "body></html>"
)

EMPTY = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">\n<ti'
    "tle>Printable acceptance decisions — Batch &lt;A&gt; &amp; B</ti"
    "tle>\n<style>\nbody{font-family:system-ui,sans-serif;margin:2rem a"
    "uto;max-width:56rem;\npadding:0 1rem;line-height:1.45;color:#1a1a"
    "1a}\ntable{border-collapse:collapse;margin:.6rem 0;width:100%}\ntd"
    ",th{border:1px solid #bbb;padding:.3rem .55rem;text-align:left}\n"
    ".sign{margin-top:2.5rem;display:flex;gap:3rem}\n.sign div{flex:1;"
    "border-top:1px solid #1a1a1a;padding-top:.3rem}\n@media print{\n.n"
    "o-print{display:none}\nbody{margin:0;max-width:none}\n}\n</style></"
    'head><body>\n<p class="no-print"><a href="/batch/42">Back to batc'
    'h</a>\n<a href="/batch/42/acceptance-decisions.csv">Download acce'
    "ptance\ndecisions as CSV</a>\nUse your browser's print command for"
    " a paper or PDF copy; this line\ndoes not print.</p>\n<h1>Printabl"
    "e acceptance decisions — Batch &lt;A&gt; &amp; B</h1>\n<p>Accepta"
    "nce decisions 0. Median acceptance decisio"
    "ns per actor: undefined (the middle\nrecor"
    "ded acceptance count per named actor in th"
    "is batch, each such\nactor weighted equally"
    "; NIST/SEMATECH e-Handbook 1.3.5.1, no\ntyp"
    "ical acceptance count imposed). Every reco"
    "rded\ndecision to accept a single labe"
    "l as final, newest first, including\none later undone; the accept"
    "ed singles register lists the standing\nones only. The same recor"
    "ded decisions as the batch screen's event\nlog, read now; printin"
    "g it accepts and undoes nothing.</p>\n<table><tr><th>Decision (as"
    " recorded)</th>\n<th>Accepted by</th><th>When</th></tr><tr><td co"
    'lspan="3">No single label has been accepted in this batch.</td><'
    '/tr></table>\n<div class="sign"><div>Prepared by / date</div>\n<di'
    "v>Reviewed by / date</div></div>\n</body></html>"
)

ARCHIVED = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">\n<ti'
    "tle>Printable acceptance decisions — Batch &lt;A&gt; &amp; B</ti"
    "tle>\n<style>\nbody{font-family:system-ui,sans-serif;margin:2rem a"
    "uto;max-width:56rem;\npadding:0 1rem;line-height:1.45;color:#1a1a"
    "1a}\ntable{border-collapse:collapse;margin:.6rem 0;width:100%}\ntd"
    ",th{border:1px solid #bbb;padding:.3rem .55rem;text-align:left}\n"
    ".sign{margin-top:2.5rem;display:flex;gap:3rem}\n.sign div{flex:1;"
    "border-top:1px solid #1a1a1a;padding-top:.3rem}\n@media print{\n.n"
    "o-print{display:none}\nbody{margin:0;max-width:none}\n}\n</style></"
    'head><body>\n<p class="no-print"><a href="/batch/42">Back to batc'
    'h</a>\n<a href="/batch/42/acceptance-decisions.csv">Download acce'
    "ptance\ndecisions as CSV</a>\nUse your browser's print command for"
    " a paper or PDF copy; this line\ndoes not print.</p>\n<h1>Printabl"
    "e acceptance decisions — Batch &lt;A&gt; &amp; B</h1>\n<p><strong"
    ">Archived</strong> at 2026-12-01 12:00 by ops &lt;admin&gt;: thi"
    "s batch is read-only, and its acceptance decisions print as reco"
    "rded.</p><p>Acceptance decisions 2. Median"
    " acceptance decisions per actor: 1.00 (th"
    "e middle\nrecorded acceptance count per nam"
    "ed actor in this batch, each such\nactor we"
    "ighted equally; NIST/SEMATECH e-Handbook 1"
    ".3.5.1, no\ntypical acceptance count impose"
    "d). Every recorded\ndecision to a"
    "ccept a single label as final, newest first, including\none later"
    " undone; the accepted singles register lists the standing\nones o"
    "nly. The same recorded decisions as the batch screen's event\nlog"
    ", read now; printing it accepts and undoes nothing.</p>\n<table><"
    "tr><th>Decision (as recorded)</th>\n<th>Accepted by</th><th>When<"
    '/th></tr><tr><td dir="auto">task &lt;7&gt; &amp; &quot;quoted&qu'
    'ot; — café</td><td dir="auto">سارة &lt;lead&gt;</td><td>2026-12-'
    '30 10:00</td></tr><tr><td dir="auto">not recorded</td><td dir="a'
    'uto">not recorded</td><td>2026-12-29 09:00</td></tr></table>\n<di'
    'v class="sign"><div>Prepared by / date</div>\n<div>Reviewed by / '
    "date</div></div>\n</body></html>"
)
