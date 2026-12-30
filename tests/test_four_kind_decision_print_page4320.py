"""Golden bytes for the five four-kind decision print sheets (4320).

The quiz, wage entry, instruction, training, and year-archive
sheets print through the shared ``four_kind_decision_print_page``
helper; these bytes are each sheet exactly as it printed before
the unification, captured before the refactor. Populated is six
entries by hand: the first kind twice and each other kind once
(counts 2/1/1/1 of six), plus an unknown kind counted in the
total only with its label as each sheet derives it (verbatim for
quiz/wage entry/year-archive, prefix-stripped for instruction/
training), Arabic detail/actor, markup to escape, and ``None``
and empty detail/actor fields (printed ``not recorded``). Empty
is Decisions 0 with the colspan-4 empty row. The sheets' own
count punctuation and line breaks differ (colon/middot against
period sentences, middot placement included) and pass to the
helper verbatim; any drift in the shared scaffolding, the
counts, or a sheet's own words fails here. The median line is
spliced into the golden bytes below with a value calculated by
hand from the fixture rows, beside the splice.
"""

import types
import unittest
from typing import cast

from labelward.pages.instruction_decisions_print import (
    InstructionDecisionsPrintPagesMixin,
)
from labelward.pages.quiz_decisions_print import QuizDecisionsPrintPagesMixin
from labelward.pages.training_decisions_print import (
    TrainingDecisionsPrintPagesMixin,
)
from labelward.pages.wage_entry_decisions_print import (
    WageEntryDecisionsPrintPagesMixin,
)
from labelward.pages.year_archive_decisions_print import (
    YearArchiveDecisionsPrintPagesMixin,
)


def rows(kinds: list[str], unknown: str) -> list[dict[str, str | int | None]]:
    spec = [
        (kinds[0], "تفصيل <1> & أ", "ليلى", "2026-12-30 10:00"),
        (kinds[1], None, None, "2026-12-29 09:00"),
        (kinds[2], "plain <x>", 'A & "B"', "2026-12-28 08:00"),
        (kinds[3], "", "", "2026-12-27 07:00"),
        (kinds[0], "again", "Karim", "2026-12-26 06:00"),
        (unknown, "unknown detail", "QA", "2026-12-25 05:00"),
    ]
    return [
        {
            "id": i + 1,
            "batch_id": None,
            "item_id": None,
            "kind": kind,
            "detail": detail,
            "actor": actor,
            "created_at": created_at,
        }
        for i, (kind, detail, actor, created_at) in enumerate(spec)
    ]


def sheet(
    page_class: type,
    store_method: str,
    page_method: str,
    data: list[dict[str, str | int | None]],
) -> bytes:
    page = page_class()
    page.store = types.SimpleNamespace(**{store_method: lambda: data})
    return cast(bytes, getattr(page, page_method)())


SHEETS = [
    (
        QuizDecisionsPrintPagesMixin,
        "list_quiz_decision_events",
        "quiz_decisions_print_page",
        ["quiz_created", "quiz_attempt", "quiz_withdrawn", "quiz_restored"],
        "mystery_kind",
    ),
    (
        WageEntryDecisionsPrintPagesMixin,
        "list_wage_entry_events",
        "wage_entry_decisions_print_page",
        [
            "wage_entry_added",
            "wage_entry_corrected",
            "wage_entry_cancelled",
            "wage_entry_restored",
        ],
        "mystery_kind",
    ),
    (
        InstructionDecisionsPrintPagesMixin,
        "list_instruction_decision_events",
        "instruction_decisions_print_page",
        [
            "instruction-set-created",
            "instruction-version-added",
            "instruction-version-activated",
            "instruction-version-withdrawn",
        ],
        "instruction-mystery",
    ),
    (
        TrainingDecisionsPrintPagesMixin,
        "list_training_decision_events",
        "training_decisions_print_page",
        [
            "training-created",
            "training-cancelled",
            "training-reopened",
            "training-completed",
        ],
        "training-mystery",
    ),
    (
        YearArchiveDecisionsPrintPagesMixin,
        "list_year_archive_decision_events",
        "year_archive_decisions_print_page",
        [
            "year-archived",
            "archive-retention-changed",
            "archive-drill",
            "year-deleted",
        ],
        "mystery-kind",
    ),
]


