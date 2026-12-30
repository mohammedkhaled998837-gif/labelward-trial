"""Golden text for the six kind-decision print sheets (4224).

The acceptance, adjudication, exclusion, reassignment, review
verdict, and send-back sheets print through the shared
``kind_decision_print_page`` helper; these bytes are all six
sheets exactly as they printed before the unification (populated
with both kinds — counts 2 and 1 by hand — markup, Arabic text,
and an empty detail/actor row, and empty). The empty row prints
blank cells on the first three sheets and ``not recorded`` on
the last three; that split is pinned here, so any drift in the
shared scaffolding or the fallback fails. The median intro
lines are spliced into the golden bytes below with values
calculated by hand from the fixture rows, beside the splice.
"""

import types
import unittest
from typing import cast

from labelward.pages.all_acceptance_decisions_print import (
    AllAcceptanceDecisionsPrintPagesMixin,
)
from labelward.pages.all_adjudication_decisions_print import (
    AllAdjudicationDecisionsPrintPagesMixin,
)
from labelward.pages.all_exclusion_decisions_print import (
    AllExclusionDecisionsPrintPagesMixin4008,
)
from labelward.pages.all_reassignment_decisions_print import (
    AllReassignmentDecisionsPrintPagesMixin4020,
)
from labelward.pages.all_review_verdict_decisions_print import (
    AllReviewVerdictDecisionsPrintPagesMixin4013,
)
from labelward.pages.all_send_back_decisions_print import (
    AllSendBackDecisionsPrintPagesMixin4000,
)

SHEETS = [
    (
        "ACCEPTANCE",
        AllAcceptanceDecisionsPrintPagesMixin,
        "list_acceptance_decision_events",
        "all_acceptance_decisions_print_page",
        "accepted_single",
        "accept_single_undone",
    ),
    (
        "ADJUDICATION",
        AllAdjudicationDecisionsPrintPagesMixin,
        "list_adjudication_decision_events",
        "all_adjudication_decisions_print_page",
        "adjudicated",
        "adjudication_undone",
    ),
    (
        "EXCLUSION",
        AllExclusionDecisionsPrintPagesMixin4008,
        "list_exclusion_decision_events4008",
        "all_exclusion_decisions_print_page4008",
        "task_excluded",
        "task_unexcluded",
    ),
    (
        "REASSIGNMENT",
        AllReassignmentDecisionsPrintPagesMixin4020,
        "list_reassignment_decision_events4020",
        "all_reassignment_decisions_print_page4020",
        "assignment_reassigned",
        "assignment_removed",
    ),
    (
        "REVIEW_VERDICT",
        AllReviewVerdictDecisionsPrintPagesMixin4013,
        "list_review_verdict_decision_events4013",
        "all_review_verdict_decisions_print_page4013",
        "review_verdict",
        "review_verdict_cleared",
    ),
    (
        "SEND_BACK",
        AllSendBackDecisionsPrintPagesMixin4000,
        "list_send_back_decision_events4000",
        "all_send_back_decisions_print_page4000",
        "rework_requested",
        "rework_recalled",
    ),
]


def entries(kind_one: str, kind_two: str) -> list[dict[str, str]]:
    return [
        {
            "kind": kind_one,
            "batch_name": "Alpha <A> & B",
            "detail": 'detail <7> & "quoted" — café',
            "actor": "سارة <lead>",
            "created_at": "2026-12-30 10:00",
        },
        {
            "kind": kind_two,
            "batch_name": "دفعة ب",
            "detail": "سبب مكتوب",
            "actor": "ليلى",
            "created_at": "2026-12-29 09:00",
        },
        {
            "kind": kind_one,
            "batch_name": "Gamma",
            "detail": "",
            "actor": "",
            "created_at": "2026-12-28 08:00",
        },
    ]


def sheet(
    mixin: type, store_name: str, page_name: str, rows: list[dict[str, str]]
) -> bytes:
    page = mixin()
    page.store = types.SimpleNamespace(**{store_name: lambda: rows})
    return cast(bytes, getattr(page, page_name)())


