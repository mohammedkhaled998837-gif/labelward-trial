"""Golden bytes for the instruction-attachment / quality-bar sheets (4263).

Both sheets print through the shared ``all_action_decision_print_page``
helper; these bytes are both sheets exactly as they printed before
the unification. Populated is 3 entries by hand per sheet, both
count actions present so a swapped count key cannot pass silently:
instruction attached 2 + detached 1, quality bar set 2 + cleared 1,
with Arabic text, markup to escape, and ``None``/empty detail and
actor fields (printed ``not recorded``); empty is Decisions 0 with
the colspan-5 empty row. Any drift in the shared scaffolding, the
counts, or either sheet's own words fails here.
"""

import types
import unittest
from typing import cast

from labelward.pages.all_instruction_attachment_decisions_print import (
    AllInstructionAttachmentDecisionsPrintPagesMixin4055,
)
from labelward.pages.all_quality_bar_decisions_print import (
    AllQualityBarDecisionsPrintPagesMixin4035,
)


def entries(first_action: str, second_action: str) -> list[dict[str, str | None]]:
    return [
        {
            "batch_name": "Alpha <A> & B",
            "action": first_action,
            "detail": 'سبب <7> & "quoted"',
            "actor": "ليلى",
            "created_at": "2026-12-30 10:00",
        },
        {
            "batch_name": "دفعة ب",
            "action": second_action,
            "detail": None,
            "actor": None,
            "created_at": "2026-12-29 09:00",
        },
        {
            "batch_name": "Gamma",
            "action": first_action,
            "detail": "",
            "actor": "Karim",
            "created_at": "2026-12-28 08:00",
        },
    ]


def instruction_sheet(rows: list[dict[str, str | None]]) -> bytes:
    page = AllInstructionAttachmentDecisionsPrintPagesMixin4055()
    page.store = types.SimpleNamespace(
        list_instruction_attachment_decision_events4055=lambda: rows
    )
    return cast(bytes, page.all_instruction_attachment_decisions_print_page4055())


def quality_sheet(rows: list[dict[str, str | None]]) -> bytes:
    page = AllQualityBarDecisionsPrintPagesMixin4035()
    page.store = types.SimpleNamespace(
        list_quality_bar_decision_events4035=lambda: rows
    )
    return cast(bytes, page.all_quality_bar_decisions_print_page4035())