QUIZ_POPULATED = (
    b'<!DOCTYPE html><html lang="en"><head'
    b'>\n<meta charset="utf-8">\n<title>Prin'
    b"table quiz decisions</title>\n<style>"
    b"\nbody{font-family:system-ui,sans-ser"
    b"if;margin:2rem auto;max-width:56rem;"
    b"\npadding:0 1rem;line-height:1.45;col"
    b"or:#1a1a1a}\ntable{border-collapse:co"
    b"llapse;margin:.6rem 0;width:100%}\ntd"
    b",th{border:1px solid #bbb;padding:.3"
    b"rem .55rem;text-align:left}\n.sign{ma"
    b"rgin-top:2.5rem;display:flex;gap:3re"
    b"m}\n.sign div{flex:1;border-top:1px s"
    b"olid #1a1a1a;padding-top:.3rem}\n@med"
    b"ia print{\n.no-print{display:none}\nbo"
    b"dy{margin:0;max-width:none}\n}\n</styl"
    b'e></head><body>\n<p class="no-print">'
    b'<a href="/quiz">Back to Guideline qu'
    b'iz</a>\n<a href="/quiz/decisions.csv"'
    b">Download quiz decisions as CSV</a>\n"
    b"Use your browser's print command for"
    b" a paper or PDF copy; this line\ndoes"
    b" not print.</p>\n<h1>Printable quiz d"
    b"ecisions</h1>\n<p>Decisions 6: create"
    b"d 2 \xc2\xb7\nattempts 1 \xc2\xb7\nwithdrawn 1 \xc2\xb7 "
    b"restored 1.\nEvery quiz creation, att"
    b"empt, withdrawal, and restore stays "
    b"on\nrecord here, newest first, read n"
    b"ow. Printing it creates,\nwithdraws, "
    b"and restores nothing.</p>\n<table><tr"
    b"><th>Decision</th><th>Quiz (as recor"
    b"ded)</th>\n<th>By</th><th>When</th></"
    b'tr><tr><td>created</td><td dir="auto'
    b'">\xd8\xaa\xd9\x81\xd8\xb5\xd9\x8a\xd9\x84 &lt;1&gt; &amp; \xd8\xa3</td>'
    b'<td dir="auto">\xd9\x84\xd9\x8a\xd9\x84\xd9\x89</td><td>2026'
    b"-12-30 10:00</td></tr><tr><td>attemp"
    b't</td><td dir="auto">not recorded</t'
    b'd><td dir="auto">not recorded</td><t'
    b"d>2026-12-29 09:00</td></tr><tr><td>"
    b'withdrawn</td><td dir="auto">plain &'
    b'lt;x&gt;</td><td dir="auto">A &amp; '
    b"&quot;B&quot;</td><td>2026-12-28 08:"
    b"00</td></tr><tr><td>restored</td><td"
    b' dir="auto">not recorded</td><td dir'
    b'="auto">not recorded</td><td>2026-12'
    b"-27 07:00</td></tr><tr><td>created</"
    b'td><td dir="auto">again</td><td dir='
    b'"auto">Karim</td><td>2026-12-26 06:0'
    b"0</td></tr><tr><td>mystery_kind</td>"
    b'<td dir="auto">unknown detail</td><t'
    b'd dir="auto">QA</td><td>2026-12-25 0'
    b'5:00</td></tr></table>\n<div class="s'
    b'ign"><div>Prepared by / date</div>\n<'
    b"div>Reviewed by / date</div></div>\n<"
    b"/body></html>"
)

QUIZ_EMPTY = (
    b'<!DOCTYPE html><html lang="en"><head'
    b'>\n<meta charset="utf-8">\n<title>Prin'
    b"table quiz decisions</title>\n<style>"
    b"\nbody{font-family:system-ui,sans-ser"
    b"if;margin:2rem auto;max-width:56rem;"
    b"\npadding:0 1rem;line-height:1.45;col"
    b"or:#1a1a1a}\ntable{border-collapse:co"
    b"llapse;margin:.6rem 0;width:100%}\ntd"
    b",th{border:1px solid #bbb;padding:.3"
    b"rem .55rem;text-align:left}\n.sign{ma"
    b"rgin-top:2.5rem;display:flex;gap:3re"
    b"m}\n.sign div{flex:1;border-top:1px s"
    b"olid #1a1a1a;padding-top:.3rem}\n@med"
    b"ia print{\n.no-print{display:none}\nbo"
    b"dy{margin:0;max-width:none}\n}\n</styl"
    b'e></head><body>\n<p class="no-print">'
    b'<a href="/quiz">Back to Guideline qu'
    b'iz</a>\n<a href="/quiz/decisions.csv"'
    b">Download quiz decisions as CSV</a>\n"
    b"Use your browser's print command for"
    b" a paper or PDF copy; this line\ndoes"
    b" not print.</p>\n<h1>Printable quiz d"
    b"ecisions</h1>\n<p>Decisions 0: create"
    b"d 0 \xc2\xb7\nattempts 0 \xc2\xb7\nwithdrawn 0 \xc2\xb7 "
    b"restored 0.\nEvery quiz creation, att"
    b"empt, withdrawal, and restore stays "
    b"on\nrecord here, newest first, read n"
    b"ow. Printing it creates,\nwithdraws, "
    b"and restores nothing.</p>\n<table><tr"
    b"><th>Decision</th><th>Quiz (as recor"
    b"ded)</th>\n<th>By</th><th>When</th></"
    b'tr><tr><td colspan="4">No quiz has b'
    b"een created, attempted, withdrawn, o"
    b"r restored yet.</td></tr></table>\n<d"
    b'iv class="sign"><div>Prepared by / d'
    b"ate</div>\n<div>Reviewed by / date</d"
    b"iv></div>\n</body></html>"
)