# Median intros, by hand from the fixture rows above: the three
# batches (Alpha, the Arabic-named batch, Gamma) hold one
# decision each, so the per-batch counts are [1, 1, 1] and the
# median is the middle count, 1.00. The named actors hold one
# decision each and the empty actor stays outside, so the
# per-actor counts are [1, 1] and the median is
# (1 + 1) / 2 = 1.00. With no entries both medians are
# undefined, never 0. Each pair is (golden intro, median intro
# with {batch} and {actor} for those two hand values); the
# splice asserts the golden intro occurs exactly once, so the
# full byte comparison below loses no check.
MEDIAN_INTROS = {
    "ACCEPTANCE": (
        "Each entry names the batch as recorded now,\n"
        "the recorded detail with the written reason, and who decided,\n"
        "newest first, read now; printing it accepts and undoes\n"
        "nothing.",
        "Median acceptance decisions per batch: {batch}\n"
        "(the middle recorded acceptance decision count per batch\n"
        "named in this register, each such batch weighted equally;\n"
        "NIST/SEMATECH e-Handbook 1.3.5.1, no typical decision\n"
        "count imposed).\n"
        "Median acceptance decisions per actor across batches: "
        "{actor} (the middle recorded\n"
        "acceptance decision count per named actor across batches,\n"
        "each such actor weighted equally; a decision with no\n"
        "recorded actor stays outside). Each entry names the batch\n"
        "as recorded now,\n"
        "the recorded detail with the written reason, and who decided,\n"
        "newest first, read now; printing it accepts and undoes\n"
        "nothing.",
    ),
    "ADJUDICATION": (
        "Each entry names the batch as recorded now,\n"
        "the recorded detail with the written reason, and who decided,\n"
        "newest first, read now; printing it adjudicates and undoes\n"
        "nothing.",
        "Median adjudication decisions per batch: {batch}\n"
        "(the middle recorded adjudication decision count per\n"
        "batch named in this register, each such batch weighted\n"
        "equally; NIST/SEMATECH e-Handbook 1.3.5.1, no typical\n"
        "decision count imposed).\n"
        "Median adjudication decisions per actor across batches: "
        "{actor} (the middle recorded\n"
        "adjudication decision count per named actor across batches,\n"
        "each such actor weighted equally; a decision with no\n"
        "recorded actor stays outside). Each entry names the batch\n"
        "as recorded now,\n"
        "the recorded detail with the written reason, and who decided,\n"
        "newest first, read now; printing it adjudicates and undoes\n"
        "nothing.",
    ),
    "EXCLUSION": (
        "Each entry names the batch as recorded\n"
        "now, the recorded detail with the written reason, and who decided,\n"
        "newest first, read now; printing it excludes and un-excludes\n"
        "nothing.",
        "Median exclusion decisions per batch: {batch}\n"
        "(the middle recorded exclusion/un-exclusion\n"
        "decision count per batch named in this register, each such\n"
        "batch weighted equally; NIST/SEMATECH e-Handbook 1.3.5.1, no\n"
        "typical decision count imposed).\n"
        "Median exclusion decisions per actor across batches: "
        "{actor} (the middle recorded\n"
        "exclusion decision count per named actor across batches,\n"
        "each such actor weighted equally; a decision with no\n"
        "recorded actor stays outside). Each entry names the batch\n"
        "as recorded\n"
        "now, the recorded detail with the written reason, and who decided,\n"
        "newest first, read now; printing it excludes and un-excludes\n"
        "nothing.",
    ),
    "REASSIGNMENT": (
        "Each entry names the batch as recorded now,\n"
        "the recorded detail, and who decided,\n"
        "newest first, read now; printing it reassigns and removes\n"
        "nothing.",
        "Median reassignment decisions per batch: {batch}\n"
        "(the middle recorded reassignment/removal decision\n"
        "count per batch named in this register, each such\n"
        "batch weighted equally; NIST/SEMATECH e-Handbook\n"
        "1.3.5.1, no typical decision count imposed).\n"
        "Median reassignment decisions per actor across batches: "
        "{actor} (the middle recorded\n"
        "reassignment decision count per named actor across batches,\n"
        "each such actor weighted equally; a decision with no\n"
        "recorded actor stays outside). Each entry names the batch\n"
        "as recorded now,\n"
        "the recorded detail, and who decided,\n"
        "newest first, read now; printing it reassigns and removes\n"
        "nothing.",
    ),
    "REVIEW_VERDICT": (
        "Each entry names the batch as recorded now,\n"
        "the recorded detail, and who decided, newest first, read now;\n"
        "printing it records and clears nothing.",
        "Median review verdict decisions per batch: {batch}\n"
        "(the middle recorded review verdict decision count per\n"
        "batch named in this register, each such batch weighted\n"
        "equally; NIST/SEMATECH e-Handbook 1.3.5.1, no typical\n"
        "decision count imposed).\n"
        "Median review verdict decisions per actor across batches: "
        "{actor} (the middle recorded\n"
        "review verdict decision count per named actor across\n"
        "batches, each such actor weighted equally; a decision\n"
        "with no recorded actor stays outside). Each entry names\n"
        "the batch as recorded now, the recorded detail, and who\n"
        "decided,\n"
        "newest first, read now; printing it records and clears\n"
        "nothing.",
    ),
    "SEND_BACK": (
        "Each entry names the batch as recorded now,\n"
        "the recorded detail with the written note, and who decided,\n"
        "newest first, read now; printing it sends back and recalls\n"
        "nothing.",
        "Median send-back decisions per batch: {batch}\n"
        "(the middle recorded send-back/recall decision count\n"
        "per batch named in this register, each such batch\n"
        "weighted equally; NIST/SEMATECH e-Handbook 1.3.5.1, no\n"
        "typical decision count imposed).\n"
        "Median send-back decisions per actor across batches: "
        "{actor} (the middle recorded\n"
        "send-back decision count per named actor across batches,\n"
        "each such actor weighted equally; a decision with no\n"
        "recorded actor stays outside). Each entry names the batch\n"
        "as recorded now,\n"
        "the recorded detail with the written note, and who decided,\n"
        "newest first, read now; printing it sends back and recalls\n"
        "nothing.",
    ),
}


