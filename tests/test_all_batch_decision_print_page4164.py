"""Golden text for the shared all-batch decision print page (4164).

The rework-note and withdrawn-label decision sheets print through
``all_batch_decision_print_page``; these bytes are both sheets
exactly as they printed before the unification (populated with
markup, Arabic text and unrecorded detail/actor, and empty), so
any drift in the shared scaffolding fails here.
"""

import unittest
from typing import cast

from labelward.pages.all_rework_note_decisions_print import (
    AllReworkNoteDecisionsPrintPagesMixin4038,
)
from labelward.pages.all_withdrawn_label_decisions_print import (
    AllWithdrawnLabelDecisionsPrintPagesMixin4014,
)

REWORK: list[dict[str, str | None]] = [
    {
        "batch_name": "Alpha <A> & B",
        "detail": 'note <7> & "quoted" — café',
        "actor": "سارة <lead>",
        "created_at": "2026-12-30 10:00",
    },
    {
        "batch_name": "Beta",
        "detail": None,
        "actor": None,
        "created_at": "2026-12-29 09:00",
    },
]
WITHDRAWN: list[dict[str, str | None]] = [
    {
        "batch_name": "Gamma <G> & H",
        "detail": 'label <3> & "quoted" — café',
        "actor": "ليلى <lead>",
        "created_at": "2026-12-30 11:00",
    },
    {
        "batch_name": "Delta",
        "detail": None,
        "actor": None,
        "created_at": "2026-12-29 08:00",
    },
]


class ReworkStore:
    def __init__(self, entries: list[dict[str, str | None]]) -> None:
        self._entries = entries

    def list_rework_note_decision_events4038(self) -> list[dict[str, str | None]]:
        return self._entries


class WithdrawnStore:
    def __init__(self, entries: list[dict[str, str | None]]) -> None:
        self._entries = entries

    def list_withdrawn_label_decision_events4014(self) -> list[dict[str, str | None]]:
        return self._entries


def rework_sheet(entries: list[dict[str, str | None]]) -> bytes:
    page = AllReworkNoteDecisionsPrintPagesMixin4038()
    page.store = ReworkStore(entries)
    return cast(bytes, page.all_rework_note_decisions_print_page4038())


def withdrawn_sheet(entries: list[dict[str, str | None]]) -> bytes:
    page = AllWithdrawnLabelDecisionsPrintPagesMixin4014()
    page.store = WithdrawnStore(entries)
    return cast(bytes, page.all_withdrawn_label_decisions_print_page4014())


class AllBatchDecisionPrintPageGoldenTest(unittest.TestCase):
    def test_rework_populated_sheet_is_byte_identical(self) -> None:
        self.assertEqual(rework_sheet(REWORK), REWORK_POPULATED.encode())

    def test_rework_empty_sheet_is_byte_identical(self) -> None:
        self.assertEqual(rework_sheet([]), REWORK_EMPTY.encode())

    def test_withdrawn_populated_sheet_is_byte_identical(self) -> None:
        self.assertEqual(withdrawn_sheet(WITHDRAWN), WITHDRAWN_POPULATED.encode())

    def test_withdrawn_empty_sheet_is_byte_identical(self) -> None:
        self.assertEqual(withdrawn_sheet([]), WITHDRAWN_EMPTY.encode())


REWORK_POPULATED = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">'
    "\n<title>Printable rework-note decisions</title>\n<style>\nbody"
    "{font-family:system-ui,sans-serif;margin:2rem auto;max-width"
    ":56rem;\npadding:0 1rem;line-height:1.45;color:#1a1a1a}\ntable"
    "{border-collapse:collapse;margin:.6rem 0;width:100%}\ntd,th{b"
    "order:1px solid #bbb;padding:.3rem .55rem;text-align:left}\n."
    "sign{margin-top:2.5rem;display:flex;gap:3rem}\n.sign div{flex"
    ":1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@media pr"
    "int{\n.no-print{display:none}\nbody{margin:0;max-width:none}\n}"
    '\n</style></head><body>\n<p class="no-print"><a href="/">Back '
    'to batches</a>\n<a href="/rework-note-decisions.csv">Download'
    " rework-note\ndecisions as CSV</a>\nUse your browser's print c"
    "ommand for a paper or PDF copy; this line\ndoes not print.</p"
    ">\n<h1>Printable rework-note decisions</h1>\n<p>Decisions 2. E"
    "ach entry\nnames the batch as recorded now, the recorded deta"
    "il with the note\nbefore and after, and who edited it, newest"
    " first, read now;\nprinting it edits no note.</p>\n<table><tr>"
    "<th>Batch</th>\n<th>Detail (as recorded)</th><th>By</th><th>W"
    'hen</th></tr><tr><td dir="auto">Alpha &lt;A&gt; &amp; B</td>'
    '<td dir="auto">note &lt;7&gt; &amp; &quot;quoted&quot; — caf'
    'é</td><td dir="auto">سارة &lt;lead&gt;</td><td>2026-12-30 10'
    ':00</td></tr><tr><td dir="auto">Beta</td><td dir="auto">not '
    'recorded</td><td dir="auto">not recorded</td><td>2026-12-29 '
    '09:00</td></tr></table>\n<div class="sign"><div>Prepared by /'
    " date</div>\n<div>Reviewed by / date</div></div>\n</body></htm"
    "l>"
)


