"""Golden text for the shared correction decision print page (4196).

The client feedback, delivery checklist, and quality gate decision
sheets print through ``correction_decision_print_page``; these
bytes are all three sheets exactly as they printed before the
unification (populated with one corrected, one withdrawn, and one
restored entry carrying markup and Arabic text, and empty), so any
drift in the shared scaffolding fails here.
"""

import unittest
from typing import cast

from labelward.pages.client_feedback_decisions_print import (
    ClientFeedbackDecisionsPrintPagesMixin,
)
from labelward.pages.delivery_checklist_decisions_print import (
    DeliveryChecklistDecisionsPrintPagesMixin,
)
from labelward.pages.quality_gate_decisions_print import (
    QualityGateDecisionsPrintPagesMixin,
)

FEEDBACK = [
    {
        "batch_name": "Alpha <A> & B",
        "reference": 'ref <7> & "quoted" — café',
        "old_value": "fix <this>",
        "new_value": "fixed & checked",
        "reason": "client <asked> & confirmed",
        "actor": "سارة <lead>",
        "created_at": "2026-12-30 10:00",
    },
    {
        "batch_name": "Beta",
        "reference": "ref-2",
        "old_value": "standing",
        "new_value": "withdrawn",
        "reason": "duplicate",
        "actor": "Omar",
        "created_at": "2026-12-29 09:00",
    },
    {
        "batch_name": "Gamma",
        "reference": "ref-3",
        "old_value": "withdrawn",
        "new_value": "standing",
        "reason": "still valid",
        "actor": "ليلى",
        "created_at": "2026-12-28 08:00",
    },
]
CHECKLIST = [
    {**{k: v for k, v in e.items() if k != "reference"}, "item": e["reference"]}
    for e in FEEDBACK
]
GATE = [
    {**{k: v for k, v in e.items() if k != "reference"}, "basis": e["reference"]}
    for e in FEEDBACK
]


class FeedbackStore:
    def __init__(self, entries: list[dict[str, str]]) -> None:
        self._entries = entries

    def list_client_feedback_decision_events(self) -> list[dict[str, str]]:
        return self._entries


class ChecklistStore:
    def __init__(self, entries: list[dict[str, str]]) -> None:
        self._entries = entries

    def list_delivery_checklist_decision_events(self) -> list[dict[str, str]]:
        return self._entries


class GateStore:
    def __init__(self, entries: list[dict[str, str]]) -> None:
        self._entries = entries

    def list_quality_gate_decision_events(self) -> list[dict[str, str]]:
        return self._entries


def feedback_sheet(entries: list[dict[str, str]]) -> bytes:
    page = ClientFeedbackDecisionsPrintPagesMixin()
    page.store = FeedbackStore(entries)
    return cast(bytes, page.client_feedback_decisions_print_page())


def checklist_sheet(entries: list[dict[str, str]]) -> bytes:
    page = DeliveryChecklistDecisionsPrintPagesMixin()
    page.store = ChecklistStore(entries)
    return cast(bytes, page.delivery_checklist_decisions_print_page())


def gate_sheet(entries: list[dict[str, str]]) -> bytes:
    page = QualityGateDecisionsPrintPagesMixin()
    page.store = GateStore(entries)
    return cast(bytes, page.quality_gate_decisions_print_page())


class CorrectionDecisionPrintPageGoldenTest(unittest.TestCase):
    def test_feedback_populated_sheet_is_byte_identical(self) -> None:
        self.assertEqual(feedback_sheet(FEEDBACK), FEEDBACK_POPULATED.encode())

    def test_feedback_empty_sheet_is_byte_identical(self) -> None:
        self.assertEqual(feedback_sheet([]), FEEDBACK_EMPTY.encode())

    def test_checklist_populated_sheet_is_byte_identical(self) -> None:
        self.assertEqual(checklist_sheet(CHECKLIST), CHECKLIST_POPULATED.encode())

    def test_checklist_empty_sheet_is_byte_identical(self) -> None:
        self.assertEqual(checklist_sheet([]), CHECKLIST_EMPTY.encode())

    def test_gate_populated_sheet_is_byte_identical(self) -> None:
        self.assertEqual(gate_sheet(GATE), GATE_POPULATED.encode())

    def test_gate_empty_sheet_is_byte_identical(self) -> None:
        self.assertEqual(gate_sheet([]), GATE_EMPTY.encode())