WAGE_ENTRY_POPULATED = (
    b'<!DOCTYPE html><html lang="en"><head'
    b'>\n<meta charset="utf-8">\n<title>Prin'
    b"table wage entry decisions</title>\n<"
    b"style>\nbody{font-family:system-ui,sa"
    b"ns-serif;margin:2rem auto;max-width:"
    b"56rem;\npadding:0 1rem;line-height:1."
    b"45;color:#1a1a1a}\ntable{border-colla"
    b"pse:collapse;margin:.6rem 0;width:10"
    b"0%}\ntd,th{border:1px solid #bbb;padd"
    b"ing:.3rem .55rem;text-align:left}\n.s"
    b"ign{margin-top:2.5rem;display:flex;g"
    b"ap:3rem}\n.sign div{flex:1;border-top"
    b":1px solid #1a1a1a;padding-top:.3rem"
    b"}\n@media print{\n.no-print{display:no"
    b"ne}\nbody{margin:0;max-width:none}\n}\n"
    b'</style></head><body>\n<p class="no-p'
    b'rint"><a href="/wages">Back to Hours'
    b' and pay</a>\n<a href="/wages/entry-d'
    b'ecisions.csv">Download wage entry\nde'
    b"cisions as CSV</a>\nUse your browser'"
    b"s print command for a paper or PDF c"
    b"opy; this line\ndoes not print.</p>\n<"
    b"h1>Printable wage entry decisions</h"
    b"1>\n<p>Decisions 6: added 2\n\xc2\xb7 correc"
    b"ted 1\n\xc2\xb7 cancelled 1\n\xc2\xb7 restored 1. "
    b"Restoring an entry\nclears its cancel"
    b"led fields on the statement; every d"
    b"ecision\nstays on record here, newest"
    b" first, read now. Printing it adds,\n"
    b"corrects, cancels and restores nothi"
    b"ng.</p>\n<table><tr><th>Decision</th>"
    b"<th>Entry (as recorded)</th>\n<th>By<"
    b"/th><th>When</th></tr><tr><td>added<"
    b'/td><td dir="auto">\xd8\xaa\xd9\x81\xd8\xb5\xd9\x8a\xd9\x84 &lt;1&'
    b'gt; &amp; \xd8\xa3</td><td dir="auto">\xd9\x84\xd9\x8a'
    b"\xd9\x84\xd9\x89</td><td>2026-12-30 10:00</td></"
    b'tr><tr><td>corrected</td><td dir="au'
    b'to">not recorded</td><td dir="auto">'
    b"not recorded</td><td>2026-12-29 09:0"
    b"0</td></tr><tr><td>cancelled</td><td"
    b' dir="auto">plain &lt;x&gt;</td><td '
    b'dir="auto">A &amp; &quot;B&quot;</td'
    b"><td>2026-12-28 08:00</td></tr><tr><"
    b'td>restored</td><td dir="auto">not r'
    b'ecorded</td><td dir="auto">not recor'
    b"ded</td><td>2026-12-27 07:00</td></t"
    b'r><tr><td>added</td><td dir="auto">a'
    b'gain</td><td dir="auto">Karim</td><t'
    b"d>2026-12-26 06:00</td></tr><tr><td>"
    b'mystery_kind</td><td dir="auto">unkn'
    b'own detail</td><td dir="auto">QA</td'
    b"><td>2026-12-25 05:00</td></tr></tab"
    b'le>\n<div class="sign"><div>Prepared '
    b"by / date</div>\n<div>Reviewed by / d"
    b"ate</div></div>\n</body></html>"
)

