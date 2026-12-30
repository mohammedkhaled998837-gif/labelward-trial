"""Golden bytes for the rework queue / span review print sheets (4236).

Both sheets print through the shared ``queue_decision_print_page``
helper; these bytes are both sheets exactly as they printed before
the unification. Populated is 4 entries by hand: corrected 2 +
withdrawn 1 + restored 1, with Arabic text, markup to escape, and
``None`` reason/actor fields (printed as empty cells); empty is
Decisions 0 with the colspan-8 empty row. The rework sheet reads
the ``item``/``assignee`` row keys, the span review sheet the
``task``/``reviewer`` keys; any drift in the shared scaffolding,
the counts, or either sheet's own words fails here.
"""

import types
import unittest
from typing import cast

from labelward.pages.rework_queue_decisions_print import (
    ReworkQueueDecisionsPrintPagesMixin,
)
from labelward.pages.span_review_decisions_print import (
    SpanReviewDecisionsPrintPagesMixin,
)


def entries(subject_key: str, person_key: str) -> list[dict[str, str | None]]:
    return [
        {
            "batch_name": "Alpha <A> & B",
            subject_key: "t-1 <x>",
            person_key: "سارة <lead>",
            "old_value": "open",
            "new_value": "done",
            "reason": 'سبب <7> & "quoted"',
            "actor": "ليلى",
            "created_at": "2026-12-30 10:00",
        },
        {
            "batch_name": "دفعة ب",
            subject_key: "t-2",
            person_key: "Omar",
            "old_value": "standing",
            "new_value": "withdrawn",
            "reason": None,
            "actor": None,
            "created_at": "2026-12-29 09:00",
        },
        {
            "batch_name": "Gamma",
            subject_key: "t-3",
            person_key: "Dana",
            "old_value": "withdrawn",
            "new_value": "standing",
            "reason": "back in the queue",
            "actor": "Karim",
            "created_at": "2026-12-28 08:00",
        },
        {
            "batch_name": "Delta",
            subject_key: "t-4",
            person_key: "Mona",
            "old_value": "done",
            "new_value": "open",
            "reason": "reopened",
            "actor": "QA lead",
            "created_at": "2026-12-27 07:00",
        },
    ]


def rework_sheet(rows: list[dict[str, str | None]]) -> bytes:
    page = ReworkQueueDecisionsPrintPagesMixin()
    page.store = types.SimpleNamespace(list_rework_queue_decision_events=lambda: rows)
    return cast(bytes, page.rework_queue_decisions_print_page())


def span_sheet(rows: list[dict[str, str | None]]) -> bytes:
    page = SpanReviewDecisionsPrintPagesMixin()
    page.store = types.SimpleNamespace(list_span_review_decision_events=lambda: rows)
    return cast(bytes, page.span_review_decisions_print_page())