def expected(name: str, populated: bool) -> bytes:
    golden = cast(str, globals()[name + ("_POPULATED" if populated else "_EMPTY")])
    old_intro, median_intro = MEDIAN_INTROS[name]
    if golden.count(old_intro) != 1:
        raise AssertionError(f"{name}: golden intro not found exactly once")
    # Hand values from the counts above: populated 1.00 and
    # 1.00; empty undefined and undefined.
    value = "1.00" if populated else "undefined"
    return golden.replace(
        old_intro, median_intro.format(batch=value, actor=value)
    ).encode()


class KindDecisionPrintPageGoldenTest(unittest.TestCase):
    def test_populated_sheets_are_byte_identical(self) -> None:
        for name, mixin, store, page, kind_one, kind_two in SHEETS:
            with self.subTest(sheet=name):
                self.assertEqual(
                    sheet(mixin, store, page, entries(kind_one, kind_two)),
                    expected(name, populated=True),
                )

    def test_empty_sheets_are_byte_identical(self) -> None:
        for name, mixin, store, page, _kind_one, _kind_two in SHEETS:
            with self.subTest(sheet=name):
                self.assertEqual(
                    sheet(mixin, store, page, []),
                    expected(name, populated=False),
                )


ACCEPTANCE_POPULATED = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">\n<title>'
    "Printable acceptance decisions</title>\n<style>\nbody{font-family:syst"
    "em-ui,sans-serif;margin:2rem auto;max-width:56rem;\npadding:0 1rem;li"
    "ne-height:1.45;color:#1a1a1a}\ntable{border-collapse:collapse;margin:"
    ".6rem 0;width:100%}\ntd,th{border:1px solid #bbb;padding:.3rem .55rem"
    ";text-align:left}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}\n.si"
    "gn div{flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@media"
    " print{\n.no-print{display:none}\nbody{margin:0;max-width:none}\n}\n</st"
    'yle></head><body>\n<p class="no-print"><a href="/">Back to batches</a'
    '>\n<a href="/acceptance-decisions.csv">Download acceptance\ndecisions '
    "as CSV</a>\nUse your browser's print command for a paper or PDF copy;"
    " this line\ndoes not print.</p>\n<h1>Printable acceptance decisions</h"
    "1>\n<p>Decisions 3. Accepted 2.\nUndone 1. Each entry names the batch "
    "as recorded now,\nthe recorded detail with the written reason, and wh"
    "o decided,\nnewest first, read now; printing it accepts and undoes\nno"
    "thing.</p>\n<table><tr><th>Action</th><th>Batch</th><th>Detail (as re"
    "corded)</th>\n<th>By</th><th>When</th></tr><tr><td>accepted</td><td d"
    'ir="auto">Alpha &lt;A&gt; &amp; B</td><td dir="auto">detail &lt;7&gt'
    '; &amp; &quot;quoted&quot; — café</td><td dir="auto">سارة &lt;lead&g'
    't;</td><td>2026-12-30 10:00</td></tr><tr><td>undone</td><td dir="aut'
    'o">دفعة ب</td><td dir="auto">سبب مكتوب</td><td dir="auto">ليلى</td><'
    'td>2026-12-29 09:00</td></tr><tr><td>accepted</td><td dir="auto">Gam'
    'ma</td><td dir="auto"></td><td dir="auto"></td><td>2026-12-28 08:00<'
    '/td></tr></table>\n<div class="sign"><div>Prepared by / date</div>\n<d'
    "iv>Reviewed by / date</div></div>\n</body></html>"
)