# Hand medians: batches 1,1,1,1 -> 1.00; named actors 1,1,1
# (None actor outside) -> 1.00; empty -> undefined, never 0.
INSTRUCTION_POPULATED = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta char'
    b'set="utf-8">\n<title>Printable instruction-attach'
    b"ment decisions</title>\n<style>\nbody{font-family:"
    b"system-ui,sans-serif;margin:2rem auto;max-width:"
    b"56rem;\npadding:0 1rem;line-height:1.45;color:#1a"
    b"1a1a}\ntable{border-collapse:collapse;margin:.6re"
    b"m 0;width:100%}\ntd,th{border:1px solid #bbb;padd"
    b"ing:.3rem .55rem;text-align:left}\n.sign{margin-t"
    b"op:2.5rem;display:flex;gap:3rem}\n.sign div{flex:"
    b"1;border-top:1px solid #1a1a1a;padding-top:.3rem"
    b"}\n@media print{\n.no-print{display:none}\nbody{mar"
    b"gin:0;max-width:none}\n}\n</style></head><body>\n<p"
    b' class="no-print"><a href="/">Back to batches</a'
    b'>\n<a href="/instruction-attachment-decisions.csv'
    b'">Download instruction-attachment\ndecisions as C'
    b"SV</a>\nUse your browser's print command for a pa"
    b"per or PDF copy; this line\ndoes not print.</p>\n<"
    b"h1>Printable instruction-attachment decisions</h"
    b"1>\n<p>Decisions 3 = Attached 2 + Detached 1. Med"
    b"ian instruction-attachment decisions per batch: "
    b"1.00\n(the middle recorded attach/detach decision"
    b" count per\nbatch named in this register, each su"
    b"ch batch weighted\nequally; NIST/SEMATECH e-Handb"
    b"ook 1.3.5.1, no typical\ndecision count imposed)."
    b" Median instruction-attachment decisions per act"
    b"or across batches: 1.00\n(the middle recorded att"
    b"ach/detach decision count per\nnamed actor across"
    b" batches, each such actor weighted\nequally; a de"
    b"cision with no recorded actor stays outside). Ea"
    b"ch entry\nnames the batch as recorded now, the ac"
    b"tion, the recorded detail,\nand who decided, newe"
    b"st first, read now; printing it\nattaches and det"
    b"aches nothing.</p>\n<table><tr><th>Batch</th><th>"
    b"Action</th>\n<th>Detail (as recorded)</th><th>By<"
    b'/th><th>When</th></tr><tr><td dir="auto">Alpha &'
    b'lt;A&gt; &amp; B</td><td>attached</td><td dir="a'
    b'uto">\xd8\xb3\xd8\xa8\xd8\xa8 &lt;7&gt; &amp; &quot;quoted&quot;</'
    b'td><td dir="auto">\xd9\x84\xd9\x8a\xd9\x84\xd9\x89</td><td>2026-12-30 10'
    b':00</td></tr><tr><td dir="auto">\xd8\xaf\xd9\x81\xd8\xb9\xd8\xa9 \xd8\xa8</td>'
    b'<td>detached</td><td dir="auto">not recorded</td'
    b'><td dir="auto">not recorded</td><td>2026-12-29 '
    b'09:00</td></tr><tr><td dir="auto">Gamma</td><td>'
    b'attached</td><td dir="auto">not recorded</td><td'
    b' dir="auto">Karim</td><td>2026-12-28 08:00</td><'
    b'/tr></table>\n<div class="sign"><div>Prepared by '
    b"/ date</div>\n<div>Reviewed by / date</div></div>"
    b"\n</body></html>"
)
INSTRUCTION_EMPTY = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta char'
    b'set="utf-8">\n<title>Printable instruction-attach'
    b"ment decisions</title>\n<style>\nbody{font-family:"
    b"system-ui,sans-serif;margin:2rem auto;max-width:"
    b"56rem;\npadding:0 1rem;line-height:1.45;color:#1a"
    b"1a1a}\ntable{border-collapse:collapse;margin:.6re"
    b"m 0;width:100%}\ntd,th{border:1px solid #bbb;padd"
    b"ing:.3rem .55rem;text-align:left}\n.sign{margin-t"
    b"op:2.5rem;display:flex;gap:3rem}\n.sign div{flex:"
    b"1;border-top:1px solid #1a1a1a;padding-top:.3rem"
    b"}\n@media print{\n.no-print{display:none}\nbody{mar"
    b"gin:0;max-width:none}\n}\n</style></head><body>\n<p"
    b' class="no-print"><a href="/">Back to batches</a'
    b'>\n<a href="/instruction-attachment-decisions.csv'
    b'">Download instruction-attachment\ndecisions as C'
    b"SV</a>\nUse your browser's print command for a pa"
    b"per or PDF copy; this line\ndoes not print.</p>\n<"
    b"h1>Printable instruction-attachment decisions</h"
    b"1>\n<p>Decisions 0 = Attached 0 + Detached 0. Med"
    b"ian instruction-attachment decisions per batch: "
    b"undefined\n(the middle recorded attach/detach dec"
    b"ision count per\nbatch named in this register, ea"
    b"ch such batch weighted\nequally; NIST/SEMATECH e-"
    b"Handbook 1.3.5.1, no typical\ndecision count impo"
    b"sed). Median instruction-attachment decisions pe"
    b"r actor across batches: undefined\n(the middle re"
    b"corded attach/detach decision count per\nnamed ac"
    b"tor across batches, each such actor weighted\nequ"
    b"ally; a decision with no recorded actor stays ou"
    b"tside). Each entry\nnames the batch as recorded n"
    b"ow, the action, the recorded detail,\nand who dec"
    b"ided, newest first, read now; printing it\nattach"
    b"es and detaches nothing.</p>\n<table><tr><th>Batc"
    b"h</th><th>Action</th>\n<th>Detail (as recorded)</"
    b"th><th>By</th><th>When</th></tr><tr><td colspan="
    b'"5">No instruction-attachment decision has been '
    b'recorded.</td></tr></table>\n<div class="sign"><d'
    b"iv>Prepared by / date</div>\n<div>Reviewed by / d"
    b"ate</div></div>\n</body></html>"
)
QUALITY_POPULATED = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta char'
    b'set="utf-8">\n<title>Printable quality-bar decisi'
    b"ons</title>\n<style>\nbody{font-family:system-ui,s"
    b"ans-serif;margin:2rem auto;max-width:56rem;\npadd"
    b"ing:0 1rem;line-height:1.45;color:#1a1a1a}\ntable"
    b"{border-collapse:collapse;margin:.6rem 0;width:1"
    b"00%}\ntd,th{border:1px solid #bbb;padding:.3rem ."
    b"55rem;text-align:left}\n.sign{margin-top:2.5rem;d"
    b"isplay:flex;gap:3rem}\n.sign div{flex:1;border-to"
    b"p:1px solid #1a1a1a;padding-top:.3rem}\n@media pr"
    b"int{\n.no-print{display:none}\nbody{margin:0;max-w"
    b'idth:none}\n}\n</style></head><body>\n<p class="no-'
    b'print"><a href="/">Back to batches</a>\n<a href="'
    b'/quality-bar-decisions.csv">Download quality-bar'
    b"\ndecisions as CSV</a>\nUse your browser's print c"
    b"ommand for a paper or PDF copy; this line\ndoes n"
    b"ot print.</p>\n<h1>Printable quality-bar decision"
    b"s</h1>\n<p>Decisions 3 = Set 2 + Cleared 1. "
    b"Median quality-bar decisions per batch: 1.00\n(th"
    b"e middle recorded quality-bar set/cleared decisi"
    b"on count per\nbatch named in this register, each "
    b"such batch weighted equally;\nNIST/SEMATECH e-Han"
    b"dbook 1.3.5.1, no typical decision count\nimposed"
    b").\nMedian quality-bar decisions per actor across"
    b" batches: 1.00\n(the middle recorded quality-bar "
    b"decision count per named actor\nacross batches, e"
    b"ach such actor weighted equally; a decision\nwith"
    b" no recorded actor stays outside). "
    b"Each entry\nnames the batch as recorded now, the actio"
    b"n, the recorded detail,\nand who decided, newest "
    b"first, read now; printing it sets and\nclears no "
    b"bar.</p>\n<table><tr><th>Batch</th><th>Action</th"
    b">\n<th>Detail (as recorded)</th><th>By</th><th>Wh"
    b'en</th></tr><tr><td dir="auto">Alpha &lt;A&gt; &'
    b'amp; B</td><td>set</td><td dir="auto">\xd8\xb3\xd8\xa8\xd8\xa8 &lt'
    b';7&gt; &amp; &quot;quoted&quot;</td><td dir="aut'
    b'o">\xd9\x84\xd9\x8a\xd9\x84\xd9\x89</td><td>2026-12-30 10:00</td></tr><t'
    b'r><td dir="auto">\xd8\xaf\xd9\x81\xd8\xb9\xd8\xa9 \xd8\xa8</td><td>cleared</td'
    b'><td dir="auto">not recorded</td><td dir="auto">'
    b"not recorded</td><td>2026-12-29 09:00</td></tr><"
    b'tr><td dir="auto">Gamma</td><td>set</td><td dir='
    b'"auto">not recorded</td><td dir="auto">Karim</td'
    b"><td>2026-12-28 08:00</td></tr></table>\n<div cla"
    b'ss="sign"><div>Prepared by / date</div>\n<div>Rev'
    b"iewed by / date</div></div>\n</body></html>"
)
QUALITY_EMPTY = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta char'
    b'set="utf-8">\n<title>Printable quality-bar decisi'
    b"ons</title>\n<style>\nbody{font-family:system-ui,s"
    b"ans-serif;margin:2rem auto;max-width:56rem;\npadd"
    b"ing:0 1rem;line-height:1.45;color:#1a1a1a}\ntable"
    b"{border-collapse:collapse;margin:.6rem 0;width:1"
    b"00%}\ntd,th{border:1px solid #bbb;padding:.3rem ."
    b"55rem;text-align:left}\n.sign{margin-top:2.5rem;d"
    b"isplay:flex;gap:3rem}\n.sign div{flex:1;border-to"
    b"p:1px solid #1a1a1a;padding-top:.3rem}\n@media pr"
    b"int{\n.no-print{display:none}\nbody{margin:0;max-w"
    b'idth:none}\n}\n</style></head><body>\n<p class="no-'
    b'print"><a href="/">Back to batches</a>\n<a href="'
    b'/quality-bar-decisions.csv">Download quality-bar'
    b"\ndecisions as CSV</a>\nUse your browser's print c"
    b"ommand for a paper or PDF copy; this line\ndoes n"
    b"ot print.</p>\n<h1>Printable quality-bar decision"
    b"s</h1>\n<p>Decisions 0 = Set 0 + Cleared 0. "
    b"Median quality-bar decisions per batch: undefine"
    b"d\n(the middle recorded quality-bar set/cleared d"
    b"ecision count per\nbatch named in this register, "
    b"each such batch weighted equally;\nNIST/SEMATECH "
    b"e-Handbook 1.3.5.1, no typical decision count\nim"
    b"posed).\nMedian quality-bar decisions per actor a"
    b"cross batches: undefined\n(the middle recorded qu"
    b"ality-bar decision count per named actor\nacross "
    b"batches, each such actor weighted equally; a dec"
    b"ision\nwith no recorded actor stays outside). "
    b"Each entry\nnames the batch as recorded now, the actio"
    b"n, the recorded detail,\nand who decided, newest "
    b"first, read now; printing it sets and\nclears no "
    b"bar.</p>\n<table><tr><th>Batch</th><th>Action</th"
    b">\n<th>Detail (as recorded)</th><th>By</th><th>Wh"
    b'en</th></tr><tr><td colspan="5">No quality-bar d'
    b"ecision has been recorded.</td></tr></table>\n<di"
    b'v class="sign"><div>Prepared by / date</div>\n<di'
    b"v>Reviewed by / date</div></div>\n</body></html>"
)


class AllActionDecisionPrintPageGoldenTest(unittest.TestCase):
    def test_instruction_attachment_sheet_bytes(self) -> None:
        self.assertEqual(
            instruction_sheet(entries("attached", "detached")),
            INSTRUCTION_POPULATED,
        )
        self.assertEqual(instruction_sheet([]), INSTRUCTION_EMPTY)

    def test_quality_bar_sheet_bytes(self) -> None:
        self.assertEqual(quality_sheet(entries("set", "cleared")), QUALITY_POPULATED)
        self.assertEqual(quality_sheet([]), QUALITY_EMPTY)


if __name__ == "__main__":
    unittest.main()