WAGE_ENTRY_EMPTY = (
    b'<!DOCTYPE html><html lang="en"><head'
    b'>\n<meta charset="utf-8">\n<title>Prin'
    b"table wage entry decisions</title>\n<"
    b"style>\nbody{font-family:system-ui,sa"
    b"ns-serif;margin:2rem auto;max-width:"
    b"56rem;\npadding:0 1rem;line-height:1."
    b"45;color:#1a1a1a}\ntable{border-colla"
    b"pse:collapse;margin:.6rem 0;width:10"
    b"0%}\ntd,th{border:1px solid #bbb;padd"
    b"ing:.3rem .55rem;text-align:left}\n.s"
    b"ign{margin-top:2.5rem;display:flex;g"
    b"ap:3rem}\n.sign div{flex:1;border-top"
    b":1px solid #1a1a1a;padding-top:.3rem"
    b"}\n@media print{\n.no-print{display:no"
    b"ne}\nbody{margin:0;max-width:none}\n}\n"
    b'</style></head><body>\n<p class="no-p'
    b'rint"><a href="/wages">Back to Hours'
    b' and pay</a>\n<a href="/wages/entry-d'
    b'ecisions.csv">Download wage entry\nde'
    b"cisions as CSV</a>\nUse your browser'"
    b"s print command for a paper or PDF c"
    b"opy; this line\ndoes not print.</p>\n<"
    b"h1>Printable wage entry decisions</h"
    b"1>\n<p>Decisions 0: added 0\n\xc2\xb7 correc"
    b"ted 0\n\xc2\xb7 cancelled 0\n\xc2\xb7 restored 0. "
    b"Restoring an entry\nclears its cancel"
    b"led fields on the statement; every d"
    b"ecision\nstays on record here, newest"
    b" first, read now. Printing it adds,\n"
    b"corrects, cancels and restores nothi"
    b"ng.</p>\n<table><tr><th>Decision</th>"
    b"<th>Entry (as recorded)</th>\n<th>By<"
    b"/th><th>When</th></tr><tr><td colspa"
    b'n="4">No wage entry has been added, '
    b"corrected, cancelled or restored yet"
    b'.</td></tr></table>\n<div class="sign'
    b'"><div>Prepared by / date</div>\n<div'
    b">Reviewed by / date</div></div>\n</bo"
    b"dy></html>"
)

INSTRUCTION_POPULATED = (
    b'<!DOCTYPE html><html lang="en"><head'
    b'>\n<meta charset="utf-8">\n<title>Prin'
    b"table instruction decisions</title>\n"
    b"<style>\nbody{font-family:system-ui,s"
    b"ans-serif;margin:2rem auto;max-width"
    b":56rem;\npadding:0 1rem;line-height:1"
    b".45;color:#1a1a1a}\ntable{border-coll"
    b"apse:collapse;margin:.6rem 0;width:1"
    b"00%}\ntd,th{border:1px solid #bbb;pad"
    b"ding:.3rem .55rem;text-align:left}\n."
    b"sign{margin-top:2.5rem;display:flex;"
    b"gap:3rem}\n.sign div{flex:1;border-to"
    b"p:1px solid #1a1a1a;padding-top:.3re"
    b"m}\n@media print{\n.no-print{display:n"
    b"one}\nbody{margin:0;max-width:none}\n}"
    b'\n</style></head><body>\n<p class="no-'
    b'print"><a href="/instructions">Back '
    b'to instructions</a>\n<a href="/instru'
    b'ctions/decisions.csv">Download instr'
    b"uction decisions\nas CSV</a>\nUse your"
    b" browser's print command for a paper"
    b" or PDF copy; this line\ndoes not pri"
    b"nt.</p>\n<h1>Printable instruction de"
    b"cisions</h1>\n<p>Decisions 6. Sets cr"
    b"eated 2.\nVersions added 1. Activated"
    b" 1.\nWithdrawn 1. Each entry names th"
    b"e set or version as\nrecorded; a vers"
    b"ion is never edited, so this registe"
    b"r keeps who\ncreated, added, put in f"
    b"orce, or withdrew each one. The same"
    b"\nrecorded entries as the decisions t"
    b"hemselves, newest first, read\nnow; p"
    b"rinting it changes nothing.</p>\n<tab"
    b"le><tr><th>Action</th><th>Detail (as"
    b" recorded)</th>\n<th>By</th><th>When<"
    b"/th></tr><tr><td>set-created</td><td"
    b' dir="auto">\xd8\xaa\xd9\x81\xd8\xb5\xd9\x8a\xd9\x84 &lt;1&gt; &am'
    b'p; \xd8\xa3</td><td dir="auto">\xd9\x84\xd9\x8a\xd9\x84\xd9\x89</t'
    b"d><td>2026-12-30 10:00</td></tr><tr>"
    b'<td>version-added</td><td dir="auto"'
    b'>not recorded</td><td dir="auto">not'
    b" recorded</td><td>2026-12-29 09:00</"
    b"td></tr><tr><td>version-activated</t"
    b'd><td dir="auto">plain &lt;x&gt;</td'
    b'><td dir="auto">A &amp; &quot;B&quot'
    b";</td><td>2026-12-28 08:00</td></tr>"
    b"<tr><td>version-withdrawn</td><td di"
    b'r="auto">not recorded</td><td dir="a'
    b'uto">not recorded</td><td>2026-12-27'
    b" 07:00</td></tr><tr><td>set-created<"
    b'/td><td dir="auto">again</td><td dir'
    b'="auto">Karim</td><td>2026-12-26 06:'
    b"00</td></tr><tr><td>mystery</td><td "
    b'dir="auto">unknown detail</td><td di'
    b'r="auto">QA</td><td>2026-12-25 05:00'
    b'</td></tr></table>\n<div class="sign"'
    b"><div>Prepared by / date</div>\n<div>"
    b"Reviewed by / date</div></div>\n</bod"
    b"y></html>"
)

