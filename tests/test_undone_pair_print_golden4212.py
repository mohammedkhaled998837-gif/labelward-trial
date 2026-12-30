"""Golden bytes for the undone acceptances/adjudications sheets.

Captured from the inline print pages before they moved to the
shared batch_event_print_page; the move must not change one byte.
Both sheets in four states: populated (Arabic batch name with
HTML, Arabic detail, no actor, no detail, HTML actor), empty,
archived and populated (archived by an Arabic name with HTML),
archived and empty (no archived-by recorded). A missing batch
prints nothing. Batch 7 throughout.

Median by hand from EVENTS, both sheets: actors are one
unrecorded (outside) and =Lead <x> once, so named-actor
counts [1] and the median is 1.00 populated and archived
populated. Empty states: no named actor, so undefined.
"""

import unittest
from collections.abc import Callable
from typing import cast

from labelward.pages.undone_acceptances_print import (
    UndoneAcceptancesPrintPagesMixin,
)
from labelward.pages.undone_adjudications_print import (
    UndoneAdjudicationsPrintPagesMixin,
)
from labelward.store_admin_types import EventRow
from labelward.store_batches_types import BatchRow

Register = tuple[BatchRow, list[EventRow]] | None

EVENTS: list[EventRow] = [
    {"detail": "مهمة <t-2>", "actor": None, "created_at": "2026-12-30 05:00"},
    {"detail": None, "actor": "=Lead <x>", "created_at": "2026-12-29 23:59"},
]


def make_register(state: str) -> Register:
    archived = state.startswith("archived")
    populated = state.endswith("populated")
    batch = cast(
        BatchRow,
        {
            "name": "دفعة <A>",
            "archived_at": "2026-12-30 04:00" if archived else None,
            "archived_by": ("قائد <b>" if populated else None) if archived else None,
        },
    )
    return batch, (EVENTS if populated else [])


class _Acceptances:
    def __init__(self, register: Register) -> None:
        self._register = register

    def _undone_acceptances_register(self, batch_id: int) -> Register:
        return self._register

    def undone_acceptances_print_page(self, batch_id: int) -> bytes | None:
        page = cast(
            Callable[[_Acceptances, int], bytes | None],
            UndoneAcceptancesPrintPagesMixin.undone_acceptances_print_page,
        )
        return page(self, batch_id)


class _Adjudications:
    def __init__(self, register: Register) -> None:
        self._register = register

    def _undone_register(self, batch_id: int) -> Register:
        return self._register

    def undone_adjudications_print_page(self, batch_id: int) -> bytes | None:
        page = cast(
            Callable[[_Adjudications, int], bytes | None],
            UndoneAdjudicationsPrintPagesMixin.undone_adjudications_print_page,
        )
        return page(self, batch_id)


