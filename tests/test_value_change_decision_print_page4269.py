"""Golden bytes for the calibration / review turnaround print sheets (4269).

Both sheets print through the shared
``value_change_decision_print_page`` helper; these bytes are both
sheets exactly as they printed before the unification. Populated
is 4 entries by hand: corrected 2 + withdrawn 1 + restored 1, with
Arabic text, markup to escape, and ``None`` reason/actor fields
(printed as empty cells); empty is Decisions 0 with the colspan-8
empty row. The calibration sheet reads the
``session_ref``/``external_id`` row keys and prints its session
cell with ``dir="auto"`` (6 such cells per row, 24 in all); the
review turnaround sheet reads ``subject``/``detail`` and prints
its subject cell without it (5 per row, 20 in all). That
asymmetry is passed to the helper explicitly and must not be
normalized away; any drift in the shared scaffolding, the counts,
or either sheet's own words fails here.
"""

import types
import unittest
from typing import cast

from labelward.pages.calibration_decisions_print import (
    CalibrationDecisionsPrintPagesMixin3957,
)
from labelward.pages.review_sla_decisions_print import (
    ReviewSlaDecisionsPrintPagesMixin3973,
)


def entries(subject_key: str, detail_key: str) -> list[dict[str, str | None]]:
    return [
        {
            "action": "corrected",
            "batch_name": "Alpha <A> & B",
            subject_key: "جلسة <1>",
            detail_key: "t-1 <x>",
            "old_value": "discussing",
            "new_value": "consensus negative",
            "reason": 'سبب <7> & "quoted"',
            "actor": "ليلى",
            "created_at": "2026-12-30 10:00",
        },
        {
            "action": "withdrawn",
            "batch_name": "دفعة ب",
            subject_key: "CAL-2",
            detail_key: "t-2",
            "old_value": "consensus positive",
            "new_value": "withdrawn",
            "reason": None,
            "actor": None,
            "created_at": "2026-12-29 09:00",
        },
        {
            "action": "restored",
            "batch_name": "Gamma",
            subject_key: "CAL-3",
            detail_key: "t-3",
            "old_value": "withdrawn",
            "new_value": "consensus positive",
            "reason": "session confirmed",
            "actor": "Karim",
            "created_at": "2026-12-28 08:00",
        },
        {
            "action": "corrected",
            "batch_name": "Delta",
            subject_key: "موضوع <4>",
            detail_key: "packet <4>",
            "old_value": "2 days",
            "new_value": "3 days",
            "reason": "target basis clarified",
            "actor": "QA lead",
            "created_at": "2026-12-27 07:00",
        },
    ]


def calibration_sheet(rows: list[dict[str, str | None]]) -> bytes:
    page = CalibrationDecisionsPrintPagesMixin3957()
    page.store = types.SimpleNamespace(
        list_calibration_decision_events3957=lambda: rows
    )
    return cast(bytes, page.calibration_decisions_print_page())


def review_sla_sheet(rows: list[dict[str, str | None]]) -> bytes:
    page = ReviewSlaDecisionsPrintPagesMixin3973()
    page.store = types.SimpleNamespace(list_review_sla_decision_events3973=lambda: rows)
    return cast(bytes, page.review_sla_decisions_print_page())