ACCEPTANCE_EMPTY = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">\n<title>'
    "Printable acceptance decisions</title>\n<style>\nbody{font-family:syst"
    "em-ui,sans-serif;margin:2rem auto;max-width:56rem;\npadding:0 1rem;li"
    "ne-height:1.45;color:#1a1a1a}\ntable{border-collapse:collapse;margin:"
    ".6rem 0;width:100%}\ntd,th{border:1px solid #bbb;padding:.3rem .55rem"
    ";text-align:left}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}\n.si"
    "gn div{flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@media"
    " print{\n.no-print{display:none}\nbody{margin:0;max-width:none}\n}\n</st"
    'yle></head><body>\n<p class="no-print"><a href="/">Back to batches</a'
    '>\n<a href="/acceptance-decisions.csv">Download acceptance\ndecisions '
    "as CSV</a>\nUse your browser's print command for a paper or PDF copy;"
    " this line\ndoes not print.</p>\n<h1>Printable acceptance decisions</h"
    "1>\n<p>Decisions 0. Accepted 0.\nUndone 0. Each entry names the batch "
    "as recorded now,\nthe recorded detail with the written reason, and wh"
    "o decided,\nnewest first, read now; printing it accepts and undoes\nno"
    "thing.</p>\n<table><tr><th>Action</th><th>Batch</th><th>Detail (as re"
    'corded)</th>\n<th>By</th><th>When</th></tr><tr><td colspan="5">No acc'
    'eptance decision has been recorded.</td></tr></table>\n<div class="si'
    'gn"><div>Prepared by / date</div>\n<div>Reviewed by / date</div></div'
    ">\n</body></html>"
)

ADJUDICATION_POPULATED = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">\n<title>'
    "Printable adjudication decisions</title>\n<style>\nbody{font-family:sy"
    "stem-ui,sans-serif;margin:2rem auto;max-width:56rem;\npadding:0 1rem;"
    "line-height:1.45;color:#1a1a1a}\ntable{border-collapse:collapse;margi"
    "n:.6rem 0;width:100%}\ntd,th{border:1px solid #bbb;padding:.3rem .55r"
    "em;text-align:left}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}\n."
    "sign div{flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@med"
    "ia print{\n.no-print{display:none}\nbody{margin:0;max-width:none}\n}\n</"
    'style></head><body>\n<p class="no-print"><a href="/">Back to batches<'
    '/a>\n<a href="/adjudication-decisions.csv">Download adjudication\ndeci'
    "sions as CSV</a>\nUse your browser's print command for a paper or PDF"
    " copy; this line\ndoes not print.</p>\n<h1>Printable adjudication deci"
    "sions</h1>\n<p>Decisions 3. Adjudicated 2.\nUndone 1. Each entry names"
    " the batch as recorded now,\nthe recorded detail with the written rea"
    "son, and who decided,\nnewest first, read now; printing it adjudicate"
    "s and undoes\nnothing.</p>\n<table><tr><th>Action</th><th>Batch</th><t"
    "h>Detail (as recorded)</th>\n<th>By</th><th>When</th></tr><tr><td>adj"
    'udicated</td><td dir="auto">Alpha &lt;A&gt; &amp; B</td><td dir="aut'
    'o">detail &lt;7&gt; &amp; &quot;quoted&quot; — café</td><td dir="aut'
    'o">سارة &lt;lead&gt;</td><td>2026-12-30 10:00</td></tr><tr><td>undon'
    'e</td><td dir="auto">دفعة ب</td><td dir="auto">سبب مكتوب</td><td dir'
    '="auto">ليلى</td><td>2026-12-29 09:00</td></tr><tr><td>adjudicated</'
    'td><td dir="auto">Gamma</td><td dir="auto"></td><td dir="auto"></td>'
    '<td>2026-12-28 08:00</td></tr></table>\n<div class="sign"><div>Prepar'
    "ed by / date</div>\n<div>Reviewed by / date</div></div>\n</body></html"
    ">"
)

