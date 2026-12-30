"""Golden text for the shared all-batch decision print page (4164).

The rework-note and withdrawn-label decision sheets print through
``all_batch_decision_print_page``; these bytes are both sheets
exactly as they printed before the unification (populated with
markup, Arabic text and unrecorded detail/actor, and empty), so
any drift in the shared scaffolding fails here.

Medians by hand: REWORK batches Alpha and Beta once each,
counts [1, 1], median (1+1)/2 = 1.00 per batch;
named actors: the named lead once, one unrecorded outside, counts
[1], median 1.00 per actor. WITHDRAWN likewise: Gamma and
Delta once each [1, 1] -> 1.00; named lead once [1] -> 1.00.
Empty sheets: no batch and no named actor, both undefined.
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
    ">\n<h1>Printable rework-note decisions</h1>"
    "\n<p>Decisions 2. Median rework-note decisi"
    "ons per batch: 1.00\n(the middle recorded r"
    "ework-note edit decision\ncount per batch n"
    "amed in this register, each such\nbatch wei"
    "ghted equally; NIST/SEMATECH e-Handbook\n1."
    "3.5.1, no typical decision count imposed)."
    "\nMedian rework-note decisions per actor ac"
    "ross batches: 1.00\n(the middle recorded de"
    "cision count per named actor,\neach such ac"
    "tor weighted equally; a decision with no\nr"
    "ecorded actor stays outside). Each entry\nn"
    "ames the batch as recorded now, the record"
    "ed deta"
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
    ">\n<h1>Printable rework-note decisions</h1>"
    "\n<p>Decisions 0. Median rework-note decisi"
    "ons per batch: undefined\n(the middle recor"
    "ded rework-note edit decision\ncount per ba"
    "tch named in this register, each such\nbatc"
    "h weighted equally; NIST/SEMATECH e-Handbo"
    "ok\n1.3.5.1, no typical decision count impo"
    "sed).\nMedian rework-note decisions per act"
    "or across batches: undefined\n(the middle r"
    "ecorded decision count per named actor,\nea"
    "ch such actor weighted equally; a decision"
    " with no\nrecorded actor stays outside). Ea"
    "ch entry\nnames the batch as recorded now, "
    "the recorded deta"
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
    "p>Decisions 2. Median withdrawn-label deci"
    "sions per batch: 1.00\n(the middle recorded"
    " withdrawal decision count per batch named"
    "\nin this register, each such batch weighte"
    "d equally;\nNIST/SEMATECH e-Handbook 1.3.5."
    "1, no typical decision count\nimposed).\nMed"
    "ian withdrawn-label decisions per actor ac"
    "ross batches: 1.00\n(the middle recorded wi"
    "thdrawn-label decision count per named\nact"
    "or across batches, each such actor weighte"
    "d equally; a\ndecision with no recorded act"
    "or stays outside). Each entry names the ba"
    "tch as\nrecorded now, t"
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
    "p>Decisions 0. Median withdrawn-label deci"
    "sions per batch: undefined\n(the middle rec"
    "orded withdrawal decision count per batch "
    "named\nin this register, each such batch we"
    "ighted equally;\nNIST/SEMATECH e-Handbook 1"
    ".3.5.1, no typical decision count\nimposed)"
    ".\nMedian withdrawn-label decisions per act"
    "or across batches: undefined\n(the middle r"
    "ecorded withdrawn-label decision count per"
    " named\nactor across batches, each such act"
    "or weighted equally; a\ndecision with no re"
    "corded actor stays outside). Each entry na"
    "mes the batch as\nrecorded now, t"
    "he recorded detail, and who withdrew the label,\nnewest first"
    ", read now; a withdrawn answer stays in history and\nprinting"
    " it withdraws nothing.</p>\n<table><tr><th>Batch</th><th>Deta"
    "il (as recorded)</th>\n<th>Withdrawn by</th><th>When</th></tr"
    '><tr><td colspan="4">No label withdrawal has been recorded.<'
    '/td></tr></table>\n<div class="sign"><div>Prepared by / date<'
    "/div>\n<div>Reviewed by / date</div></div>\n</body></html>"
)