# Hand medians: batches 1,1,1,1 -> 1.00; named actors 1,1,1
# (None actor outside) -> 1.00; empty -> undefined, never 0.
REWORK_POPULATED = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta char'
    b'set="utf-8">\n<title>Printable rework queue decis'
    b"ions</title>\n<style>\nbody{font-family:system-ui,"
    b"sans-serif;margin:2rem auto;max-width:56rem;\npad"
    b"ding:0 1rem;line-height:1.45;color:#1a1a1a}\ntabl"
    b"e{border-collapse:collapse;margin:.6rem 0;width:"
    b"100%}\ntd,th{border:1px solid #bbb;padding:.3rem "
    b".55rem;text-align:left}\n.sign{margin-top:2.5rem;"
    b"display:flex;gap:3rem}\n.sign div{flex:1;border-t"
    b"op:1px solid #1a1a1a;padding-top:.3rem}\n@media p"
    b"rint{\n.no-print{display:none}\nbody{margin:0;max-"
    b'width:none}\n}\n</style></head><body>\n<p class="no'
    b'-print"><a href="/">Back to batches</a>\n<a href='
    b'"/rework-queue/decisions.csv">Download rework qu'
    b"eue\ndecisions as CSV</a>\nUse your browser's prin"
    b"t command for a paper or PDF copy; this line\ndoe"
    b"s not print.</p>\n<h1>Printable rework queue deci"
    b"sions</h1>\n<p>Decisions 4. Corrected 2.\nWithdraw"
    b"n 1. Restored 1. Median rework queue decisions p"
    b"er batch: 1.00\n(the middle recorded rework queue"
    b" decision count per batch\nnamed in this register"
    b", each such batch weighted equally;\nNIST/SEMATEC"
    b"H e-Handbook 1.3.5.1, no typical decision count\n"
    b"imposed).\nMedian rework queue decisions per acto"
    b"r across batches: 1.00\n(the middle recorded rewo"
    b"rk queue decision count per named\nactor across b"
    b"atches, each such actor weighted equally;\nNIST/S"
    b"EMATECH e-Handbook 1.3.5.1, no typical decision "
    b"count\nimposed). Each entry names the\nbatch, the "
    b"item and the assignee as recorded now, with the "
    b"old and\nnew values, the reason, and who decided,"
    b" newest first, read now;\nprinting it changes not"
    b"hing.</p>\n<table><tr><th>Action</th><th>Batch</t"
    b"h><th>Item</th>\n<th>Assignee</th><th>Change (as "
    b"recorded)</th><th>Reason</th>\n<th>By</th><th>Whe"
    b'n</th></tr><tr><td>corrected</td><td dir="auto">'
    b'Alpha &lt;A&gt; &amp; B</td><td dir="auto">t-1 &'
    b'lt;x&gt;</td><td dir="auto">\xd8\xb3\xd8\xa7\xd8\xb1\xd8\xa9 &lt;lead&gt'
    b';</td><td dir="auto">open -&gt; done</td><td dir'
    b'="auto">\xd8\xb3\xd8\xa8\xd8\xa8 &lt;7&gt; &amp; &quot;quoted&quot'
    b';</td><td dir="auto">\xd9\x84\xd9\x8a\xd9\x84\xd9\x89</td><td>2026-12-30'
    b' 10:00</td></tr><tr><td>withdrawn</td><td dir="a'
    b'uto">\xd8\xaf\xd9\x81\xd8\xb9\xd8\xa9 \xd8\xa8</td><td dir="auto">t-2</td><td '
    b'dir="auto">Omar</td><td dir="auto">standing -&gt'
    b'; withdrawn</td><td dir="auto"></td><td dir="aut'
    b'o"></td><td>2026-12-29 09:00</td></tr><tr><td>re'
    b'stored</td><td dir="auto">Gamma</td><td dir="aut'
    b'o">t-3</td><td dir="auto">Dana</td><td dir="auto'
    b'">withdrawn -&gt; standing</td><td dir="auto">ba'
    b'ck in the queue</td><td dir="auto">Karim</td><td'
    b">2026-12-28 08:00</td></tr><tr><td>corrected</td"
    b'><td dir="auto">Delta</td><td dir="auto">t-4</td'
    b'><td dir="auto">Mona</td><td dir="auto">done -&g'
    b't; open</td><td dir="auto">reopened</td><td dir='
    b'"auto">QA lead</td><td>2026-12-27 07:00</td></tr'
    b'></table>\n<div class="sign"><div>Prepared by / d'
    b"ate</div>\n<div>Reviewed by / date</div></div>\n</"
    b"body></html>"
)
REWORK_EMPTY = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta char'
    b'set="utf-8">\n<title>Printable rework queue decis'
    b"ions</title>\n<style>\nbody{font-family:system-ui,"
    b"sans-serif;margin:2rem auto;max-width:56rem;\npad"
    b"ding:0 1rem;line-height:1.45;color:#1a1a1a}\ntabl"
    b"e{border-collapse:collapse;margin:.6rem 0;width:"
    b"100%}\ntd,th{border:1px solid #bbb;padding:.3rem "
    b".55rem;text-align:left}\n.sign{margin-top:2.5rem;"
    b"display:flex;gap:3rem}\n.sign div{flex:1;border-t"
    b"op:1px solid #1a1a1a;padding-top:.3rem}\n@media p"
    b"rint{\n.no-print{display:none}\nbody{margin:0;max-"
    b'width:none}\n}\n</style></head><body>\n<p class="no'
    b'-print"><a href="/">Back to batches</a>\n<a href='
    b'"/rework-queue/decisions.csv">Download rework qu'
    b"eue\ndecisions as CSV</a>\nUse your browser's prin"
    b"t command for a paper or PDF copy; this line\ndoe"
    b"s not print.</p>\n<h1>Printable rework queue deci"
    b"sions</h1>\n<p>Decisions 0. Corrected 0.\nWithdraw"
    b"n 0. Restored 0. Median rework queue decisions p"
    b"er batch: undefined\n(the middle recorded rework "
    b"queue decision count per batch\nnamed in this reg"
    b"ister, each such batch weighted equally;\nNIST/SE"
    b"MATECH e-Handbook 1.3.5.1, no typical decision c"
    b"ount\nimposed).\nMedian rework queue decisions per"
    b" actor across batches: undefined\n(the middle rec"
    b"orded rework queue decision count per named\nacto"
    b"r across batches, each such actor weighted equal"
    b"ly;\nNIST/SEMATECH e-Handbook 1.3.5.1, no typical"
    b" decision count\nimposed). Each entry names the\nb"
    b"atch, the item and the assignee as recorded now,"
    b" with the old and\nnew values, the reason, and wh"
    b"o decided, newest first, read now;\nprinting it c"
    b"hanges nothing.</p>\n<table><tr><th>Action</th><t"
    b"h>Batch</th><th>Item</th>\n<th>Assignee</th><th>C"
    b"hange (as recorded)</th><th>Reason</th>\n<th>By</"
    b'th><th>When</th></tr><tr><td colspan="8">No rewo'
    b"rk queue decision has been recorded.</td></tr></"
    b'table>\n<div class="sign"><div>Prepared by / date'
    b"</div>\n<div>Reviewed by / date</div></div>\n</bod"
    b"y></html>"
)
SPAN_POPULATED = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta char'
    b'set="utf-8">\n<title>Printable span review decisi'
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
    b'/span-review/decisions.csv">Download span review'
    b"\ndecisions as CSV</a>\nUse your browser's print c"
    b"ommand for a paper or PDF copy; this line\ndoes n"
    b"ot print.</p>\n<h1>Printable span review decision"
    b"s</h1>\n<p>Decisions 4. Corrected 2.\nWithdrawn 1."
    b" Restored 1. Median span review decisions per ba"
    b"tch: 1.00\n(the middle recorded span review decis"
    b"ion count per batch named\nin this register, each"
    b" such batch weighted equally;\nNIST/SEMATECH e-Ha"
    b"ndbook 1.3.5.1, no typical decision count\nimpose"
    b"d). Median span review decisions per actor acros"
    b"s batches: 1.00\n(the middle recorded span review"
    b" decision count per named actor\nacross batches, "
    b"each such actor weighted equally;\nNIST/SEMATECH "
    b"e-Handbook 1.3.5.1, no typical decision count\nim"
    b"posed; a decision with no recorded actor stays o"
    b"utside the\nmedian with no actor invented for it,"
    b" an actor with no recorded\ndecision is not inven"
    b"ted as a zero, and with no named actor at\nall th"
    b"e median is undefined, never zero). Each entry n"
    b"ames the\nbatch and the task and reviewer as reco"
    b"rded now, with the old and\nnew values, the reaso"
    b"n, and who decided, newest first, read now;\nprin"
    b"ting it changes nothing.</p>\n<table><tr><th>Acti"
    b"on</th><th>Batch</th><th>Task</th>\n<th>Reviewer<"
    b"/th><th>Change (as recorded)</th><th>Reason</th>"
    b"\n<th>By</th><th>When</th></tr><tr><td>corrected<"
    b'/td><td dir="auto">Alpha &lt;A&gt; &amp; B</td><'
    b'td dir="auto">t-1 &lt;x&gt;</td><td dir="auto">\xd8'
    b'\xb3\xd8\xa7\xd8\xb1\xd8\xa9 &lt;lead&gt;</td><td dir="auto">open -&g'
    b't; done</td><td dir="auto">\xd8\xb3\xd8\xa8\xd8\xa8 &lt;7&gt; &amp'
    b'; &quot;quoted&quot;</td><td dir="auto">\xd9\x84\xd9\x8a\xd9\x84\xd9\x89'
    b"</td><td>2026-12-30 10:00</td></tr><tr><td>withd"
    b'rawn</td><td dir="auto">\xd8\xaf\xd9\x81\xd8\xb9\xd8\xa9 \xd8\xa8</td><td dir='
    b'"auto">t-2</td><td dir="auto">Omar</td><td dir="'
    b'auto">standing -&gt; withdrawn</td><td dir="auto'
    b'"></td><td dir="auto"></td><td>2026-12-29 09:00<'
    b'/td></tr><tr><td>restored</td><td dir="auto">Gam'
    b'ma</td><td dir="auto">t-3</td><td dir="auto">Dan'
    b'a</td><td dir="auto">withdrawn -&gt; standing</t'
    b'd><td dir="auto">back in the queue</td><td dir="'
    b'auto">Karim</td><td>2026-12-28 08:00</td></tr><t'
    b'r><td>corrected</td><td dir="auto">Delta</td><td'
    b' dir="auto">t-4</td><td dir="auto">Mona</td><td '
    b'dir="auto">done -&gt; open</td><td dir="auto">re'
    b'opened</td><td dir="auto">QA lead</td><td>2026-1'
    b'2-27 07:00</td></tr></table>\n<div class="sign"><'
    b"div>Prepared by / date</div>\n<div>Reviewed by / "
    b"date</div></div>\n</body></html>"
)
SPAN_EMPTY = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta char'
    b'set="utf-8">\n<title>Printable span review decisi'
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
    b'/span-review/decisions.csv">Download span review'
    b"\ndecisions as CSV</a>\nUse your browser's print c"
    b"ommand for a paper or PDF copy; this line\ndoes n"
    b"ot print.</p>\n<h1>Printable span review decision"
    b"s</h1>\n<p>Decisions 0. Corrected 0.\nWithdrawn 0."
    b" Restored 0. Median span review decisions per ba"
    b"tch: undefined\n(the middle recorded span review "
    b"decision count per batch named\nin this register,"
    b" each such batch weighted equally;\nNIST/SEMATECH"
    b" e-Handbook 1.3.5.1, no typical decision count\ni"
    b"mposed). Median span review decisions per actor "
    b"across batches: undefined\n(the middle recorded s"
    b"pan review decision count per named actor\nacross"
    b" batches, each such actor weighted equally;\nNIST"
    b"/SEMATECH e-Handbook 1.3.5.1, no typical decisio"
    b"n count\nimposed; a decision with no recorded act"
    b"or stays outside the\nmedian with no actor invent"
    b"ed for it, an actor with no recorded\ndecision is"
    b" not invented as a zero, and with no named actor"
    b" at\nall the median is undefined, never zero). Ea"
    b"ch entry names the\nbatch and the task and review"
    b"er as recorded now, with the old and\nnew values,"
    b" the reason, and who decided, newest first, read"
    b" now;\nprinting it changes nothing.</p>\n<table><t"
    b"r><th>Action</th><th>Batch</th><th>Task</th>\n<th"
    b">Reviewer</th><th>Change (as recorded)</th><th>R"
    b"eason</th>\n<th>By</th><th>When</th></tr><tr><td "
    b'colspan="8">No span review decision has been rec'
    b'orded.</td></tr></table>\n<div class="sign"><div>'
    b"Prepared by / date</div>\n<div>Reviewed by / date"
    b"</div></div>\n</body></html>"
)


class QueueDecisionPrintPageGoldenTest(unittest.TestCase):
    def test_rework_queue_sheet_bytes(self) -> None:
        self.assertEqual(rework_sheet(entries("item", "assignee")), REWORK_POPULATED)
        self.assertEqual(rework_sheet([]), REWORK_EMPTY)

    def test_span_review_sheet_bytes(self) -> None:
        self.assertEqual(span_sheet(entries("task", "reviewer")), SPAN_POPULATED)
        self.assertEqual(span_sheet([]), SPAN_EMPTY)


if __name__ == "__main__":
    unittest.main()