INSTRUCTION_EMPTY = (
    b'<!DOCTYPE html><html lang="en"><head'
    b'>\n<meta charset="utf-8">\n<title>Prin'
    b"table instruction decisions</title>\n"
    b"<style>\nbody{font-family:system-ui,s"
    b"ans-serif;margin:2rem auto;max-width"
    b":56rem;\npadding:0 1rem;line-height:1"
    b".45;color:#1a1a1a}\ntable{border-coll"
    b"apse:collapse;margin:.6rem 0;width:1"
    b"00%}\ntd,th{border:1px solid #bbb;pad"
    b"ding:.3rem .55rem;text-align:left}\n."
    b"sign{margin-top:2.5rem;display:flex;"
    b"gap:3rem}\n.sign div{flex:1;border-to"
    b"p:1px solid #1a1a1a;padding-top:.3re"
    b"m}\n@media print{\n.no-print{display:n"
    b"one}\nbody{margin:0;max-width:none}\n}"
    b'\n</style></head><body>\n<p class="no-'
    b'print"><a href="/instructions">Back '
    b'to instructions</a>\n<a href="/instru'
    b'ctions/decisions.csv">Download instr'
    b"uction decisions\nas CSV</a>\nUse your"
    b" browser's print command for a paper"
    b" or PDF copy; this line\ndoes not pri"
    b"nt.</p>\n<h1>Printable instruction de"
    b"cisions</h1>\n<p>Decisions 0. Sets cr"
    b"eated 0.\nVersions added 0. Activated"
    b" 0.\nWithdrawn 0. Each entry names th"
    b"e set or version as\nrecorded; a vers"
    b"ion is never edited, so this registe"
    b"r keeps who\ncreated, added, put in f"
    b"orce, or withdrew each one. The same"
    b"\nrecorded entries as the decisions t"
    b"hemselves, newest first, read\nnow; p"
    b"rinting it changes nothing.</p>\n<tab"
    b"le><tr><th>Action</th><th>Detail (as"
    b" recorded)</th>\n<th>By</th><th>When<"
    b'/th></tr><tr><td colspan="4">No inst'
    b"ruction decision has been recorded.<"
    b'/td></tr></table>\n<div class="sign">'
    b"<div>Prepared by / date</div>\n<div>R"
    b"eviewed by / date</div></div>\n</body"
    b"></html>"
)

TRAINING_POPULATED = (
    b'<!DOCTYPE html><html lang="en"><head'
    b'>\n<meta charset="utf-8">\n<title>Prin'
    b"table training decisions</title>\n<st"
    b"yle>\nbody{font-family:system-ui,sans"
    b"-serif;margin:2rem auto;max-width:56"
    b"rem;\npadding:0 1rem;line-height:1.45"
    b";color:#1a1a1a}\ntable{border-collaps"
    b"e:collapse;margin:.6rem 0;width:100%"
    b"}\ntd,th{border:1px solid #bbb;paddin"
    b"g:.3rem .55rem;text-align:left}\n.sig"
    b"n{margin-top:2.5rem;display:flex;gap"
    b":3rem}\n.sign div{flex:1;border-top:1"
    b"px solid #1a1a1a;padding-top:.3rem}\n"
    b"@media print{\n.no-print{display:none"
    b"}\nbody{margin:0;max-width:none}\n}\n</"
    b'style></head><body>\n<p class="no-pri'
    b'nt"><a href="/training">Back to trai'
    b'ning</a>\n<a href="/training/decision'
    b's.csv">Download training decisions\na'
    b"s CSV</a>\nUse your browser's print c"
    b"ommand for a paper or PDF copy; this"
    b" line\ndoes not print.</p>\n<h1>Printa"
    b"ble training decisions</h1>\n<p>Decis"
    b"ions 6. Created 2.\nCancelled 1. Reop"
    b"ened 1.\nCompleted 1. Each entry name"
    b"s the session as recorded;\nreopening"
    b" a session clears its cancellation f"
    b"rom the list, so\nthis register keeps"
    b" the trace. The same recorded entrie"
    b"s as the\ndecisions themselves, newes"
    b"t first, read now; printing it\nchang"
    b"es nothing.</p>\n<table><tr><th>Actio"
    b"n</th><th>Detail (as recorded)</th>\n"
    b"<th>By</th><th>When</th></tr><tr><td"
    b'>created</td><td dir="auto">\xd8\xaa\xd9\x81\xd8\xb5\xd9\x8a'
    b'\xd9\x84 &lt;1&gt; &amp; \xd8\xa3</td><td dir="a'
    b'uto">\xd9\x84\xd9\x8a\xd9\x84\xd9\x89</td><td>2026-12-30 10:'
    b"00</td></tr><tr><td>cancelled</td><t"
    b'd dir="auto">not recorded</td><td di'
    b'r="auto">not recorded</td><td>2026-1'
    b"2-29 09:00</td></tr><tr><td>reopened"
    b'</td><td dir="auto">plain &lt;x&gt;<'
    b'/td><td dir="auto">A &amp; &quot;B&q'
    b"uot;</td><td>2026-12-28 08:00</td></"
    b'tr><tr><td>completed</td><td dir="au'
    b'to">not recorded</td><td dir="auto">'
    b"not recorded</td><td>2026-12-27 07:0"
    b"0</td></tr><tr><td>created</td><td d"
    b'ir="auto">again</td><td dir="auto">K'
    b"arim</td><td>2026-12-26 06:00</td></"
    b'tr><tr><td>mystery</td><td dir="auto'
    b'">unknown detail</td><td dir="auto">'
    b"QA</td><td>2026-12-25 05:00</td></tr"
    b'></table>\n<div class="sign"><div>Pre'
    b"pared by / date</div>\n<div>Reviewed "
    b"by / date</div></div>\n</body></html>"
)

