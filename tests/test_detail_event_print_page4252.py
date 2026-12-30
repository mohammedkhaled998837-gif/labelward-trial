"""Golden bytes for the handover / labeler status print sheets (4252).

Both sheets print through the shared ``detail_event_print_page``
helper; these bytes are both sheets exactly as they printed before
the unification. Populated is 3 entries per sheet by hand, both
count kinds: handover Decisions 3 = Created 2 + Withdrawn 1,
labeler total 3 = Departures 2 + Reactivations 1, with Arabic
text, markup to escape, and ``None`` detail/actor fields (printed
as ``not recorded``); empty is 0 with the colspan-4 empty row.
The count labels keep each sheet's own line breaks (``Created``
then a break before ``Withdrawn``; a break before ``Departures``
then ``Reactivations`` on the same line) and the back targets
differ (``/handover`` vs ``/labelers``); any drift in the shared
scaffolding, the counts, or either sheet's own words fails here.
Median per actor by hand from these rows: handover named actors
Dana 1 and Layla 1 (the unrecorded actor stays outside), sorted
1, 1, middle two (1 + 1) / 2 = 1.00; labeler named actors Sara 1
and Omar 1 (unrecorded outside), likewise (1 + 1) / 2 = 1.00.
Empty sheets name no actor, so the median is undefined, not 0.
"""

import types
import unittest
from typing import cast

from labelward.pages.handover_decisions_print import (
    HandoverDecisionsPrintPagesMixin,
)
from labelward.pages.labeler_status_history_print import (
    LabelerStatusHistoryPrintPagesMixin,
)


def row(
    row_id: int,
    kind: str,
    detail: str | None,
    actor: str | None,
    when: str,
) -> dict[str, int | str | None]:
    return {
        "id": row_id,
        "batch_id": None,
        "item_id": None,
        "kind": kind,
        "detail": detail,
        "actor": actor,
        "created_at": when,
    }


HANDOVER_ROWS = [
    row(
        3,
        "handover_withdrawn",
        "وردية الليل <A> & B",
        "Dana <lead>",
        "2026-12-30 10:00",
    ),
    row(2, "handover_created", None, None, "2026-12-29 09:00"),
    row(1, "handover_created", "Day shift Sara -> Omar", "ليلى", "2026-12-28 08:00"),
]

LABELER_ROWS = [
    row(3, "labeler_left", 'سبب <7> & "quoted"', "سارة <lead>", "2026-12-30 11:00"),
    row(2, "labeler_reactivated", None, None, "2026-12-29 09:30"),
    row(1, "labeler_left", "moved to another project", "Omar", "2026-12-28 08:30"),
]


def handover_sheet(rows: list[dict[str, int | str | None]]) -> bytes:
    page = HandoverDecisionsPrintPagesMixin()
    page.store = types.SimpleNamespace(list_handover_decision_events=lambda: rows)
    return cast(bytes, page.handover_decisions_print_page())


def labeler_sheet(rows: list[dict[str, int | str | None]]) -> bytes:
    page = LabelerStatusHistoryPrintPagesMixin()
    page.store = types.SimpleNamespace(list_labeler_status_events=lambda: rows)
    return cast(bytes, page.labeler_status_history_print_page())