# Hand: Alpha, Beta, and Gamma record one decision each (counts
# 1, 1, 1, median 1.00 per batch); the three named actors record
# one each (counts 1, 1, 1, median 1.00 per actor). Empty is
# undefined for both, never zero.
FEEDBACK_POPULATED = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">'
    "\n<title>Printable client feedback decisions</title>\n<style>\n"
    "body{font-family:system-ui,sans-serif;margin:2rem auto;max-w"
    "idth:56rem;\npadding:0 1rem;line-height:1.45;color:#1a1a1a}\nt"
    "able{border-collapse:collapse;margin:.6rem 0;width:100%}\ntd,"
    "th{border:1px solid #bbb;padding:.3rem .55rem;text-align:lef"
    "t}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}\n.sign div{"
    "flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@medi"
    "a print{\n.no-print{display:none}\nbody{margin:0;max-width:non"
    'e}\n}\n</style></head><body>\n<p class="no-print"><a href="/">B'
    'ack to batches</a>\n<a href="/client-feedback/decisions.csv">'
    "Download client feedback\ndecisions as CSV</a>\nUse your brows"
    "er's print command for a paper or PDF copy; this line\ndoes n"
    "ot print.</p>\n<h1>Printable client feedback decisions</h1>\n<"
    "p>Decisions 3. Corrected 1.\nWithdrawn 1. Restored 1. Median "
    "client feedback decisions per batch: 1.00\n(the middle recorded\n"
    "correction/withdrawal/restore decision count per batch named\n"
    "in this register, each such batch weighted equally;\n"
    "NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count\n"
    "imposed). Median client feedback decisions per actor across "
    "batches: 1.00\n(the middle recorded correction/withdrawal/restore "
    "decision\ncount per named actor across batches, each such actor "
    "weighted\nequally; NIST/SEMATECH e-Handbook 1.3.5.1, a decision "
    "with no\nrecorded actor outside and no typical decision count "
    "imposed).\nEach entry names the\nbatch and the feedback reference "
    "as recorded n"
    "ow, with the old and\nnew values, the reason, and who decided"
    ", newest first, read now;\nprinting it changes nothing.</p>\n<"
    "table><tr><th>Action</th><th>Batch</th><th>Reference</th>\n<t"
    "h>Change (as recorded)</th><th>Reason</th><th>By</th>\n<th>Wh"
    'en</th></tr><tr><td>corrected</td><td dir="auto">Alpha &lt;A'
    '&gt; &amp; B</td><td dir="auto">ref &lt;7&gt; &amp; &quot;qu'
    'oted&quot; — café</td><td dir="auto">fix &lt;this&gt; -&gt; '
    'fixed &amp; checked</td><td dir="auto">client &lt;asked&gt; '
    '&amp; confirmed</td><td dir="auto">سارة &lt;lead&gt;</td><td'
    '>2026-12-30 10:00</td></tr><tr><td>withdrawn</td><td dir="au'
    'to">Beta</td><td dir="auto">ref-2</td><td dir="auto">standin'
    'g -&gt; withdrawn</td><td dir="auto">duplicate</td><td dir="'
    'auto">Omar</td><td>2026-12-29 09:00</td></tr><tr><td>restore'
    'd</td><td dir="auto">Gamma</td><td dir="auto">ref-3</td><td '
    'dir="auto">withdrawn -&gt; standing</td><td dir="auto">still'
    ' valid</td><td dir="auto">ليلى</td><td>2026-12-28 08:00</td>'
    '</tr></table>\n<div class="sign"><div>Prepared by / date</div'
    ">\n<div>Reviewed by / date</div></div>\n</body></html>"
)
FEEDBACK_EMPTY = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">'
    "\n<title>Printable client feedback decisions</title>\n<style>\n"
    "body{font-family:system-ui,sans-serif;margin:2rem auto;max-w"
    "idth:56rem;\npadding:0 1rem;line-height:1.45;color:#1a1a1a}\nt"
    "able{border-collapse:collapse;margin:.6rem 0;width:100%}\ntd,"
    "th{border:1px solid #bbb;padding:.3rem .55rem;text-align:lef"
    "t}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}\n.sign div{"
    "flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@medi"
    "a print{\n.no-print{display:none}\nbody{margin:0;max-width:non"
    'e}\n}\n</style></head><body>\n<p class="no-print"><a href="/">B'
    'ack to batches</a>\n<a href="/client-feedback/decisions.csv">'
    "Download client feedback\ndecisions as CSV</a>\nUse your brows"
    "er's print command for a paper or PDF copy; this line\ndoes n"
    "ot print.</p>\n<h1>Printable client feedback decisions</h1>\n<"
    "p>Decisions 0. Corrected 0.\nWithdrawn 0. Restored 0. Median "
    "client feedback decisions per batch: undefined\n(the middle "
    "recorded\ncorrection/withdrawal/restore decision count per batch "
    "named\nin this register, each such batch weighted equally;\n"
    "NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count\n"
    "imposed). Median client feedback decisions per actor across "
    "batches: undefined\n(the middle recorded correction/withdrawal/"
    "restore decision\ncount per named actor across batches, each such "
    "actor weighted\nequally; NIST/SEMATECH e-Handbook 1.3.5.1, a "
    "decision with no\nrecorded actor outside and no typical decision "
    "count imposed).\nEach entry names the\nbatch and the feedback "
    "reference as recorded n"
    "ow, with the old and\nnew values, the reason, and who decided"
    ", newest first, read now;\nprinting it changes nothing.</p>\n<"
    "table><tr><th>Action</th><th>Batch</th><th>Reference</th>\n<t"
    "h>Change (as recorded)</th><th>Reason</th><th>By</th>\n<th>Wh"
    'en</th></tr><tr><td colspan="7">No client feedback decision '
    'has been recorded.</td></tr></table>\n<div class="sign"><div>'
    "Prepared by / date</div>\n<div>Reviewed by / date</div></div>"
    "\n</body></html>"
)
CHECKLIST_POPULATED = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">'
    "\n<title>Printable delivery checklist decisions</title>\n<styl"
    "e>\nbody{font-family:system-ui,sans-serif;margin:2rem auto;ma"
    "x-width:56rem;\npadding:0 1rem;line-height:1.45;color:#1a1a1a"
    "}\ntable{border-collapse:collapse;margin:.6rem 0;width:100%}\n"
    "td,th{border:1px solid #bbb;padding:.3rem .55rem;text-align:"
    "left}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}\n.sign d"
    "iv{flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@m"
    "edia print{\n.no-print{display:none}\nbody{margin:0;max-width:"
    'none}\n}\n</style></head><body>\n<p class="no-print"><a href="/'
    '">Back to batches</a>\n<a href="/delivery-checklist/decisions'
    '.csv">Download delivery\nchecklist decisions as CSV</a>\nUse y'
    "our browser's print command for a paper or PDF copy; this li"
    "ne\ndoes not print.</p>\n<h1>Printable delivery checklist deci"
    "sions</h1>\n<p>Decisions 3. Corrected 1.\nWithdrawn 1. Restore"
    "d 1. Median delivery checklist decisions per batch: 1.00\n(th"
    "e middle recorded delivery checklist decision count per batc"
    "h\nnamed in this register, each such batch weighted equally;\n"
    "NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count\n"
    "imposed).\nMedian delivery checklist decisions per actor acro"
    "ss batches: 1.00\n(the middle recorded delivery checklist dec"
    "ision count per named\nactor across batches, each such actor "
    "weighted equally; a\ndecision with no recorded actor stays ou"
    "tside). Each entry names the\nbatch and the item as recorded "
    "now"
    ", with the old and new values,\nthe reason, and who decided, "
    "newest first, read now; printing it\nchanges nothing.</p>\n<ta"
    "ble><tr><th>Action</th><th>Batch</th><th>Item</th>\n<th>Chang"
    "e (as recorded)</th><th>Reason</th><th>By</th>\n<th>When</th>"
    '</tr><tr><td>corrected</td><td dir="auto">Alpha &lt;A&gt; &a'
    'mp; B</td><td dir="auto">ref &lt;7&gt; &amp; &quot;quoted&qu'
    'ot; — café</td><td dir="auto">fix &lt;this&gt; -&gt; fixed &'
    'amp; checked</td><td dir="auto">client &lt;asked&gt; &amp; c'
    'onfirmed</td><td dir="auto">سارة &lt;lead&gt;</td><td>2026-1'
    '2-30 10:00</td></tr><tr><td>withdrawn</td><td dir="auto">Bet'
    'a</td><td dir="auto">ref-2</td><td dir="auto">standing -&gt;'
    ' withdrawn</td><td dir="auto">duplicate</td><td dir="auto">O'
    "mar</td><td>2026-12-29 09:00</td></tr><tr><td>restored</td><"
    'td dir="auto">Gamma</td><td dir="auto">ref-3</td><td dir="au'
    'to">withdrawn -&gt; standing</td><td dir="auto">still valid<'
    '/td><td dir="auto">ليلى</td><td>2026-12-28 08:00</td></tr></'
    'table>\n<div class="sign"><div>Prepared by / date</div>\n<div>'
    "Reviewed by / date</div></div>\n</body></html>"
)
CHECKLIST_EMPTY = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">'
    "\n<title>Printable delivery checklist decisions</title>\n<styl"
    "e>\nbody{font-family:system-ui,sans-serif;margin:2rem auto;ma"
    "x-width:56rem;\npadding:0 1rem;line-height:1.45;color:#1a1a1a"
    "}\ntable{border-collapse:collapse;margin:.6rem 0;width:100%}\n"
    "td,th{border:1px solid #bbb;padding:.3rem .55rem;text-align:"
    "left}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}\n.sign d"
    "iv{flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@m"
    "edia print{\n.no-print{display:none}\nbody{margin:0;max-width:"
    'none}\n}\n</style></head><body>\n<p class="no-print"><a href="/'
    '">Back to batches</a>\n<a href="/delivery-checklist/decisions'
    '.csv">Download delivery\nchecklist decisions as CSV</a>\nUse y'
    "our browser's print command for a paper or PDF copy; this li"
    "ne\ndoes not print.</p>\n<h1>Printable delivery checklist deci"
    "sions</h1>\n<p>Decisions 0. Corrected 0.\nWithdrawn 0. Restore"
    "d 0. Median delivery checklist decisions per batch: undefine"
    "d\n(the middle recorded delivery checklist decision count per"
    " batch\nnamed in this register, each such batch weighted equa"
    "lly;\nNIST/SEMATECH e-Handbook 1.3.5.1, no typical decision c"
    "ount\nimposed).\nMedian delivery checklist decisions per actor"
    " across batches: undefined\n(the middle recorded delivery che"
    "cklist decision count per named\nactor across batches, each s"
    "uch actor weighted equally; a\ndecision with no recorded acto"
    "r stays outside). Each entry names the\nbatch and the item as"
    " recorded now"
    ", with the old and new values,\nthe reason, and who decided, "
    "newest first, read now; printing it\nchanges nothing.</p>\n<ta"
    "ble><tr><th>Action</th><th>Batch</th><th>Item</th>\n<th>Chang"
    "e (as recorded)</th><th>Reason</th><th>By</th>\n<th>When</th>"
    '</tr><tr><td colspan="7">No delivery checklist decision has '
    'been recorded.</td></tr></table>\n<div class="sign"><div>Prep'
    "ared by / date</div>\n<div>Reviewed by / date</div></div>\n</b"
    "ody></html>"
)
GATE_POPULATED = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">'
    "\n<title>Printable quality gate decisions</title>\n<style>\nbod"
    "y{font-family:system-ui,sans-serif;margin:2rem auto;max-widt"
    "h:56rem;\npadding:0 1rem;line-height:1.45;color:#1a1a1a}\ntabl"
    "e{border-collapse:collapse;margin:.6rem 0;width:100%}\ntd,th{"
    "border:1px solid #bbb;padding:.3rem .55rem;text-align:left}\n"
    ".sign{margin-top:2.5rem;display:flex;gap:3rem}\n.sign div{fle"
    "x:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@media p"
    "rint{\n.no-print{display:none}\nbody{margin:0;max-width:none}\n"
    '}\n</style></head><body>\n<p class="no-print"><a href="/">Back'
    ' to batches</a>\n<a href="/quality-gate/decisions.csv">Downlo'
    "ad quality gate\ndecisions as CSV</a>\nUse your browser's prin"
    "t command for a paper or PDF copy; this line\ndoes not print."
    "</p>\n<h1>Printable quality gate decisions</h1>\n<p>Decisions "
    "3. Corrected 1.\nWithdrawn 1. Restored 1. Median quality gate dec"
    "isions per batch: 1.00\n(the middle recorded\ncorrection/withdrawa"
    "l/restore decision count per batch named\nin this register, each "
    "such batch weighted equally;\nNIST/SEMATECH e-Handbook 1.3.5.1, n"
    "o typical decision count\nimposed). Median quality gate decisions"
    " per actor across batches: 1.00\n(the middle recorded correction/"
    "withdrawal/restore decision\ncount per named actor across batches"
    ", each such actor weighted\nequally; NIST/SEMATECH e-Handbook 1.3"
    ".5.1, a decision with no\nrecorded actor outside and no typical d"
    "ecision count imposed).\nEach entry names th"
    "e\nbatch and the gate basis as recorded now, with the old and"
    " new\nvalues, the reason, and who decided, newest first, read"
    " now;\nprinting it changes nothing.</p>\n<table><tr><th>Action"
    "</th><th>Batch</th><th>Basis</th>\n<th>Change (as recorded)</"
    "th><th>Reason</th><th>By</th>\n<th>When</th></tr><tr><td>corr"
    'ected</td><td dir="auto">Alpha &lt;A&gt; &amp; B</td><td dir'
    '="auto">ref &lt;7&gt; &amp; &quot;quoted&quot; — café</td><t'
    'd dir="auto">fix &lt;this&gt; -&gt; fixed &amp; checked</td>'
    '<td dir="auto">client &lt;asked&gt; &amp; confirmed</td><td '
    'dir="auto">سارة &lt;lead&gt;</td><td>2026-12-30 10:00</td></'
    'tr><tr><td>withdrawn</td><td dir="auto">Beta</td><td dir="au'
    'to">ref-2</td><td dir="auto">standing -&gt; withdrawn</td><t'
    'd dir="auto">duplicate</td><td dir="auto">Omar</td><td>2026-'
    '12-29 09:00</td></tr><tr><td>restored</td><td dir="auto">Gam'
    'ma</td><td dir="auto">ref-3</td><td dir="auto">withdrawn -&g'
    't; standing</td><td dir="auto">still valid</td><td dir="auto'
    '">ليلى</td><td>2026-12-28 08:00</td></tr></table>\n<div class'
    '="sign"><div>Prepared by / date</div>\n<div>Reviewed by / dat'
    "e</div></div>\n</body></html>"
)
GATE_EMPTY = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">'
    "\n<title>Printable quality gate decisions</title>\n<style>\nbod"
    "y{font-family:system-ui,sans-serif;margin:2rem auto;max-widt"
    "h:56rem;\npadding:0 1rem;line-height:1.45;color:#1a1a1a}\ntabl"
    "e{border-collapse:collapse;margin:.6rem 0;width:100%}\ntd,th{"
    "border:1px solid #bbb;padding:.3rem .55rem;text-align:left}\n"
    ".sign{margin-top:2.5rem;display:flex;gap:3rem}\n.sign div{fle"
    "x:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@media p"
    "rint{\n.no-print{display:none}\nbody{margin:0;max-width:none}\n"
    '}\n</style></head><body>\n<p class="no-print"><a href="/">Back'
    ' to batches</a>\n<a href="/quality-gate/decisions.csv">Downlo'
    "ad quality gate\ndecisions as CSV</a>\nUse your browser's prin"
    "t command for a paper or PDF copy; this line\ndoes not print."
    "</p>\n<h1>Printable quality gate decisions</h1>\n<p>Decisions "
    "0. Corrected 0.\nWithdrawn 0. Restored 0. Median quality gate dec"
    "isions per batch: undefined\n(the middle recorded\ncorrection/with"
    "drawal/restore decision count per batch named\nin this register, "
    "each such batch weighted equally;\nNIST/SEMATECH e-Handbook 1.3.5"
    ".1, no typical decision count\nimposed). Median quality gate deci"
    "sions per actor across batches: undefined\n(the middle recorded c"
    "orrection/withdrawal/restore decision\ncount per named actor acro"
    "ss batches, each such actor weighted\nequally; NIST/SEMATECH e-Ha"
    "ndbook 1.3.5.1, a decision with no\nrecorded actor outside and no"
    " typical decision count imposed).\nEach entry names th"
    "e\nbatch and the gate basis as recorded now, with the old and"
    " new\nvalues, the reason, and who decided, newest first, read"
    " now;\nprinting it changes nothing.</p>\n<table><tr><th>Action"
    "</th><th>Batch</th><th>Basis</th>\n<th>Change (as recorded)</"
    "th><th>Reason</th><th>By</th>\n<th>When</th></tr><tr><td cols"
    'pan="7">No quality gate decision has been recorded.</td></tr'
    '></table>\n<div class="sign"><div>Prepared by / date</div>\n<d'
    "iv>Reviewed by / date</div></div>\n</body></html>"
)