TRAINING_EMPTY = (
    b'<!DOCTYPE html><html lang="en"><head'
    b'>\n<meta charset="utf-8">\n<title>Prin'
    b"table training decisions</title>\n<st"
    b"yle>\nbody{font-family:system-ui,sans"
    b"-serif;margin:2rem auto;max-width:56"
    b"rem;\npadding:0 1rem;line-height:1.45"
    b";color:#1a1a1a}\ntable{border-collaps"
    b"e:collapse;margin:.6rem 0;width:100%"
    b"}\ntd,th{border:1px solid #bbb;paddin"
    b"g:.3rem .55rem;text-align:left}\n.sig"
    b"n{margin-top:2.5rem;display:flex;gap"
    b":3rem}\n.sign div{flex:1;border-top:1"
    b"px solid #1a1a1a;padding-top:.3rem}\n"
    b"@media print{\n.no-print{display:none"
    b"}\nbody{margin:0;max-width:none}\n}\n</"
    b'style></head><body>\n<p class="no-pri'
    b'nt"><a href="/training">Back to trai'
    b'ning</a>\n<a href="/training/decision'
    b's.csv">Download training decisions\na'
    b"s CSV</a>\nUse your browser's print c"
    b"ommand for a paper or PDF copy; this"
    b" line\ndoes not print.</p>\n<h1>Printa"
    b"ble training decisions</h1>\n<p>Decis"
    b"ions 0. Created 0.\nCancelled 0. Reop"
    b"ened 0.\nCompleted 0. Each entry name"
    b"s the session as recorded;\nreopening"
    b" a session clears its cancellation f"
    b"rom the list, so\nthis register keeps"
    b" the trace. The same recorded entrie"
    b"s as the\ndecisions themselves, newes"
    b"t first, read now; printing it\nchang"
    b"es nothing.</p>\n<table><tr><th>Actio"
    b"n</th><th>Detail (as recorded)</th>\n"
    b"<th>By</th><th>When</th></tr><tr><td"
    b' colspan="4">No training decision ha'
    b"s been recorded.</td></tr></table>\n<"
    b'div class="sign"><div>Prepared by / '
    b"date</div>\n<div>Reviewed by / date</"
    b"div></div>\n</body></html>"
)