CALIBRATION_POPULATED = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta '
    b'charset="utf-8">\n<title>Printable calibratio'
    b"n decisions</title>\n<style>\nbody{font-family"
    b":system-ui,sans-serif;margin:2rem auto;max-w"
    b"idth:64rem;\npadding:0 1rem;line-height:1.45;"
    b"color:#1a1a1a}\ntable{border-collapse:collaps"
    b"e;margin:.6rem 0;width:100%}\ntd,th{border:1p"
    b"x solid #bbb;padding:.3rem .55rem;text-align"
    b":left}\n.sign{margin-top:2.5rem;display:flex;"
    b"gap:3rem}\n.sign div{flex:1;border-top:1px so"
    b"lid #1a1a1a;padding-top:.3rem}\n@media print{"
    b"\n.no-print{display:none}\nbody{margin:0;max-w"
    b"idth:none}\n}\n</style></head><body>\n<p class="
    b'"no-print"><a href="/">Back to batches</a>\n<'
    b'a href="/calibration/decisions.csv">Download'
    b" calibration\ndecisions as CSV</a>\nUse your b"
    b"rowser's print command for a paper or PDF co"
    b"py; this line\ndoes not print.</p>\n<h1>Printa"
    b"ble calibration decisions</h1>\n<p>Decisions "
    b"4. Corrected 2.\nWithdrawn 1. Restored 1. "
    b"Median calibration decisions per batch: 1.00\n(th"
    b"e middle recorded calibration decision count per"
    b" batch named\nin this register, each such batch w"
    b"eighted equally;\nNIST/SEMATECH e-Handbook 1.3.5."
    b"1, no typical decision count\nimposed).\nMedian ca"
    b"libration decisions per actor across batches: 1."
    b"00\n(the middle recorded calibration decision cou"
    b"nt per named\nactor across batches, each such act"
    b"or weighted equally; a\ndecision with no recorded"
    b" actor stays outside). "
    b"Each entry names the\nbatch, session and task as"
    b" recorded; correcting an entry\noverwrites it"
    b" on the calibration sheet, so this register "
    b"keeps\nthe earlier value, who changed it and "
    b"why. The same recorded\nentries as the decisi"
    b"ons themselves, newest first, read now;\nprin"
    b"ting it changes nothing.</p>\n<table><tr><th>"
    b"Action</th><th>Batch</th><th>Session</th>\n<t"
    b"h>Task</th><th>Change (as recorded)</th><th>"
    b"Reason</th>\n<th>By</th><th>When</th></tr><tr"
    b'><td>corrected</td><td dir="auto">Alpha &lt;'
    b'A&gt; &amp; B</td><td dir="auto">\xd8\xac\xd9\x84\xd8\xb3\xd8\xa9 &l'
    b't;1&gt;</td><td dir="auto">t-1 &lt;x&gt;</td'
    b'><td dir="auto">discussing -&gt; consensus n'
    b'egative</td><td dir="auto">\xd8\xb3\xd8\xa8\xd8\xa8 &lt;7&gt; '
    b'&amp; &quot;quoted&quot;</td><td dir="auto">'
    b"\xd9\x84\xd9\x8a\xd9\x84\xd9\x89</td><td>2026-12-30 10:00</td></tr><"
    b'tr><td>withdrawn</td><td dir="auto">\xd8\xaf\xd9\x81\xd8\xb9\xd8\xa9'
    b' \xd8\xa8</td><td dir="auto">CAL-2</td><td dir="au'
    b'to">t-2</td><td dir="auto">consensus positiv'
    b'e -&gt; withdrawn</td><td dir="auto"></td><t'
    b'd dir="auto"></td><td>2026-12-29 09:00</td><'
    b'/tr><tr><td>restored</td><td dir="auto">Gamm'
    b'a</td><td dir="auto">CAL-3</td><td dir="auto'
    b'">t-3</td><td dir="auto">withdrawn -&gt; con'
    b'sensus positive</td><td dir="auto">session c'
    b'onfirmed</td><td dir="auto">Karim</td><td>20'
    b"26-12-28 08:00</td></tr><tr><td>corrected</t"
    b'd><td dir="auto">Delta</td><td dir="auto">\xd9\x85'
    b'\xd9\x88\xd8\xb6\xd9\x88\xd8\xb9 &lt;4&gt;</td><td dir="auto">packet'
    b' &lt;4&gt;</td><td dir="auto">2 days -&gt; 3'
    b' days</td><td dir="auto">target basis clarif'
    b'ied</td><td dir="auto">QA lead</td><td>2026-'
    b'12-27 07:00</td></tr></table>\n<div class="si'
    b'gn"><div>Prepared by / date</div>\n<div>Revie'
    b"wed by / date</div></div>\n</body></html>"
)
CALIBRATION_EMPTY = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta '
    b'charset="utf-8">\n<title>Printable calibratio'
    b"n decisions</title>\n<style>\nbody{font-family"
    b":system-ui,sans-serif;margin:2rem auto;max-w"
    b"idth:64rem;\npadding:0 1rem;line-height:1.45;"
    b"color:#1a1a1a}\ntable{border-collapse:collaps"
    b"e;margin:.6rem 0;width:100%}\ntd,th{border:1p"
    b"x solid #bbb;padding:.3rem .55rem;text-align"
    b":left}\n.sign{margin-top:2.5rem;display:flex;"
    b"gap:3rem}\n.sign div{flex:1;border-top:1px so"
    b"lid #1a1a1a;padding-top:.3rem}\n@media print{"
    b"\n.no-print{display:none}\nbody{margin:0;max-w"
    b"idth:none}\n}\n</style></head><body>\n<p class="
    b'"no-print"><a href="/">Back to batches</a>\n<'
    b'a href="/calibration/decisions.csv">Download'
    b" calibration\ndecisions as CSV</a>\nUse your b"
    b"rowser's print command for a paper or PDF co"
    b"py; this line\ndoes not print.</p>\n<h1>Printa"
    b"ble calibration decisions</h1>\n<p>Decisions "
    b"0. Corrected 0.\nWithdrawn 0. Restored 0. "
    b"Median calibration decisions per batch: undefine"
    b"d\n(the middle recorded calibration decision coun"
    b"t per batch named\nin this register, each such ba"
    b"tch weighted equally;\nNIST/SEMATECH e-Handbook 1"
    b".3.5.1, no typical decision count\nimposed).\nMedi"
    b"an calibration decisions per actor across batche"
    b"s: undefined\n(the middle recorded calibration de"
    b"cision count per named\nactor across batches, eac"
    b"h such actor weighted equally; a\ndecision with n"
    b"o recorded actor stays outside). "
    b"Each entry names the\nbatch, session and task as"
    b" recorded; correcting an entry\noverwrites it"
    b" on the calibration sheet, so this register "
    b"keeps\nthe earlier value, who changed it and "
    b"why. The same recorded\nentries as the decisi"
    b"ons themselves, newest first, read now;\nprin"
    b"ting it changes nothing.</p>\n<table><tr><th>"
    b"Action</th><th>Batch</th><th>Session</th>\n<t"
    b"h>Task</th><th>Change (as recorded)</th><th>"
    b"Reason</th>\n<th>By</th><th>When</th></tr><tr"
    b'><td colspan="8">No calibration decision has'
    b" been recorded.</td></tr></table>\n<div class"
    b'="sign"><div>Prepared by / date</div>\n<div>R'
    b"eviewed by / date</div></div>\n</body></html>"
)
# Hand medians: batches 1,1,1,1 -> 1.00; named actors 1,1,1
# (None actor outside) -> 1.00; empty -> undefined, never 0.
REVIEW_SLA_POPULATED = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta char'
    b'set="utf-8">\n<title>Printable review turnaround '
    b"decisions</title>\n<style>\nbody{font-family:syste"
    b"m-ui,sans-serif;margin:2rem auto;max-width:64rem"
    b";\npadding:0 1rem;line-height:1.45;color:#1a1a1a}"
    b"\ntable{border-collapse:collapse;margin:.6rem 0;w"
    b"idth:100%}\ntd,th{border:1px solid #bbb;padding:."
    b"3rem .55rem;text-align:left}\n.sign{margin-top:2."
    b"5rem;display:flex;gap:3rem}\n.sign div{flex:1;bor"
    b"der-top:1px solid #1a1a1a;padding-top:.3rem}\n@me"
    b"dia print{\n.no-print{display:none}\nbody{margin:0"
    b";max-width:none}\n}\n</style></head><body>\n<p clas"
    b's="no-print"><a href="/">Back to batches</a>\n<a '
    b'href="/review-sla/decisions.csv">Download review'
    b" turnaround\ndecisions as CSV</a>\nUse your browse"
    b"r's print command for a paper or PDF copy; this "
    b"line\ndoes not print.</p>\n<h1>Printable review tu"
    b"rnaround decisions</h1>\n<p>Decisions 4. Correcte"
    b"d 2.\nWithdrawn 1. Restored 1. Median review turn"
    b"around decisions per batch: 1.00\n(the middle rec"
    b"orded review turnaround decision count per batch"
    b"\nnamed in this register, each such batch weighte"
    b"d equally;\nNIST/SEMATECH e-Handbook 1.3.5.1, no "
    b"typical decision count\nimposed).\nMedian review t"
    b"urnaround decisions per actor across batches: 1."
    b"00\n(the middle recorded review turnaround decisi"
    b"on count per named\nactor across batches, each su"
    b"ch actor weighted equally; a\ndecision with no re"
    b"corded actor stays outside). Each entry names th"
    b"e\nbatch and target basis or packet as recorded; "
    b"correcting one\noverwrites it on the turnaround s"
    b"heet, so this register keeps\nthe earlier value, "
    b"who changed it and why. The same recorded\nentrie"
    b"s as the decisions themselves, newest first, rea"
    b"d now;\nprinting it changes nothing.</p>\n<table><"
    b"tr><th>Action</th><th>Batch</th><th>Subject</th>"
    b"\n<th>Target basis / packet</th><th>Change (as re"
    b"corded)</th><th>Reason</th>\n<th>By</th><th>When<"
    b'/th></tr><tr><td>corrected</td><td dir="auto">Al'
    b"pha &lt;A&gt; &amp; B</td><td>\xd8\xac\xd9\x84\xd8\xb3\xd8\xa9 &lt;1&gt;"
    b'</td><td dir="auto">t-1 &lt;x&gt;</td><td dir="a'
    b'uto">discussing -&gt; consensus negative</td><td'
    b' dir="auto">\xd8\xb3\xd8\xa8\xd8\xa8 &lt;7&gt; &amp; &quot;quoted&'
    b'quot;</td><td dir="auto">\xd9\x84\xd9\x8a\xd9\x84\xd9\x89</td><td>2026-1'
    b"2-30 10:00</td></tr><tr><td>withdrawn</td><td di"
    b'r="auto">\xd8\xaf\xd9\x81\xd8\xb9\xd8\xa9 \xd8\xa8</td><td>CAL-2</td><td dir="'
    b'auto">t-2</td><td dir="auto">consensus positive '
    b'-&gt; withdrawn</td><td dir="auto"></td><td dir='
    b'"auto"></td><td>2026-12-29 09:00</td></tr><tr><t'
    b'd>restored</td><td dir="auto">Gamma</td><td>CAL-'
    b'3</td><td dir="auto">t-3</td><td dir="auto">with'
    b'drawn -&gt; consensus positive</td><td dir="auto'
    b'">session confirmed</td><td dir="auto">Karim</td'
    b"><td>2026-12-28 08:00</td></tr><tr><td>corrected"
    b'</td><td dir="auto">Delta</td><td>\xd9\x85\xd9\x88\xd8\xb6\xd9\x88\xd8\xb9 &lt'
    b';4&gt;</td><td dir="auto">packet &lt;4&gt;</td><'
    b'td dir="auto">2 days -&gt; 3 days</td><td dir="a'
    b'uto">target basis clarified</td><td dir="auto">Q'
    b"A lead</td><td>2026-12-27 07:00</td></tr></table"
    b'>\n<div class="sign"><div>Prepared by / date</div'
    b">\n<div>Reviewed by / date</div></div>\n</body></h"
    b"tml>"
)
REVIEW_SLA_EMPTY = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta char'
    b'set="utf-8">\n<title>Printable review turnaround '
    b"decisions</title>\n<style>\nbody{font-family:syste"
    b"m-ui,sans-serif;margin:2rem auto;max-width:64rem"
    b";\npadding:0 1rem;line-height:1.45;color:#1a1a1a}"
    b"\ntable{border-collapse:collapse;margin:.6rem 0;w"
    b"idth:100%}\ntd,th{border:1px solid #bbb;padding:."
    b"3rem .55rem;text-align:left}\n.sign{margin-top:2."
    b"5rem;display:flex;gap:3rem}\n.sign div{flex:1;bor"
    b"der-top:1px solid #1a1a1a;padding-top:.3rem}\n@me"
    b"dia print{\n.no-print{display:none}\nbody{margin:0"
    b";max-width:none}\n}\n</style></head><body>\n<p clas"
    b's="no-print"><a href="/">Back to batches</a>\n<a '
    b'href="/review-sla/decisions.csv">Download review'
    b" turnaround\ndecisions as CSV</a>\nUse your browse"
    b"r's print command for a paper or PDF copy; this "
    b"line\ndoes not print.</p>\n<h1>Printable review tu"
    b"rnaround decisions</h1>\n<p>Decisions 0. Correcte"
    b"d 0.\nWithdrawn 0. Restored 0. Median review turn"
    b"around decisions per batch: undefined\n(the middl"
    b"e recorded review turnaround decision count per "
    b"batch\nnamed in this register, each such batch we"
    b"ighted equally;\nNIST/SEMATECH e-Handbook 1.3.5.1"
    b", no typical decision count\nimposed).\nMedian rev"
    b"iew turnaround decisions per actor across batche"
    b"s: undefined\n(the middle recorded review turnaro"
    b"und decision count per named\nactor across batche"
    b"s, each such actor weighted equally; a\ndecision "
    b"with no recorded actor stays outside). Each entr"
    b"y names the\nbatch and target basis or packet as "
    b"recorded; correcting one\noverwrites it on the tu"
    b"rnaround sheet, so this register keeps\nthe earli"
    b"er value, who changed it and why. The same recor"
    b"ded\nentries as the decisions themselves, newest "
    b"first, read now;\nprinting it changes nothing.</p"
    b">\n<table><tr><th>Action</th><th>Batch</th><th>Su"
    b"bject</th>\n<th>Target basis / packet</th><th>Cha"
    b"nge (as recorded)</th><th>Reason</th>\n<th>By</th"
    b'><th>When</th></tr><tr><td colspan="8">No review'
    b" turnaround decision has been recorded.</td></tr"
    b'></table>\n<div class="sign"><div>Prepared by / d'
    b"ate</div>\n<div>Reviewed by / date</div></div>\n</"
    b"body></html>"
)


class ValueChangeDecisionPrintPageGoldenTest(unittest.TestCase):
    def test_calibration_sheet_bytes(self) -> None:
        populated = calibration_sheet(entries("session_ref", "external_id"))
        self.assertEqual(populated, CALIBRATION_POPULATED)
        self.assertEqual(calibration_sheet([]), CALIBRATION_EMPTY)
        # Session cell keeps dir="auto": 6 such cells x 4 rows.
        self.assertEqual(populated.count(b'dir="auto"'), 24)
        self.assertIn("جلسة &lt;1&gt;".encode(), populated)

    def test_review_sla_sheet_bytes(self) -> None:
        populated = review_sla_sheet(entries("subject", "detail"))
        self.assertEqual(populated, REVIEW_SLA_POPULATED)
        self.assertEqual(review_sla_sheet([]), REVIEW_SLA_EMPTY)
        # Subject cell has no dir="auto": 5 such cells x 4 rows,
        # and the Arabic subject prints in a plain cell.
        self.assertEqual(populated.count(b'dir="auto"'), 20)
        self.assertIn("<td>موضوع &lt;4&gt;</td>".encode(), populated)


if __name__ == "__main__":
    unittest.main()