HANDOVER_POPULATED = (
    b'<!DOCTYPE html><html lang="en"><'
    b'head>\n<meta charset="utf-8">\n<ti'
    b"tle>Printable handover decisions"
    b"</title>\n<style>\nbody{font-famil"
    b"y:system-ui,sans-serif;margin:2r"
    b"em auto;max-width:56rem;\npadding"
    b":0 1rem;line-height:1.45;color:#"
    b"1a1a1a}\ntable{border-collapse:co"
    b"llapse;margin:.6rem 0;width:100%"
    b"}\ntd,th{border:1px solid #bbb;pa"
    b"dding:.3rem .55rem;text-align:le"
    b"ft}\n.sign{margin-top:2.5rem;disp"
    b"lay:flex;gap:3rem}\n.sign div{fle"
    b"x:1;border-top:1px solid #1a1a1a"
    b";padding-top:.3rem}\n@media print"
    b"{\n.no-print{display:none}\nbody{m"
    b"argin:0;max-width:none}\n}\n</styl"
    b'e></head><body>\n<p class="no-pri'
    b'nt"><a href="/handover">Back to '
    b'shift handover</a>\n<a href="/han'
    b'dover/decisions.csv">Download ha'
    b"ndover decisions\nas CSV</a>\nUse "
    b"your browser's print command for"
    b" a paper or PDF copy; this line\n"
    b"does not print.</p>\n<h1>Printabl"
    b"e handover decisions</h1>\n<p>Dec"
    b"isions 3. Created 2.\nWithdrawn 1"
    # Hand: Dana 1, Layla 1, unrecorded outside -> 1.00.
    b". Median handover decisions "
    b"per actor: 1.00\n(the middle "
    b"recorded handover creation/"
    b"withdrawal\ndecision count per "
    b"actor named in this register, "
    b"each\nsuch actor weighted "
    b"equally; NIST/SEMATECH "
    b"e-Handbook\n1.3.5.1, no typical "
    b"decision count imposed).\nEach "
    b"entry names the shift as "
    b"recorded;\nrestoring\na handover c"
    b"lears its withdrawal from the li"
    b"st, so this\nregister keeps the t"
    b"race. The same recorded entries "
    b"as the\ndecisions themselves, new"
    b"est first, read now; printing it"
    b"\nchanges nothing.</p>\n<table><tr"
    b"><th>Action</th><th>Shift (as re"
    b"corded)</th>\n<th>By</th><th>When"
    b"</th></tr><tr><td>withdrawn</td>"
    b'<td dir="auto">\xd9\x88\xd8\xb1\xd8\xaf\xd9\x8a\xd8\xa9 \xd8\xa7\xd9\x84\xd9\x84'
    b"\xd9\x8a\xd9\x84 &lt;A&gt; &amp; B</td><td d"
    b'ir="auto">Dana &lt;lead&gt;</td>'
    b"<td>2026-12-30 10:00</td></tr><t"
    b'r><td>created</td><td dir="auto"'
    b'>not recorded</td><td dir="auto"'
    b">not recorded</td><td>2026-12-29"
    b" 09:00</td></tr><tr><td>created<"
    b'/td><td dir="auto">Day shift Sar'
    b'a -&gt; Omar</td><td dir="auto">'
    b"\xd9\x84\xd9\x8a\xd9\x84\xd9\x89</td><td>2026-12-28 08:0"
    b'0</td></tr></table>\n<div class="'
    b'sign"><div>Prepared by / date</d'
    b"iv>\n<div>Reviewed by / date</div"
    b"></div>\n</body></html>"
)
HANDOVER_EMPTY = (
    b'<!DOCTYPE html><html lang="en"><'
    b'head>\n<meta charset="utf-8">\n<ti'
    b"tle>Printable handover decisions"
    b"</title>\n<style>\nbody{font-famil"
    b"y:system-ui,sans-serif;margin:2r"
    b"em auto;max-width:56rem;\npadding"
    b":0 1rem;line-height:1.45;color:#"
    b"1a1a1a}\ntable{border-collapse:co"
    b"llapse;margin:.6rem 0;width:100%"
    b"}\ntd,th{border:1px solid #bbb;pa"
    b"dding:.3rem .55rem;text-align:le"
    b"ft}\n.sign{margin-top:2.5rem;disp"
    b"lay:flex;gap:3rem}\n.sign div{fle"
    b"x:1;border-top:1px solid #1a1a1a"
    b";padding-top:.3rem}\n@media print"
    b"{\n.no-print{display:none}\nbody{m"
    b"argin:0;max-width:none}\n}\n</styl"
    b'e></head><body>\n<p class="no-pri'
    b'nt"><a href="/handover">Back to '
    b'shift handover</a>\n<a href="/han'
    b'dover/decisions.csv">Download ha'
    b"ndover decisions\nas CSV</a>\nUse "
    b"your browser's print command for"
    b" a paper or PDF copy; this line\n"
    b"does not print.</p>\n<h1>Printabl"
    b"e handover decisions</h1>\n<p>Dec"
    b"isions 0. Created 0.\nWithdrawn 0"
    # Hand: no named actor -> median undefined, never 0.
    b". Median handover decisions "
    b"per actor: undefined\n(the "
    b"middle recorded handover "
    b"creation/withdrawal\ndecision "
    b"count per actor named in this "
    b"register, each\nsuch actor "
    b"weighted equally; NIST/"
    b"SEMATECH e-Handbook\n1.3.5.1, no "
    b"typical decision count "
    b"imposed).\nEach entry names the "
    b"shift as "
    b"recorded;\nrestoring\na handover c"
    b"lears its withdrawal from the li"
    b"st, so this\nregister keeps the t"
    b"race. The same recorded entries "
    b"as the\ndecisions themselves, new"
    b"est first, read now; printing it"
    b"\nchanges nothing.</p>\n<table><tr"
    b"><th>Action</th><th>Shift (as re"
    b"corded)</th>\n<th>By</th><th>When"
    b'</th></tr><tr><td colspan="4">No'
    b" handover creation or withdrawal"
    b" has been recorded.</td></tr></t"
    b'able>\n<div class="sign"><div>Pre'
    b"pared by / date</div>\n<div>Revie"
    b"wed by / date</div></div>\n</body"
    b"></html>"
)
LABELER_POPULATED = (
    b'<!DOCTYPE html><html lang="en"><'
    b'head>\n<meta charset="utf-8">\n<ti'
    b"tle>Printable labeler departures"
    b" and reactivations</title>\n<styl"
    b"e>\nbody{font-family:system-ui,sa"
    b"ns-serif;margin:2rem auto;max-wi"
    b"dth:56rem;\npadding:0 1rem;line-h"
    b"eight:1.45;color:#1a1a1a}\ntable{"
    b"border-collapse:collapse;margin:"
    b".6rem 0;width:100%}\ntd,th{border"
    b":1px solid #bbb;padding:.3rem .5"
    b"5rem;text-align:left}\n.sign{marg"
    b"in-top:2.5rem;display:flex;gap:3"
    b"rem}\n.sign div{flex:1;border-top"
    b":1px solid #1a1a1a;padding-top:."
    b"3rem}\n@media print{\n.no-print{di"
    b"splay:none}\nbody{margin:0;max-wi"
    b"dth:none}\n}\n</style></head><body"
    b'>\n<p class="no-print"><a href="/'
    b'labelers">Back to labelers</a>\n<'
    b'a href="/labelers/status-history'
    b'.csv">Download labeler\ndeparture'
    b"s and reactivations as CSV</a>\nU"
    b"se your browser's print command "
    b"for a paper or PDF copy; this li"
    b"ne\ndoes not print.</p>\n<h1>Print"
    b"able labeler departures and reac"
    b"tivations</h1>\n<p>Departures and"
    b" reactivations 3.\nDepartures 2. "
    # Hand: Sara 1, Omar 1, unrecorded outside -> 1.00.
    b"Reactivations 1. Median "
    b"labeler status decisions per "
    b"actor: 1.00\n(the middle "
    b"recorded labeler departure/"
    b"reactivation\ndecision count "
    b"per actor named in this "
    b"register, each\nsuch actor "
    b"weighted equally; NIST/"
    b"SEMATECH e-Handbook\n1.3.5.1, no "
    b"typical decision count "
    b"imposed). Each\nentry name"
    b"s its reason as recorded; reacti"
    b"vating a labeler\nclears the leav"
    b"ing record from the roster, so t"
    b"his register\nkeeps the trace. Th"
    b"e same recorded entries as the d"
    b"ecisions\nthemselves, newest firs"
    b"t, read now; printing it changes"
    b"\nnothing.</p>\n<table><tr><th>Act"
    b"ion</th><th>Detail (as recorded)"
    b"</th>\n<th>By</th><th>When</th></"
    b'tr><tr><td>left</td><td dir="aut'
    b'o">\xd8\xb3\xd8\xa8\xd8\xa8 &lt;7&gt; &amp; &quot;'
    b'quoted&quot;</td><td dir="auto">'
    b"\xd8\xb3\xd8\xa7\xd8\xb1\xd8\xa9 &lt;lead&gt;</td><td>20"
    b"26-12-30 11:00</td></tr><tr><td>"
    b'reactivated</td><td dir="auto">n'
    b'ot recorded</td><td dir="auto">n'
    b"ot recorded</td><td>2026-12-29 0"
    b"9:30</td></tr><tr><td>left</td><"
    b'td dir="auto">moved to another p'
    b'roject</td><td dir="auto">Omar</'
    b"td><td>2026-12-28 08:30</td></tr"
    b'></table>\n<div class="sign"><div'
    b">Prepared by / date</div>\n<div>R"
    b"eviewed by / date</div></div>\n</"
    b"body></html>"
)
LABELER_EMPTY = (
    b'<!DOCTYPE html><html lang="en"><'
    b'head>\n<meta charset="utf-8">\n<ti'
    b"tle>Printable labeler departures"
    b" and reactivations</title>\n<styl"
    b"e>\nbody{font-family:system-ui,sa"
    b"ns-serif;margin:2rem auto;max-wi"
    b"dth:56rem;\npadding:0 1rem;line-h"
    b"eight:1.45;color:#1a1a1a}\ntable{"
    b"border-collapse:collapse;margin:"
    b".6rem 0;width:100%}\ntd,th{border"
    b":1px solid #bbb;padding:.3rem .5"
    b"5rem;text-align:left}\n.sign{marg"
    b"in-top:2.5rem;display:flex;gap:3"
    b"rem}\n.sign div{flex:1;border-top"
    b":1px solid #1a1a1a;padding-top:."
    b"3rem}\n@media print{\n.no-print{di"
    b"splay:none}\nbody{margin:0;max-wi"
    b"dth:none}\n}\n</style></head><body"
    b'>\n<p class="no-print"><a href="/'
    b'labelers">Back to labelers</a>\n<'
    b'a href="/labelers/status-history'
    b'.csv">Download labeler\ndeparture'
    b"s and reactivations as CSV</a>\nU"
    b"se your browser's print command "
    b"for a paper or PDF copy; this li"
    b"ne\ndoes not print.</p>\n<h1>Print"
    b"able labeler departures and reac"
    b"tivations</h1>\n<p>Departures and"
    b" reactivations 0.\nDepartures 0. "
    # Hand: no named actor -> median undefined, never 0.
    b"Reactivations 0. Median "
    b"labeler status decisions per "
    b"actor: undefined\n(the middle "
    b"recorded labeler departure/"
    b"reactivation\ndecision count "
    b"per actor named in this "
    b"register, each\nsuch actor "
    b"weighted equally; NIST/"
    b"SEMATECH e-Handbook\n1.3.5.1, no "
    b"typical decision count "
    b"imposed). Each\nentry name"
    b"s its reason as recorded; reacti"
    b"vating a labeler\nclears the leav"
    b"ing record from the roster, so t"
    b"his register\nkeeps the trace. Th"
    b"e same recorded entries as the d"
    b"ecisions\nthemselves, newest firs"
    b"t, read now; printing it changes"
    b"\nnothing.</p>\n<table><tr><th>Act"
    b"ion</th><th>Detail (as recorded)"
    b"</th>\n<th>By</th><th>When</th></"
    b'tr><tr><td colspan="4">No labele'
    b"r departure or reactivation has "
    b"been recorded.</td></tr></table>"
    b'\n<div class="sign"><div>Prepared'
    b" by / date</div>\n<div>Reviewed b"
    b"y / date</div></div>\n</body></ht"
    b"ml>"
)


class DetailEventPrintPage4252Test(unittest.TestCase):
    def test_handover_sheet_bytes(self) -> None:
        self.assertEqual(handover_sheet(HANDOVER_ROWS), HANDOVER_POPULATED)
        self.assertEqual(handover_sheet([]), HANDOVER_EMPTY)

    def test_labeler_sheet_bytes(self) -> None:
        self.assertEqual(labeler_sheet(LABELER_ROWS), LABELER_POPULATED)
        self.assertEqual(labeler_sheet([]), LABELER_EMPTY)


if __name__ == "__main__":
    unittest.main()