ADJUDICATION_EMPTY = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">\n<title>'
    "Printable adjudication decisions</title>\n<style>\nbody{font-family:sy"
    "stem-ui,sans-serif;margin:2rem auto;max-width:56rem;\npadding:0 1rem;"
    "line-height:1.45;color:#1a1a1a}\ntable{border-collapse:collapse;margi"
    "n:.6rem 0;width:100%}\ntd,th{border:1px solid #bbb;padding:.3rem .55r"
    "em;text-align:left}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}\n."
    "sign div{flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@med"
    "ia print{\n.no-print{display:none}\nbody{margin:0;max-width:none}\n}\n</"
    'style></head><body>\n<p class="no-print"><a href="/">Back to batches<'
    '/a>\n<a href="/adjudication-decisions.csv">Download adjudication\ndeci'
    "sions as CSV</a>\nUse your browser's print command for a paper or PDF"
    " copy; this line\ndoes not print.</p>\n<h1>Printable adjudication deci"
    "sions</h1>\n<p>Decisions 0. Adjudicated 0.\nUndone 0. Each entry names"
    " the batch as recorded now,\nthe recorded detail with the written rea"
    "son, and who decided,\nnewest first, read now; printing it adjudicate"
    "s and undoes\nnothing.</p>\n<table><tr><th>Action</th><th>Batch</th><t"
    "h>Detail (as recorded)</th>\n<th>By</th><th>When</th></tr><tr><td col"
    'span="5">No adjudication decision has been recorded.</td></tr></tabl'
    'e>\n<div class="sign"><div>Prepared by / date</div>\n<div>Reviewed by '
    "/ date</div></div>\n</body></html>"
)

EXCLUSION_POPULATED = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">\n<title>'
    "Printable exclusion decisions</title>\n<style>\nbody{font-family:syste"
    "m-ui,sans-serif;margin:2rem auto;max-width:56rem;\npadding:0 1rem;lin"
    "e-height:1.45;color:#1a1a1a}\ntable{border-collapse:collapse;margin:."
    "6rem 0;width:100%}\ntd,th{border:1px solid #bbb;padding:.3rem .55rem;"
    "text-align:left}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}\n.sig"
    "n div{flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@media "
    "print{\n.no-print{display:none}\nbody{margin:0;max-width:none}\n}\n</sty"
    'le></head><body>\n<p class="no-print"><a href="/">Back to batches</a>'
    '\n<a href="/exclusion-decisions.csv">Download exclusion\ndecisions as '
    "CSV</a>\nUse your browser's print command for a paper or PDF copy; th"
    "is line\ndoes not print.</p>\n<h1>Printable exclusion decisions</h1>\n<"
    "p>Decisions 3. Excluded 2.\nUnexcluded 1. Each entry names the batch "
    "as recorded\nnow, the recorded detail with the written reason, and wh"
    "o decided,\nnewest first, read now; printing it excludes and un-exclu"
    "des\nnothing.</p>\n<table><tr><th>Action</th><th>Batch</th><th>Detail "
    "(as recorded)</th>\n<th>By</th><th>When</th></tr><tr><td>excluded</td"
    '><td dir="auto">Alpha &lt;A&gt; &amp; B</td><td dir="auto">detail &l'
    't;7&gt; &amp; &quot;quoted&quot; — café</td><td dir="auto">سارة &lt;'
    "lead&gt;</td><td>2026-12-30 10:00</td></tr><tr><td>unexcluded</td><t"
    'd dir="auto">دفعة ب</td><td dir="auto">سبب مكتوب</td><td dir="auto">'
    "ليلى</td><td>2026-12-29 09:00</td></tr><tr><td>excluded</td><td dir="
    '"auto">Gamma</td><td dir="auto"></td><td dir="auto"></td><td>2026-12'
    '-28 08:00</td></tr></table>\n<div class="sign"><div>Prepared by / dat'
    "e</div>\n<div>Reviewed by / date</div></div>\n</body></html>"
)