YEAR_ARCHIVE_POPULATED = (
    b'<!DOCTYPE html><html lang="en"><head'
    b'>\n<meta charset="utf-8">\n<title>Prin'
    b"table year-archive decisions</title>"
    b"\n<style>\nbody{font-family:system-ui,"
    b"sans-serif;margin:2rem auto;max-widt"
    b"h:56rem;\npadding:0 1rem;line-height:"
    b"1.45;color:#1a1a1a}\ntable{border-col"
    b"lapse:collapse;margin:.6rem 0;width:"
    b"100%}\ntd,th{border:1px solid #bbb;pa"
    b"dding:.3rem .55rem;text-align:left}\n"
    b".sign{margin-top:2.5rem;display:flex"
    b";gap:3rem}\n.sign div{flex:1;border-t"
    b"op:1px solid #1a1a1a;padding-top:.3r"
    b"em}\n@media print{\n.no-print{display:"
    b"none}\nbody{margin:0;max-width:none}\n"
    b'}\n</style></head><body>\n<p class="no'
    b'-print"><a href="/periods">Back to p'
    b'eriods</a>\n<a href="/periods/archive'
    b'-decisions.csv">Download year-archiv'
    b"e\ndecisions as CSV</a>\nUse your brow"
    b"ser's print command for a paper or P"
    b"DF copy; this line\ndoes not print.</"
    b"p>\n<h1>Printable year-archive decisi"
    b"ons</h1>\n<p>Decisions 6. Archived 2."
    b"\nRetention changed 1. Drills 1.\nDele"
    b"ted 1. Each entry names the year as "
    b"recorded;\nchanging retention overwri"
    b"tes the date on the archives registe"
    b"r,\nso this register keeps the earlie"
    b"r date and who changed it. The\nsame "
    b"recorded entries as the decisions th"
    b"emselves, newest first,\nread now; pr"
    b"inting it changes nothing.</p>\n<tabl"
    b"e><tr><th>Action</th><th>Detail (as "
    b"recorded)</th>\n<th>By</th><th>When</"
    b"th></tr><tr><td>archived</td><td dir"
    b'="auto">\xd8\xaa\xd9\x81\xd8\xb5\xd9\x8a\xd9\x84 &lt;1&gt; &amp; \xd8'
    b'\xa3</td><td dir="auto">\xd9\x84\xd9\x8a\xd9\x84\xd9\x89</td><t'
    b"d>2026-12-30 10:00</td></tr><tr><td>"
    b'retention-changed</td><td dir="auto"'
    b'>not recorded</td><td dir="auto">not'
    b" recorded</td><td>2026-12-29 09:00</"
    b'td></tr><tr><td>drill</td><td dir="a'
    b'uto">plain &lt;x&gt;</td><td dir="au'
    b'to">A &amp; &quot;B&quot;</td><td>20'
    b"26-12-28 08:00</td></tr><tr><td>dele"
    b'ted</td><td dir="auto">not recorded<'
    b'/td><td dir="auto">not recorded</td>'
    b"<td>2026-12-27 07:00</td></tr><tr><t"
    b'd>archived</td><td dir="auto">again<'
    b'/td><td dir="auto">Karim</td><td>202'
    b"6-12-26 06:00</td></tr><tr><td>myste"
    b'ry-kind</td><td dir="auto">unknown d'
    b'etail</td><td dir="auto">QA</td><td>'
    b"2026-12-25 05:00</td></tr></table>\n<"
    b'div class="sign"><div>Prepared by / '
    b"date</div>\n<div>Reviewed by / date</"
    b"div></div>\n</body></html>"
)

YEAR_ARCHIVE_EMPTY = (
    b'<!DOCTYPE html><html lang="en"><head'
    b'>\n<meta charset="utf-8">\n<title>Prin'
    b"table year-archive decisions</title>"
    b"\n<style>\nbody{font-family:system-ui,"
    b"sans-serif;margin:2rem auto;max-widt"
    b"h:56rem;\npadding:0 1rem;line-height:"
    b"1.45;color:#1a1a1a}\ntable{border-col"
    b"lapse:collapse;margin:.6rem 0;width:"
    b"100%}\ntd,th{border:1px solid #bbb;pa"
    b"dding:.3rem .55rem;text-align:left}\n"
    b".sign{margin-top:2.5rem;display:flex"
    b";gap:3rem}\n.sign div{flex:1;border-t"
    b"op:1px solid #1a1a1a;padding-top:.3r"
    b"em}\n@media print{\n.no-print{display:"
    b"none}\nbody{margin:0;max-width:none}\n"
    b'}\n</style></head><body>\n<p class="no'
    b'-print"><a href="/periods">Back to p'
    b'eriods</a>\n<a href="/periods/archive'
    b'-decisions.csv">Download year-archiv'
    b"e\ndecisions as CSV</a>\nUse your brow"
    b"ser's print command for a paper or P"
    b"DF copy; this line\ndoes not print.</"
    b"p>\n<h1>Printable year-archive decisi"
    b"ons</h1>\n<p>Decisions 0. Archived 0."
    b"\nRetention changed 0. Drills 0.\nDele"
    b"ted 0. Each entry names the year as "
    b"recorded;\nchanging retention overwri"
    b"tes the date on the archives registe"
    b"r,\nso this register keeps the earlie"
    b"r date and who changed it. The\nsame "
    b"recorded entries as the decisions th"
    b"emselves, newest first,\nread now; pr"
    b"inting it changes nothing.</p>\n<tabl"
    b"e><tr><th>Action</th><th>Detail (as "
    b"recorded)</th>\n<th>By</th><th>When</"
    b'th></tr><tr><td colspan="4">No year-'
    b"archive decision has been recorded.<"
    b'/td></tr></table>\n<div class="sign">'
    b"<div>Prepared by / date</div>\n<div>R"
    b"eviewed by / date</div></div>\n</body"
    b"></html>"
)
EXPECTED = [
    (QUIZ_POPULATED, QUIZ_EMPTY),
    (WAGE_ENTRY_POPULATED, WAGE_ENTRY_EMPTY),
    (INSTRUCTION_POPULATED, INSTRUCTION_EMPTY),
    (TRAINING_POPULATED, TRAINING_EMPTY),
    (YEAR_ARCHIVE_POPULATED, YEAR_ARCHIVE_EMPTY),
]