EXPECTED: dict[tuple[str, str], bytes] = {
    ("acceptances", "populated"): (
        b'<!DOCTYPE html><html lang="en"><head'
        b'>\n<meta charset="utf-8">\n<title>Prin'
        b"table undone acceptances \xe2\x80\x94 \xd8\xaf\xd9\x81\xd8\xb9\xd8"
        b"\xa9 &lt;A&gt;</title>\n<style>\nbody{fon"
        b"t-family:system-ui,sans-serif;margin"
        b":2rem auto;max-width:56rem;\npadding:"
        b"0 1rem;line-height:1.45;color:#1a1a1"
        b"a}\ntable{border-collapse:collapse;ma"
        b"rgin:.6rem 0;width:100%}\ntd,th{borde"
        b"r:1px solid #bbb;padding:.3rem .55re"
        b"m;text-align:left}\n.sign{margin-top:"
        b"2.5rem;display:flex;gap:3rem}\n.sign "
        b"div{flex:1;border-top:1px solid #1a1"
        b"a1a;padding-top:.3rem}\n@media print{"
        b"\n.no-print{display:none}\nbody{margin"
        b":0;max-width:none}\n}\n</style></head>"
        b'<body>\n<p class="no-print"><a href="'
        b'/batch/7">Back to batch</a>\n<a href='
        b'"/batch/7/undone-acceptances.csv">Do'
        b"wnload undone\nacceptances as CSV</a>"
        b"\nUse your browser's print command fo"
        b"r a paper or PDF copy; this line\ndoe"
        b"s not print.</p>\n<h1>Printable undon"
        b"e acceptances \xe2\x80\x94 \xd8\xaf\xd9\x81\xd8\xb9\xd8\xa9 &lt;A&gt;"
        b"</h1>\n<p>Undone acceptances 2. Undoing an\n"
        b"acceptance returns the task to having no f"
        b"inal label; the label\nitself stays on reco"
        b"rd.\nMedian undone acceptances per actor: 1"
        b".00\n(the middle recorded undone-acceptance"
        b" count per actor named in\nthis register, e"
        b"ach such actor weighted equally; NIST/SEMA"
        b"TECH\ne-Handbook 1.3.5.1, no typical undone"
        b"-acceptance count imposed).\nThe same recor"
        b"ded undos as the batch screen's event"
        b" log, newest\nfirst, read now; printing"
        b" it undoes nothing.</p>\n<table><t"
        b"r><th>Undo (as recorded)</th>\n<th>Un"
        b"done by</th><th>When</th></tr><tr><t"
        b'd dir="auto">\xd9\x85\xd9\x87\xd9\x85\xd8\xa9 &lt;t-2&gt;</t'
        b'd><td dir="auto">not recorded</td><t'
        b"d>2026-12-30 05:00</td></tr><tr><td "
        b'dir="auto">not recorded</td><td dir='
        b'"auto">=Lead &lt;x&gt;</td><td>2026-'
        b"12-29 23:59</td></tr></table>\n<div c"
        b'lass="sign"><div>Prepared by / date<'
        b"/div>\n<div>Reviewed by / date</div><"
        b"/div>\n</body></html>"
    ),
    ("adjudications", "populated"): (
        b'<!DOCTYPE html><html lang="en"><head'
        b'>\n<meta charset="utf-8">\n<title>Prin'
        b"table undone adjudications \xe2\x80\x94 \xd8\xaf\xd9\x81\xd8"
        b"\xb9\xd8\xa9 &lt;A&gt;</title>\n<style>\nbody{f"
        b"ont-family:system-ui,sans-serif;marg"
        b"in:2rem auto;max-width:56rem;\npaddin"
        b"g:0 1rem;line-height:1.45;color:#1a1"
        b"a1a}\ntable{border-collapse:collapse;"
        b"margin:.6rem 0;width:100%}\ntd,th{bor"
        b"der:1px solid #bbb;padding:.3rem .55"
        b"rem;text-align:left}\n.sign{margin-to"
        b"p:2.5rem;display:flex;gap:3rem}\n.sig"
        b"n div{flex:1;border-top:1px solid #1"
        b"a1a1a;padding-top:.3rem}\n@media prin"
        b"t{\n.no-print{display:none}\nbody{marg"
        b"in:0;max-width:none}\n}\n</style></hea"
        b'd><body>\n<p class="no-print"><a href'
        b'="/batch/7">Back to batch</a>\n<a hre'
        b'f="/batch/7/undone-adjudications.csv'
        b'">Download undone\nadjudications as C'
        b"SV</a>\nUse your browser's print comm"
        b"and for a paper or PDF copy; this li"
        b"ne\ndoes not print.</p>\n<h1>Printable"
        b" undone adjudications \xe2\x80\x94 \xd8\xaf\xd9\x81\xd8\xb9\xd8\xa9 &"
        b"lt;A&gt;</h1>\n<p>Undone adjudication"
        b"s 2. Median undone adjudications per actor"
        b": 1.00 (the middle\nrecorded undo count pe"
        b"r named actor in this batch, each such\nact"
        b"or weighted equally; NIST/SEMATECH e-Handb"
        b"ook 1.3.5.1, no\ntypical undo count imposed"
        b"). Undoing an\nadjudication keeps the previ"
        b"ous final and its reason on "
        b"record\nhere; the task returns to nee"
        b"ding a final. The same recorded\nundo"
        b"s as the batch screen's event log, n"
        b"ewest first, read now;\nprinting it u"
        b"ndoes nothing.</p>\n<table><tr><th>Un"
        b"do (as recorded)</th>\n<th>Undone by<"
        b'/th><th>When</th></tr><tr><td dir="a'
        b'uto">\xd9\x85\xd9\x87\xd9\x85\xd8\xa9 &lt;t-2&gt;</td><td di'
        b'r="auto">not recorded</td><td>2026-1'
        b'2-30 05:00</td></tr><tr><td dir="aut'
        b'o">not recorded</td><td dir="auto">='
        b"Lead &lt;x&gt;</td><td>2026-12-29 23"
        b':59</td></tr></table>\n<div class="si'
        b'gn"><div>Prepared by / date</div>\n<d'
        b"iv>Reviewed by / date</div></div>\n</"
        b"body></html>"
    ),
    ("acceptances", "empty"): (
        b'<!DOCTYPE html><html lang="en"><head'
        b'>\n<meta charset="utf-8">\n<title>Prin'
        b"table undone acceptances \xe2\x80\x94 \xd8\xaf\xd9\x81\xd8\xb9\xd8"
        b"\xa9 &lt;A&gt;</title>\n<style>\nbody{fon"
        b"t-family:system-ui,sans-serif;margin"
        b":2rem auto;max-width:56rem;\npadding:"
        b"0 1rem;line-height:1.45;color:#1a1a1"
        b"a}\ntable{border-collapse:collapse;ma"
        b"rgin:.6rem 0;width:100%}\ntd,th{borde"
        b"r:1px solid #bbb;padding:.3rem .55re"
        b"m;text-align:left}\n.sign{margin-top:"
        b"2.5rem;display:flex;gap:3rem}\n.sign "
        b"div{flex:1;border-top:1px solid #1a1"
        b"a1a;padding-top:.3rem}\n@media print{"
        b"\n.no-print{display:none}\nbody{margin"
        b":0;max-width:none}\n}\n</style></head>"
        b'<body>\n<p class="no-print"><a href="'
        b'/batch/7">Back to batch</a>\n<a href='
        b'"/batch/7/undone-acceptances.csv">Do'
        b"wnload undone\nacceptances as CSV</a>"
        b"\nUse your browser's print command fo"
        b"r a paper or PDF copy; this line\ndoe"
        b"s not print.</p>\n<h1>Printable undon"
        b"e acceptances \xe2\x80\x94 \xd8\xaf\xd9\x81\xd8\xb9\xd8\xa9 &lt;A&gt;"
        b"</h1>\n<p>Undone acceptances 0. Undoing an\n"
        b"acceptance returns the task to having no f"
        b"inal label; the label\nitself stays on reco"
        b"rd.\nMedian undone acceptances per actor: u"
        b"ndefined\n(the middle recorded undone-accep"
        b"tance count per actor named in\nthis regist"
        b"er, each such actor weighted equally; NIST"
        b"/SEMATECH\ne-Handbook 1.3.5.1, no typical u"
        b"ndone-acceptance count imposed).\nThe same "
        b"recor"
        b"ded undos as the batch screen's event"
        b" log, newest\nfirst, read now; printing"
        b" it undoes nothing.</p>\n<table><t"
        b"r><th>Undo (as recorded)</th>\n<th>Un"
        b"done by</th><th>When</th></tr><tr><t"
        b'd colspan="3">No acceptance has been'
        b" undone in this batch.</td></tr></ta"
        b'ble>\n<div class="sign"><div>Prepared'
        b" by / date</div>\n<div>Reviewed by / "
        b"date</div></div>\n</body></html>"
    ),
    ("adjudications", "empty"): (
        b'<!DOCTYPE html><html lang="en"><head'
        b'>\n<meta charset="utf-8">\n<title>Prin'
        b"table undone adjudications \xe2\x80\x94 \xd8\xaf\xd9\x81\xd8"
        b"\xb9\xd8\xa9 &lt;A&gt;</title>\n<style>\nbody{f"
        b"ont-family:system-ui,sans-serif;marg"
        b"in:2rem auto;max-width:56rem;\npaddin"
        b"g:0 1rem;line-height:1.45;color:#1a1"
        b"a1a}\ntable{border-collapse:collapse;"
        b"margin:.6rem 0;width:100%}\ntd,th{bor"
        b"der:1px solid #bbb;padding:.3rem .55"
        b"rem;text-align:left}\n.sign{margin-to"
        b"p:2.5rem;display:flex;gap:3rem}\n.sig"
        b"n div{flex:1;border-top:1px solid #1"
        b"a1a1a;padding-top:.3rem}\n@media prin"
        b"t{\n.no-print{display:none}\nbody{marg"
        b"in:0;max-width:none}\n}\n</style></hea"
        b'd><body>\n<p class="no-print"><a href'
        b'="/batch/7">Back to batch</a>\n<a hre'
        b'f="/batch/7/undone-adjudications.csv'
        b'">Download undone\nadjudications as C'
        b"SV</a>\nUse your browser's print comm"
        b"and for a paper or PDF copy; this li"
        b"ne\ndoes not print.</p>\n<h1>Printable"
        b" undone adjudications \xe2\x80\x94 \xd8\xaf\xd9\x81\xd8\xb9\xd8\xa9 &"
        b"lt;A&gt;</h1>\n<p>Undone adjudication"
        b"s 0. Median undone adjudications per actor"
        b": undefined (the middle\nrecorded undo cou"
        b"nt per named actor in this batch, each suc"
        b"h\nactor weighted equally; NIST/SEMATECH e-"
        b"Handbook 1.3.5.1, no\ntypical undo count im"
        b"posed). Undoing an\nadjudication keeps the "
        b"previous final and its reason on "
        b"record\nhere; the task returns to nee"
        b"ding a final. The same recorded\nundo"
        b"s as the batch screen's event log, n"
        b"ewest first, read now;\nprinting it u"
        b"ndoes nothing.</p>\n<table><tr><th>Un"
        b"do (as recorded)</th>\n<th>Undone by<"
        b"/th><th>When</th></tr><tr><td colspa"
        b'n="3">No adjudication has been undon'
        b"e in this batch.</td></tr></table>\n<"
        b'div class="sign"><div>Prepared by / '
        b"date</div>\n<div>Reviewed by / date</"
        b"div></div>\n</body></html>"
    ),
    ("acceptances", "archived_populated"): (
        b'<!DOCTYPE html><html lang="en"><head'
        b'>\n<meta charset="utf-8">\n<title>Prin'
        b"table undone acceptances \xe2\x80\x94 \xd8\xaf\xd9\x81\xd8\xb9\xd8"
        b"\xa9 &lt;A&gt;</title>\n<style>\nbody{fon"
        b"t-family:system-ui,sans-serif;margin"
        b":2rem auto;max-width:56rem;\npadding:"
        b"0 1rem;line-height:1.45;color:#1a1a1"
        b"a}\ntable{border-collapse:collapse;ma"
        b"rgin:.6rem 0;width:100%}\ntd,th{borde"
        b"r:1px solid #bbb;padding:.3rem .55re"
        b"m;text-align:left}\n.sign{margin-top:"
        b"2.5rem;display:flex;gap:3rem}\n.sign "
        b"div{flex:1;border-top:1px solid #1a1"
        b"a1a;padding-top:.3rem}\n@media print{"
        b"\n.no-print{display:none}\nbody{margin"
        b":0;max-width:none}\n}\n</style></head>"
        b'<body>\n<p class="no-print"><a href="'
        b'/batch/7">Back to batch</a>\n<a href='
        b'"/batch/7/undone-acceptances.csv">Do'
        b"wnload undone\nacceptances as CSV</a>"
        b"\nUse your browser's print command fo"
        b"r a paper or PDF copy; this line\ndoe"
        b"s not print.</p>\n<h1>Printable undon"
        b"e acceptances \xe2\x80\x94 \xd8\xaf\xd9\x81\xd8\xb9\xd8\xa9 &lt;A&gt;"
        b"</h1>\n<p><strong>Archived</strong> a"
        b"t 2026-12-30 04:00 by \xd9\x82\xd8\xa7\xd8\xa6\xd8\xaf &lt;b"
        b"&gt;: this batch is read-only, and i"
        b"ts undone acceptances print as recor"
        b"ded.</p><p>Undone acceptances 2. Und"
        b"oing an\nacceptance returns the task to hav"
        b"ing no final label; the label\nitself stays"
        b" on record.\nMedian undone acceptances per "
        b"actor: 1.00\n(the middle recorded undone-ac"
        b"ceptance count per actor named in\nthis reg"
        b"ister, each such actor weighted equally; N"
        b"IST/SEMATECH\ne-Handbook 1.3.5.1, no typica"
        b"l undone-acceptance count imposed).\nThe sa"
        b"me rec"
        b"orded undos as the batch screen's ev"
        b"ent log, newest\nfirst, read now; prin"
        b"ting it undoes nothing.</p>\n<table>"
        b"<tr><th>Undo (as recorded)</th>\n<th>"
        b"Undone by</th><th>When</th></tr><tr>"
        b'<td dir="auto">\xd9\x85\xd9\x87\xd9\x85\xd8\xa9 &lt;t-2&gt;<'
        b'/td><td dir="auto">not recorded</td>'
        b"<td>2026-12-30 05:00</td></tr><tr><t"
        b'd dir="auto">not recorded</td><td di'
        b'r="auto">=Lead &lt;x&gt;</td><td>202'
        b"6-12-29 23:59</td></tr></table>\n<div"
        b' class="sign"><div>Prepared by / dat'
        b"e</div>\n<div>Reviewed by / date</div"
        b"></div>\n</body></html>"
    ),
    ("adjudications", "archived_populated"): (
        b'<!DOCTYPE html><html lang="en"><head'
        b'>\n<meta charset="utf-8">\n<title>Prin'
        b"table undone adjudications \xe2\x80\x94 \xd8\xaf\xd9\x81\xd8"
        b"\xb9\xd8\xa9 &lt;A&gt;</title>\n<style>\nbody{f"
        b"ont-family:system-ui,sans-serif;marg"
        b"in:2rem auto;max-width:56rem;\npaddin"
        b"g:0 1rem;line-height:1.45;color:#1a1"
        b"a1a}\ntable{border-collapse:collapse;"
        b"margin:.6rem 0;width:100%}\ntd,th{bor"
        b"der:1px solid #bbb;padding:.3rem .55"
        b"rem;text-align:left}\n.sign{margin-to"
        b"p:2.5rem;display:flex;gap:3rem}\n.sig"
        b"n div{flex:1;border-top:1px solid #1"
        b"a1a1a;padding-top:.3rem}\n@media prin"
        b"t{\n.no-print{display:none}\nbody{marg"
        b"in:0;max-width:none}\n}\n</style></hea"
        b'd><body>\n<p class="no-print"><a href'
        b'="/batch/7">Back to batch</a>\n<a hre'
        b'f="/batch/7/undone-adjudications.csv'
        b'">Download undone\nadjudications as C'
        b"SV</a>\nUse your browser's print comm"
        b"and for a paper or PDF copy; this li"
        b"ne\ndoes not print.</p>\n<h1>Printable"
        b" undone adjudications \xe2\x80\x94 \xd8\xaf\xd9\x81\xd8\xb9\xd8\xa9 &"
        b"lt;A&gt;</h1>\n<p><strong>Archived</s"
        b"trong> at 2026-12-30 04:00 by \xd9\x82\xd8\xa7\xd8\xa6"
        b"\xd8\xaf &lt;b&gt;: this batch is read-onl"
        b"y, and its undone adjudications prin"
        b"t as recorded.</p><p>Undone adjudica"
        b"tions 2. Median undone adjudications per a"
        b"ctor: 1.00 (the middle\nrecorded undo coun"
        b"t per named actor in this batch, each such"
        b"\nactor weighted equally; NIST/SEMATECH e-H"
        b"andbook 1.3.5.1, no\ntypical undo count imp"
        b"osed). Undoing an\nadjudication kee"
        b"ps the previous final and its reason"
        b" on record\nhere; the task returns to"
        b" needing a final. The same recorded\n"
        b"undos as the batch screen's event lo"
        b"g, newest first, read now;\nprinting "
        b"it undoes nothing.</p>\n<table><tr><t"
        b"h>Undo (as recorded)</th>\n<th>Undone"
        b" by</th><th>When</th></tr><tr><td di"
        b'r="auto">\xd9\x85\xd9\x87\xd9\x85\xd8\xa9 &lt;t-2&gt;</td><t'
        b'd dir="auto">not recorded</td><td>20'
        b"26-12-30 05:00</td></tr><tr><td dir="
        b'"auto">not recorded</td><td dir="aut'
        b'o">=Lead &lt;x&gt;</td><td>2026-12-2'
        b"9 23:59</td></tr></table>\n<div class"
        b'="sign"><div>Prepared by / date</div'
        b">\n<div>Reviewed by / date</div></div"
        b">\n</body></html>"
    ),
    ("acceptances", "archived_empty"): (
        b'<!DOCTYPE html><html lang="en"><head'
        b'>\n<meta charset="utf-8">\n<title>Prin'
        b"table undone acceptances \xe2\x80\x94 \xd8\xaf\xd9\x81\xd8\xb9\xd8"
        b"\xa9 &lt;A&gt;</title>\n<style>\nbody{fon"
        b"t-family:system-ui,sans-serif;margin"
        b":2rem auto;max-width:56rem;\npadding:"
        b"0 1rem;line-height:1.45;color:#1a1a1"
        b"a}\ntable{border-collapse:collapse;ma"
        b"rgin:.6rem 0;width:100%}\ntd,th{borde"
        b"r:1px solid #bbb;padding:.3rem .55re"
        b"m;text-align:left}\n.sign{margin-top:"
        b"2.5rem;display:flex;gap:3rem}\n.sign "
        b"div{flex:1;border-top:1px solid #1a1"
        b"a1a;padding-top:.3rem}\n@media print{"
        b"\n.no-print{display:none}\nbody{margin"
        b":0;max-width:none}\n}\n</style></head>"
        b'<body>\n<p class="no-print"><a href="'
        b'/batch/7">Back to batch</a>\n<a href='
        b'"/batch/7/undone-acceptances.csv">Do'
        b"wnload undone\nacceptances as CSV</a>"
        b"\nUse your browser's print command fo"
        b"r a paper or PDF copy; this line\ndoe"
        b"s not print.</p>\n<h1>Printable undon"
        b"e acceptances \xe2\x80\x94 \xd8\xaf\xd9\x81\xd8\xb9\xd8\xa9 &lt;A&gt;"
        b"</h1>\n<p><strong>Archived</strong> a"
        b"t 2026-12-30 04:00 by : this batch i"
        b"s read-only, and its undone acceptan"
        b"ces print as recorded.</p><p>Undone accept"
        b"ances 0. Undoing an\nacceptance returns the"
        b" task to having no final label; the label\n"
        b"itself stays on record.\nMedian undone acce"
        b"ptances per actor: undefined\n(the middle r"
        b"ecorded undone-acceptance count per actor "
        b"named in\nthis register, each such actor we"
        b"ighted equally; NIST/SEMATECH\ne-Handbook 1"
        b".3.5.1, no typical undone-acceptance count"
        b" imposed).\nThe same recorded undos as the"
        b" batch screen's event log, newest\nfi"
        b"rst, read now; printing it undoes no"
        b"thing.</p>\n<table><tr><th>Undo (as r"
        b"ecorded)</th>\n<th>Undone by</th><th>"
        b'When</th></tr><tr><td colspan="3">No'
        b" acceptance has been undone in this "
        b"batch.</td></tr></table>\n<div class="
        b'"sign"><div>Prepared by / date</div>'
        b"\n<div>Reviewed by / date</div></div>"
        b"\n</body></html>"
    ),
    ("adjudications", "archived_empty"): (
        b'<!DOCTYPE html><html lang="en"><head'
        b'>\n<meta charset="utf-8">\n<title>Prin'
        b"table undone adjudications \xe2\x80\x94 \xd8\xaf\xd9\x81\xd8"
        b"\xb9\xd8\xa9 &lt;A&gt;</title>\n<style>\nbody{f"
        b"ont-family:system-ui,sans-serif;marg"
        b"in:2rem auto;max-width:56rem;\npaddin"
        b"g:0 1rem;line-height:1.45;color:#1a1"
        b"a1a}\ntable{border-collapse:collapse;"
        b"margin:.6rem 0;width:100%}\ntd,th{bor"
        b"der:1px solid #bbb;padding:.3rem .55"
        b"rem;text-align:left}\n.sign{margin-to"
        b"p:2.5rem;display:flex;gap:3rem}\n.sig"
        b"n div{flex:1;border-top:1px solid #1"
        b"a1a1a;padding-top:.3rem}\n@media prin"
        b"t{\n.no-print{display:none}\nbody{marg"
        b"in:0;max-width:none}\n}\n</style></hea"
        b'd><body>\n<p class="no-print"><a href'
        b'="/batch/7">Back to batch</a>\n<a hre'
        b'f="/batch/7/undone-adjudications.csv'
        b'">Download undone\nadjudications as C'
        b"SV</a>\nUse your browser's print comm"
        b"and for a paper or PDF copy; this li"
        b"ne\ndoes not print.</p>\n<h1>Printable"
        b" undone adjudications \xe2\x80\x94 \xd8\xaf\xd9\x81\xd8\xb9\xd8\xa9 &"
        b"lt;A&gt;</h1>\n<p><strong>Archived</s"
        b"trong> at 2026-12-30 04:00 by : this"
        b" batch is read-only, and its undone "
        b"adjudications print as recorded.</p>"
        b"<p>Undone adjudications 0. Median undone a"
        b"djudications per actor: undefined (the mi"
        b"ddle\nrecorded undo count per named actor i"
        b"n this batch, each such\nactor weighted equ"
        b"ally; NIST/SEMATECH e-Handbook 1.3.5.1, no"
        b"\ntypical undo count imposed). Undoing an\na"
        b"djudication keeps the previous fi"
        b"nal and its reason on record\nhere; t"
        b"he task returns to needing a final. "
        b"The same recorded\nundos as the batch"
        b" screen's event log, newest first, r"
        b"ead now;\nprinting it undoes nothing."
        b"</p>\n<table><tr><th>Undo (as recorde"
        b"d)</th>\n<th>Undone by</th><th>When</"
        b'th></tr><tr><td colspan="3">No adjud'
        b"ication has been undone in this batc"
        b'h.</td></tr></table>\n<div class="sig'
        b'n"><div>Prepared by / date</div>\n<di'
        b"v>Reviewed by / date</div></div>\n</b"
        b"ody></html>"
    ),
}


class UndonePairPrintGoldenTest(unittest.TestCase):
    def test_sheets_byte_identical_in_every_state(self) -> None:
        for (sheet, state), expected in EXPECTED.items():
            with self.subTest(sheet=sheet, state=state):
                register = make_register(state)
                if sheet == "acceptances":
                    page = _Acceptances(register).undone_acceptances_print_page(7)
                else:
                    page = _Adjudications(register).undone_adjudications_print_page(7)
                self.assertEqual(page, expected)

    def test_missing_batch_prints_nothing(self) -> None:
        self.assertIsNone(_Acceptances(None).undone_acceptances_print_page(7))
        self.assertIsNone(_Adjudications(None).undone_adjudications_print_page(7))


if __name__ == "__main__":
    unittest.main()