EXCLUSION_EMPTY = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">\n<title>'
    "Printable exclusion decisions</title>\n<style>\nbody{font-family:syste"
    "m-ui,sans-serif;margin:2rem auto;max-width:56rem;\npadding:0 1rem;lin"
    "e-height:1.45;color:#1a1a1a}\ntable{border-collapse:collapse;margin:."
    "6rem 0;width:100%}\ntd,th{border:1px solid #bbb;padding:.3rem .55rem;"
    "text-align:left}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}\n.sig"
    "n div{flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@media "
    "print{\n.no-print{display:none}\nbody{margin:0;max-width:none}\n}\n</sty"
    'le></head><body>\n<p class="no-print"><a href="/">Back to batches</a>'
    '\n<a href="/exclusion-decisions.csv">Download exclusion\ndecisions as '
    "CSV</a>\nUse your browser's print command for a paper or PDF copy; th"
    "is line\ndoes not print.</p>\n<h1>Printable exclusion decisions</h1>\n<"
    "p>Decisions 0. Excluded 0.\nUnexcluded 0. Each entry names the batch "
    "as recorded\nnow, the recorded detail with the written reason, and wh"
    "o decided,\nnewest first, read now; printing it excludes and un-exclu"
    "des\nnothing.</p>\n<table><tr><th>Action</th><th>Batch</th><th>Detail "
    '(as recorded)</th>\n<th>By</th><th>When</th></tr><tr><td colspan="5">'
    "No exclusion decision has been recorded.</td></tr></table>\n<div clas"
    's="sign"><div>Prepared by / date</div>\n<div>Reviewed by / date</div>'
    "</div>\n</body></html>"
)

REASSIGNMENT_POPULATED = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">\n<title>'
    "Printable reassignment decisions</title>\n<style>\nbody{font-family:sy"
    "stem-ui,sans-serif;margin:2rem auto;max-width:56rem;\npadding:0 1rem;"
    "line-height:1.45;color:#1a1a1a}\ntable{border-collapse:collapse;margi"
    "n:.6rem 0;width:100%}\ntd,th{border:1px solid #bbb;padding:.3rem .55r"
    "em;text-align:left}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}\n."
    "sign div{flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@med"
    "ia print{\n.no-print{display:none}\nbody{margin:0;max-width:none}\n}\n</"
    'style></head><body>\n<p class="no-print"><a href="/">Back to batches<'
    '/a>\n<a href="/reassignment-decisions.csv">Download reassignment\ndeci'
    "sions as CSV</a>\nUse your browser's print command for a paper or PDF"
    " copy; this line\ndoes not print.</p>\n<h1>Printable reassignment deci"
    "sions</h1>\n<p>Decisions 3. Reassigned 2.\nRemoved 1. Each entry names"
    " the batch as recorded now,\nthe recorded detail, and who decided,\nne"
    "west first, read now; printing it reassigns and removes\nnothing.</p>"
    "\n<table><tr><th>Action</th><th>Batch</th><th>Detail (as recorded)</t"
    'h>\n<th>By</th><th>When</th></tr><tr><td>reassigned</td><td dir="auto'
    '">Alpha &lt;A&gt; &amp; B</td><td dir="auto">detail &lt;7&gt; &amp; '
    '&quot;quoted&quot; — café</td><td dir="auto">سارة &lt;lead&gt;</td><'
    'td>2026-12-30 10:00</td></tr><tr><td>removed</td><td dir="auto">دفعة'
    ' ب</td><td dir="auto">سبب مكتوب</td><td dir="auto">ليلى</td><td>2026'
    '-12-29 09:00</td></tr><tr><td>reassigned</td><td dir="auto">Gamma</t'
    'd><td dir="auto">not recorded</td><td dir="auto">not recorded</td><t'
    'd>2026-12-28 08:00</td></tr></table>\n<div class="sign"><div>Prepared'
    " by / date</div>\n<div>Reviewed by / date</div></div>\n</body></html>"
)

REASSIGNMENT_EMPTY = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">\n<title>'
    "Printable reassignment decisions</title>\n<style>\nbody{font-family:sy"
    "stem-ui,sans-serif;margin:2rem auto;max-width:56rem;\npadding:0 1rem;"
    "line-height:1.45;color:#1a1a1a}\ntable{border-collapse:collapse;margi"
    "n:.6rem 0;width:100%}\ntd,th{border:1px solid #bbb;padding:.3rem .55r"
    "em;text-align:left}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}\n."
    "sign div{flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@med"
    "ia print{\n.no-print{display:none}\nbody{margin:0;max-width:none}\n}\n</"
    'style></head><body>\n<p class="no-print"><a href="/">Back to batches<'
    '/a>\n<a href="/reassignment-decisions.csv">Download reassignment\ndeci'
    "sions as CSV</a>\nUse your browser's print command for a paper or PDF"
    " copy; this line\ndoes not print.</p>\n<h1>Printable reassignment deci"
    "sions</h1>\n<p>Decisions 0. Reassigned 0.\nRemoved 0. Each entry names"
    " the batch as recorded now,\nthe recorded detail, and who decided,\nne"
    "west first, read now; printing it reassigns and removes\nnothing.</p>"
    "\n<table><tr><th>Action</th><th>Batch</th><th>Detail (as recorded)</t"
    'h>\n<th>By</th><th>When</th></tr><tr><td colspan="5">No reassignment '
    'decision has been recorded.</td></tr></table>\n<div class="sign"><div'
    ">Prepared by / date</div>\n<div>Reviewed by / date</div></div>\n</body"
    "></html>"
)