# Median lines, by hand from the fixture rows above: the named
# actors each hold one decision and the None and empty actors
# stay outside, so the per-actor counts are [1, 1, 1, 1] and
# the median is the mean of the two middle counts,
# (1 + 1) / 2 = 1.00. With no entries the median is undefined,
# never 0. Each pair is (golden tail, median tail with {value}
# for that hand value); the splice asserts the golden tail
# occurs exactly once, so the full byte comparison below loses
# no check.
MEDIAN_TAILS = [
    (
        ".\nEvery quiz creation, attempt, withdrawal, and restore stays on\n",
        ".\nMedian quiz decisions per actor: {value}\n"
        "(the middle recorded quiz created/attempt/withdrawn/restored\n"
        "decision count per actor named in this register, each such\n"
        "actor weighted equally; NIST/SEMATECH e-Handbook 1.3.5.1, no\n"
        "typical decision count imposed).\n"
        "Every quiz creation, attempt, withdrawal, and restore stays on\n",
    ),
    (
        ". Restoring an entry\nclears its cancelled fields",
        ".\nMedian wage entry decisions per actor: {value}\n"
        "(the middle recorded wage entry\n"
        "added/corrected/cancelled/restored decision count per actor\n"
        "named in this register, each such actor weighted equally;\n"
        "NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision count\n"
        "imposed). Restoring an entry\nclears its cancelled fields",
    ),
    (
        ". Each entry names the set or version as\nrecorded;",
        ". Median instruction decisions per actor: {value}\n"
        "(the middle recorded set-creation/version-addition/\n"
        "activation/withdrawal decision count per actor named\n"
        "in this register, each such actor weighted equally;\n"
        "NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision\n"
        "count imposed). Each entry names the set or version as\nrecorded;",
    ),
    (
        ". Each entry names the session as recorded;\nreopening",
        ". Median training decisions per actor: {value}\n"
        "(the middle recorded training creation/cancellation/\n"
        "reopening/completion decision count per actor named\n"
        "in this register, each such actor weighted equally;\n"
        "NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision\n"
        "count imposed). Each entry names the session as recorded;\nreopening",
    ),
    (
        ". Each entry names the year as recorded;\nchanging",
        ". Median year-archive decisions per actor: {value}\n"
        "(the middle recorded year archived, retention changed, restore\n"
        "drill, or year deleted decision count per actor named in this\n"
        "register, each such actor weighted equally; NIST/SEMATECH\n"
        "e-Handbook 1.3.5.1, no typical decision count imposed). Each\n"
        "entry names the year as recorded;\nchanging",
    ),
]


def expected(golden: bytes, index: int, populated: bool) -> bytes:
    old_tail, median_tail = MEDIAN_TAILS[index]
    text = golden.decode()
    if text.count(old_tail) != 1:
        raise AssertionError(f"sheet {index}: golden tail not found exactly once")
    # Hand value from the counts above: populated 1.00, empty
    # undefined.
    value = "1.00" if populated else "undefined"
    return text.replace(old_tail, median_tail.format(value=value)).encode()


class FourKindDecisionPrintPageGoldenTest(unittest.TestCase):
    def test_populated_sheet_bytes(self) -> None:
        for index, (
            (page_class, store_method, page_method, kinds, unknown),
            (populated, _empty),
        ) in enumerate(zip(SHEETS, EXPECTED, strict=True)):
            with self.subTest(sheet=page_method):
                self.assertEqual(
                    sheet(
                        page_class,
                        store_method,
                        page_method,
                        rows(kinds, unknown),
                    ),
                    expected(populated, index, populated=True),
                )

    def test_empty_sheet_bytes(self) -> None:
        for index, (
            (page_class, store_method, page_method, _kinds, _unknown),
            (_populated, empty),
        ) in enumerate(zip(SHEETS, EXPECTED, strict=True)):
            with self.subTest(sheet=page_method):
                self.assertEqual(
                    sheet(page_class, store_method, page_method, []),
                    expected(empty, index, populated=False),
                )


if __name__ == "__main__":
    unittest.main()