REWORK_EMPTY = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">'
    "\n<title>Printable rework-note decisions</title>\n<style>\nbody"
    "{font-family:system-ui,sans-serif;margin:2rem auto;max-width"
    ":56rem;\npadding:0 1rem;line-height:1.45;color:#1a1a1a}\ntable"
    "{border-collapse:collapse;margin:.6rem 0;width:100%}\ntd,th{b"
    "order:1px solid #bbb;padding:.3rem .55rem;text-align:left}\n."
    "sign{margin-top:2.5rem;display:flex;gap:3rem}\n.sign div{flex"
    ":1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@media pr"
    "int{\n.no-print{display:none}\nbody{margin:0;max-width:none}\n}"
    '\n</style></head><body>\n<p class="no-print"><a href="/">Back '
    'to batches</a>\n<a href="/rework-note-decisions.csv">Download'
    " rework-note\ndecisions as CSV</a>\nUse your browser's print c"
    "ommand for a paper or PDF copy; this line\ndoes not print.</p"
    ">\n<h1>Printable rework-note decisions</h1>\n<p>Decisions 0. E"
    "ach entry\nnames the batch as recorded now, the recorded deta"
    "il with the note\nbefore and after, and who edited it, newest"
    " first, read now;\nprinting it edits no note.</p>\n<table><tr>"
    "<th>Batch</th>\n<th>Detail (as recorded)</th><th>By</th><th>W"
    'hen</th></tr><tr><td colspan="4">No rework note edit has bee'
    'n recorded.</td></tr></table>\n<div class="sign"><div>Prepare'
    "d by / date</div>\n<div>Reviewed by / date</div></div>\n</body"
    "></html>"
)


WITHDRAWN_POPULATED = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">'
    "\n<title>Printable withdrawn-label decisions</title>\n<style>\n"
    "body{font-family:system-ui,sans-serif;margin:2rem auto;max-w"
    "idth:56rem;\npadding:0 1rem;line-height:1.45;color:#1a1a1a}\nt"
    "able{border-collapse:collapse;margin:.6rem 0;width:100%}\ntd,"
    "th{border:1px solid #bbb;padding:.3rem .55rem;text-align:lef"
    "t}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}\n.sign div{"
    "flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@medi"
    "a print{\n.no-print{display:none}\nbody{margin:0;max-width:non"
    'e}\n}\n</style></head><body>\n<p class="no-print"><a href="/">B'
    'ack to batches</a>\n<a href="/withdrawn-label-decisions.csv">'
    "Download withdrawn-label\ndecisions as CSV</a>\nUse your brows"
    "er's print command for a paper or PDF copy; this line\ndoes n"
    "ot print.</p>\n<h1>Printable withdrawn-label decisions</h1>\n<"
    "p>Decisions 2. Each entry names the batch as\nrecorded now, t"
    "he recorded detail, and who withdrew the label,\nnewest first"
    ", read now; a withdrawn answer stays in history and\nprinting"
    " it withdraws nothing.</p>\n<table><tr><th>Batch</th><th>Deta"
    "il (as recorded)</th>\n<th>Withdrawn by</th><th>When</th></tr"
    '><tr><td dir="auto">Gamma &lt;G&gt; &amp; H</td><td dir="aut'
    'o">label &lt;3&gt; &amp; &quot;quoted&quot; — café</td><td d'
    'ir="auto">ليلى &lt;lead&gt;</td><td>2026-12-30 11:00</td></t'
    'r><tr><td dir="auto">Delta</td><td dir="auto">not recorded</'
    'td><td dir="auto">not recorded</td><td>2026-12-29 08:00</td>'
    '</tr></table>\n<div class="sign"><div>Prepared by / date</div'
    ">\n<div>Reviewed by / date</div></div>\n</body></html>"
)


WITHDRAWN_EMPTY = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">'
    "\n<title>Printable withdrawn-label decisions</title>\n<style>\n"
    "body{font-family:system-ui,sans-serif;margin:2rem auto;max-w"
    "idth:56rem;\npadding:0 1rem;line-height:1.45;color:#1a1a1a}\nt"
    "able{border-collapse:collapse;margin:.6rem 0;width:100%}\ntd,"
    "th{border:1px solid #bbb;padding:.3rem .55rem;text-align:lef"
    "t}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}\n.sign div{"
    "flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@medi"
    "a print{\n.no-print{display:none}\nbody{margin:0;max-width:non"
    'e}\n}\n</style></head><body>\n<p class="no-print"><a href="/">B'
    'ack to batches</a>\n<a href="/withdrawn-label-decisions.csv">'
    "Download withdrawn-label\ndecisions as CSV</a>\nUse your brows"
    "er's print command for a paper or PDF copy; this line\ndoes n"
    "ot print.</p>\n<h1>Printable withdrawn-label decisions</h1>\n<"
    "p>Decisions 0. Each entry names the batch as\nrecorded now, t"
    "he recorded detail, and who withdrew the label,\nnewest first"
    ", read now; a withdrawn answer stays in history and\nprinting"
    " it withdraws nothing.</p>\n<table><tr><th>Batch</th><th>Deta"
    "il (as recorded)</th>\n<th>Withdrawn by</th><th>When</th></tr"
    '><tr><td colspan="4">No label withdrawal has been recorded.<'
    '/td></tr></table>\n<div class="sign"><div>Prepared by / date<'
    "/div>\n<div>Reviewed by / date</div></div>\n</body></html>"
)