REVIEW_VERDICT_POPULATED = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">\n<title>'
    "Printable review verdict decisions</title>\n<style>\nbody{font-family:"
    "system-ui,sans-serif;margin:2rem auto;max-width:56rem;\npadding:0 1re"
    "m;line-height:1.45;color:#1a1a1a}\ntable{border-collapse:collapse;mar"
    "gin:.6rem 0;width:100%}\ntd,th{border:1px solid #bbb;padding:.3rem .5"
    "5rem;text-align:left}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}"
    "\n.sign div{flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@m"
    "edia print{\n.no-print{display:none}\nbody{margin:0;max-width:none}\n}\n"
    '</style></head><body>\n<p class="no-print"><a href="/">Back to batche'
    's</a>\n<a href="/review-verdict-decisions.csv">Download review verdic'
    "t\ndecisions as CSV</a>\nUse your browser's print command for a paper "
    "or PDF copy; this line\ndoes not print.</p>\n<h1>Printable review verd"
    "ict decisions</h1>\n<p>Decisions 3. Recorded 2.\nCleared 1. Each entry"
    " names the batch as recorded now,\nthe recorded detail, and who decid"
    "ed, newest first, read now;\nprinting it records and clears nothing.<"
    "/p>\n<table><tr><th>Action</th><th>Batch</th><th>Detail (as recorded)"
    '</th>\n<th>By</th><th>When</th></tr><tr><td>recorded</td><td dir="aut'
    'o">Alpha &lt;A&gt; &amp; B</td><td dir="auto">detail &lt;7&gt; &amp;'
    ' &quot;quoted&quot; — café</td><td dir="auto">سارة &lt;lead&gt;</td>'
    '<td>2026-12-30 10:00</td></tr><tr><td>cleared</td><td dir="auto">دفع'
    'ة ب</td><td dir="auto">سبب مكتوب</td><td dir="auto">ليلى</td><td>202'
    '6-12-29 09:00</td></tr><tr><td>recorded</td><td dir="auto">Gamma</td'
    '><td dir="auto">not recorded</td><td dir="auto">not recorded</td><td'
    '>2026-12-28 08:00</td></tr></table>\n<div class="sign"><div>Prepared '
    "by / date</div>\n<div>Reviewed by / date</div></div>\n</body></html>"
)

REVIEW_VERDICT_EMPTY = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">\n<title>'
    "Printable review verdict decisions</title>\n<style>\nbody{font-family:"
    "system-ui,sans-serif;margin:2rem auto;max-width:56rem;\npadding:0 1re"
    "m;line-height:1.45;color:#1a1a1a}\ntable{border-collapse:collapse;mar"
    "gin:.6rem 0;width:100%}\ntd,th{border:1px solid #bbb;padding:.3rem .5"
    "5rem;text-align:left}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}"
    "\n.sign div{flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@m"
    "edia print{\n.no-print{display:none}\nbody{margin:0;max-width:none}\n}\n"
    '</style></head><body>\n<p class="no-print"><a href="/">Back to batche'
    's</a>\n<a href="/review-verdict-decisions.csv">Download review verdic'
    "t\ndecisions as CSV</a>\nUse your browser's print command for a paper "
    "or PDF copy; this line\ndoes not print.</p>\n<h1>Printable review verd"
    "ict decisions</h1>\n<p>Decisions 0. Recorded 0.\nCleared 0. Each entry"
    " names the batch as recorded now,\nthe recorded detail, and who decid"
    "ed, newest first, read now;\nprinting it records and clears nothing.<"
    "/p>\n<table><tr><th>Action</th><th>Batch</th><th>Detail (as recorded)"
    '</th>\n<th>By</th><th>When</th></tr><tr><td colspan="5">No review ver'
    'dict decision has been recorded.</td></tr></table>\n<div class="sign"'
    "><div>Prepared by / date</div>\n<div>Reviewed by / date</div></div>\n<"
    "/body></html>"
)

SEND_BACK_POPULATED = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">\n<title>'
    "Printable send-back decisions</title>\n<style>\nbody{font-family:syste"
    "m-ui,sans-serif;margin:2rem auto;max-width:56rem;\npadding:0 1rem;lin"
    "e-height:1.45;color:#1a1a1a}\ntable{border-collapse:collapse;margin:."
    "6rem 0;width:100%}\ntd,th{border:1px solid #bbb;padding:.3rem .55rem;"
    "text-align:left}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}\n.sig"
    "n div{flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@media "
    "print{\n.no-print{display:none}\nbody{margin:0;max-width:none}\n}\n</sty"
    'le></head><body>\n<p class="no-print"><a href="/">Back to batches</a>'
    '\n<a href="/send-back-decisions.csv">Download send-back\ndecisions as '
    "CSV</a>\nUse your browser's print command for a paper or PDF copy; th"
    "is line\ndoes not print.</p>\n<h1>Printable send-back decisions</h1>\n<"
    "p>Decisions 3. Sent back 2.\nRecalled 1. Each entry names the batch a"
    "s recorded now,\nthe recorded detail with the written note, and who d"
    "ecided,\nnewest first, read now; printing it sends back and recalls\nn"
    "othing.</p>\n<table><tr><th>Action</th><th>Batch</th><th>Detail (as r"
    "ecorded)</th>\n<th>By</th><th>When</th></tr><tr><td>sent_back</td><td"
    ' dir="auto">Alpha &lt;A&gt; &amp; B</td><td dir="auto">detail &lt;7&'
    'gt; &amp; &quot;quoted&quot; — café</td><td dir="auto">سارة &lt;lead'
    "&gt;</td><td>2026-12-30 10:00</td></tr><tr><td>recalled</td><td dir="
    '"auto">دفعة ب</td><td dir="auto">سبب مكتوب</td><td dir="auto">ليلى</'
    'td><td>2026-12-29 09:00</td></tr><tr><td>sent_back</td><td dir="auto'
    '">Gamma</td><td dir="auto">not recorded</td><td dir="auto">not recor'
    'ded</td><td>2026-12-28 08:00</td></tr></table>\n<div class="sign"><di'
    "v>Prepared by / date</div>\n<div>Reviewed by / date</div></div>\n</bod"
    "y></html>"
)

SEND_BACK_EMPTY = (
    '<!DOCTYPE html><html lang="en"><head>\n<meta charset="utf-8">\n<title>'
    "Printable send-back decisions</title>\n<style>\nbody{font-family:syste"
    "m-ui,sans-serif;margin:2rem auto;max-width:56rem;\npadding:0 1rem;lin"
    "e-height:1.45;color:#1a1a1a}\ntable{border-collapse:collapse;margin:."
    "6rem 0;width:100%}\ntd,th{border:1px solid #bbb;padding:.3rem .55rem;"
    "text-align:left}\n.sign{margin-top:2.5rem;display:flex;gap:3rem}\n.sig"
    "n div{flex:1;border-top:1px solid #1a1a1a;padding-top:.3rem}\n@media "
    "print{\n.no-print{display:none}\nbody{margin:0;max-width:none}\n}\n</sty"
    'le></head><body>\n<p class="no-print"><a href="/">Back to batches</a>'
    '\n<a href="/send-back-decisions.csv">Download send-back\ndecisions as '
    "CSV</a>\nUse your browser's print command for a paper or PDF copy; th"
    "is line\ndoes not print.</p>\n<h1>Printable send-back decisions</h1>\n<"
    "p>Decisions 0. Sent back 0.\nRecalled 0. Each entry names the batch a"
    "s recorded now,\nthe recorded detail with the written note, and who d"
    "ecided,\nnewest first, read now; printing it sends back and recalls\nn"
    "othing.</p>\n<table><tr><th>Action</th><th>Batch</th><th>Detail (as r"
    'ecorded)</th>\n<th>By</th><th>When</th></tr><tr><td colspan="5">No se'
    'nd-back decision has been recorded.</td></tr></table>\n<div class="si'
    'gn"><div>Prepared by / date</div>\n<div>Reviewed by / date</div></div'
    ">\n</body></html>"
)
