"""Golden bytes for the backup / cause-category / cause sheets (4302).

All three sheets print through the shared
``two_kind_decision_print_page`` helper; these bytes are each sheet
exactly as it printed before the unification. Populated is 4
entries by hand per sheet: first kind twice, second kind once,
and one unknown kind, so the printed split is total 4, first 2,
second 2 -- the second count is derived as total minus first, so
the unknown kind counts in the second bucket and its action cell
prints the raw kind; a "fixed" count or a swapped first kind
cannot pass silently. Arabic text, markup to escape, and
``None``/empty detail and actor fields (printed ``not
recorded``); empty is total 0 with the colspan-4 empty row. Any
drift in the shared scaffolding, the counts, or any sheet's own
words fails here.

Median by hand, each populated sheet: named lead once,
one unrecorded (outside), Karim <K> once, named actor once,
named-actor counts [1, 1, 1] and the middle count is
1.00. Empty sheets: no named actor, so undefined.
"""

import types
import unittest
from typing import cast

from labelward.pages.backup_decisions_print import BackupDecisionsPrintPagesMixin
from labelward.pages.cause_category_changes_print import (
    CauseCategoryChangesPrintPagesMixin,
)
from labelward.pages.cause_decisions_print import CauseDecisionsPrintPagesMixin


def entries(first_kind: str, second_kind: str) -> list[dict[str, str | None]]:
    return [
        {
            "kind": first_kind,
            "detail": 'سبب <7> & "quoted"',
            "actor": "ليلى",
            "created_at": "2026-12-30 10:00",
        },
        {
            "kind": second_kind,
            "detail": None,
            "actor": None,
            "created_at": "2026-12-29 09:00",
        },
        {
            "kind": "mystery-kind",
            "detail": "",
            "actor": "Karim <K>",
            "created_at": "2026-12-28 08:00",
        },
        {
            "kind": first_kind,
            "detail": "plain & simple",
            "actor": "سارة",
            "created_at": "2026-12-27 07:00",
        },
    ]


def backup_sheet(rows: list[dict[str, str | None]]) -> bytes:
    page = BackupDecisionsPrintPagesMixin()
    page.store = types.SimpleNamespace(list_backup_events=lambda: rows)
    return cast(bytes, page.backup_decisions_print_page())


def cause_category_sheet(rows: list[dict[str, str | None]]) -> bytes:
    page = CauseCategoryChangesPrintPagesMixin()
    page.store = types.SimpleNamespace(list_cause_category_events=lambda: rows)
    return cast(bytes, page.cause_category_changes_print_page())


def cause_sheet(rows: list[dict[str, str | None]]) -> bytes:
    page = CauseDecisionsPrintPagesMixin()
    page.store = types.SimpleNamespace(list_pattern_cause_events=lambda: rows)
    return cast(bytes, page.cause_decisions_print_page())


BACKUP_POPULATED = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta '
    b'charset="utf-8">\n<title>Printable backup dec'
    b"isions</title>\n<style>\nbody{font-family:syst"
    b"em-ui,sans-serif;margin:2rem auto;max-width:"
    b"56rem;\npadding:0 1rem;line-height:1.45;color"
    b":#1a1a1a}\ntable{border-collapse:collapse;mar"
    b"gin:.6rem 0;width:100%}\ntd,th{border:1px sol"
    b"id #bbb;padding:.3rem .55rem;text-align:left"
    b"}\n.sign{margin-top:2.5rem;display:flex;gap:3"
    b"rem}\n.sign div{flex:1;border-top:1px solid #"
    b"1a1a1a;padding-top:.3rem}\n@media print{\n.no-"
    b"print{display:none}\nbody{margin:0;max-width:"
    b'none}\n}\n</style></head><body>\n<p class="no-p'
    b'rint"><a href="/backup">Back to Backup</a>\n<'
    b'a href="/backup/decisions.csv">Download back'
    b"up decisions as CSV</a>\nUse your browser's p"
    b"rint command for a paper or PDF copy; this l"
    b"ine\ndoes not print.</p>\n<h1>Printable backup"
    b" decisions</h1>\n<p>Decisions 4: created 2 "
    b"\xc2\xb7 restored 2.\nMedian backup decisions per "
    b"actor: 1.00\n(the middle recorded backup cr"
    b"eated/restored decision count per\nactor na"
    b"med in this register, each such actor weig"
    b"hted equally;\nNIST/SEMATECH e-Handbook 1.3"
    b".5.1, no typical decision count\nimposed). "
    b"Every backup creation and resto"
    b"re stays on record here, newest\nfirst, read "
    b"now. Printing it creates and restores nothin"
    b"g.</p>\n<table><tr><th>Decision</th><th>Backu"
    b"p (as recorded)</th>\n<th>By</th><th>When</th"
    b'></tr><tr><td>created</td><td dir="auto">\xd8\xb3\xd8'
    b"\xa8\xd8\xa8 &lt;7&gt; &amp; &quot;quoted&quot;</td><"
    b'td dir="auto">\xd9\x84\xd9\x8a\xd9\x84\xd9\x89</td><td>2026-12-30 10'
    b':00</td></tr><tr><td>restored</td><td dir="a'
    b'uto">not recorded</td><td dir="auto">not rec'
    b"orded</td><td>2026-12-29 09:00</td></tr><tr>"
    b'<td>mystery-kind</td><td dir="auto">not reco'
    b'rded</td><td dir="auto">Karim &lt;K&gt;</td>'
    b"<td>2026-12-28 08:00</td></tr><tr><td>create"
    b'd</td><td dir="auto">plain &amp; simple</td>'
    b'<td dir="auto">\xd8\xb3\xd8\xa7\xd8\xb1\xd8\xa9</td><td>2026-12-27 0'
    b'7:00</td></tr></table>\n<div class="sign"><di'
    b"v>Prepared by / date</div>\n<div>Reviewed by "
    b"/ date</div></div>\n</body></html>"
)


BACKUP_EMPTY = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta '
    b'charset="utf-8">\n<title>Printable backup dec'
    b"isions</title>\n<style>\nbody{font-family:syst"
    b"em-ui,sans-serif;margin:2rem auto;max-width:"
    b"56rem;\npadding:0 1rem;line-height:1.45;color"
    b":#1a1a1a}\ntable{border-collapse:collapse;mar"
    b"gin:.6rem 0;width:100%}\ntd,th{border:1px sol"
    b"id #bbb;padding:.3rem .55rem;text-align:left"
    b"}\n.sign{margin-top:2.5rem;display:flex;gap:3"
    b"rem}\n.sign div{flex:1;border-top:1px solid #"
    b"1a1a1a;padding-top:.3rem}\n@media print{\n.no-"
    b"print{display:none}\nbody{margin:0;max-width:"
    b'none}\n}\n</style></head><body>\n<p class="no-p'
    b'rint"><a href="/backup">Back to Backup</a>\n<'
    b'a href="/backup/decisions.csv">Download back'
    b"up decisions as CSV</a>\nUse your browser's p"
    b"rint command for a paper or PDF copy; this l"
    b"ine\ndoes not print.</p>\n<h1>Printable backup"
    b" decisions</h1>\n<p>Decisions 0: created 0 "
    b"\xc2\xb7 restored 0.\nMedian backup decisions per "
    b"actor: undefined\n(the middle recorded back"
    b"up created/restored decision count per\nact"
    b"or named in this register, each such actor"
    b" weighted equally;\nNIST/SEMATECH e-Handboo"
    b"k 1.3.5.1, no typical decision count\nimpos"
    b"ed). Every backup creation and resto"
    b"re stays on record here, newest\nfirst, read "
    b"now. Printing it creates and restores nothin"
    b"g.</p>\n<table><tr><th>Decision</th><th>Backu"
    b"p (as recorded)</th>\n<th>By</th><th>When</th"
    b'></tr><tr><td colspan="4">No backup has been'
    b" created or restored yet.</td></tr></table>\n"
    b'<div class="sign"><div>Prepared by / date</d'
    b"iv>\n<div>Reviewed by / date</div></div>\n</bo"
    b"dy></html>"
)


CAUSE_CATEGORY_POPULATED = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta '
    b'charset="utf-8">\n<title>Printable cause-cate'
    b"gory changes</title>\n<style>\nbody{font-famil"
    b"y:system-ui,sans-serif;margin:2rem auto;max-"
    b"width:56rem;\npadding:0 1rem;line-height:1.45"
    b";color:#1a1a1a}\ntable{border-collapse:collap"
    b"se;margin:.6rem 0;width:100%}\ntd,th{border:1"
    b"px solid #bbb;padding:.3rem .55rem;text-alig"
    b"n:left}\n.sign{margin-top:2.5rem;display:flex"
    b";gap:3rem}\n.sign div{flex:1;border-top:1px s"
    b"olid #1a1a1a;padding-top:.3rem}\n@media print"
    b"{\n.no-print{display:none}\nbody{margin:0;max-"
    b"width:none}\n}\n</style></head><body>\n<p class"
    b'="no-print"><a href="/errors">Back to Repeat'
    b'ed errors</a>\n<a href="/errors/category-chan'
    b'ges.csv">Download cause-category\nchanges as '
    b"CSV</a>\nUse your browser's print command for"
    b" a paper or PDF copy; this line\ndoes not pri"
    b"nt.</p>\n<h1>Printable cause-category changes"
    b"</h1>\n<p>Changes 4: renamed 2 \xc2\xb7 removed 2."
    b"\nMedian cause-category changes per actor: "
    b"1.00\n(the middle recorded cause-category r"
    b"enamed/removed change count\nper actor name"
    b"d in this register, each such actor weight"
    b"ed equally;\nNIST/SEMATECH e-Handbook 1.3.5"
    b".1, no typical change count imposed). Rena"
    b"ming a category replaces its standing na"
    b"me and removing it\ndeletes it from the regis"
    b"ter; every change stays on record\nhere, newe"
    b"st first, read now. Printing it renames and "
    b"removes\nnothing.</p>\n<table><tr><th>Change</"
    b"th><th>Category (as recorded)</th>\n<th>By</t"
    b"h><th>When</th></tr><tr><td>renamed</td><td "
    b'dir="auto">\xd8\xb3\xd8\xa8\xd8\xa8 &lt;7&gt; &amp; &quot;quot'
    b'ed&quot;</td><td dir="auto">\xd9\x84\xd9\x8a\xd9\x84\xd9\x89</td><td'
    b">2026-12-30 10:00</td></tr><tr><td>removed</"
    b'td><td dir="auto">not recorded</td><td dir="'
    b'auto">not recorded</td><td>2026-12-29 09:00<'
    b'/td></tr><tr><td>mystery-kind</td><td dir="a'
    b'uto">not recorded</td><td dir="auto">Karim &'
    b"lt;K&gt;</td><td>2026-12-28 08:00</td></tr><"
    b'tr><td>renamed</td><td dir="auto">plain &amp'
    b'; simple</td><td dir="auto">\xd8\xb3\xd8\xa7\xd8\xb1\xd8\xa9</td><td'
    b">2026-12-27 07:00</td></tr></table>\n<div cla"
    b'ss="sign"><div>Prepared by / date</div>\n<div'
    b">Reviewed by / date</div></div>\n</body></htm"
    b"l>"
)


CAUSE_CATEGORY_EMPTY = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta '
    b'charset="utf-8">\n<title>Printable cause-cate'
    b"gory changes</title>\n<style>\nbody{font-famil"
    b"y:system-ui,sans-serif;margin:2rem auto;max-"
    b"width:56rem;\npadding:0 1rem;line-height:1.45"
    b";color:#1a1a1a}\ntable{border-collapse:collap"
    b"se;margin:.6rem 0;width:100%}\ntd,th{border:1"
    b"px solid #bbb;padding:.3rem .55rem;text-alig"
    b"n:left}\n.sign{margin-top:2.5rem;display:flex"
    b";gap:3rem}\n.sign div{flex:1;border-top:1px s"
    b"olid #1a1a1a;padding-top:.3rem}\n@media print"
    b"{\n.no-print{display:none}\nbody{margin:0;max-"
    b"width:none}\n}\n</style></head><body>\n<p class"
    b'="no-print"><a href="/errors">Back to Repeat'
    b'ed errors</a>\n<a href="/errors/category-chan'
    b'ges.csv">Download cause-category\nchanges as '
    b"CSV</a>\nUse your browser's print command for"
    b" a paper or PDF copy; this line\ndoes not pri"
    b"nt.</p>\n<h1>Printable cause-category changes"
    b"</h1>\n<p>Changes 0: renamed 0 \xc2\xb7 removed 0."
    b"\nMedian cause-category changes per actor: "
    b"undefined\n(the middle recorded cause-categ"
    b"ory renamed/removed change count\nper actor"
    b" named in this register, each such actor w"
    b"eighted equally;\nNIST/SEMATECH e-Handbook "
    b"1.3.5.1, no typical change count imposed)."
    b" Renaming a category replaces its standing"
    b" na"
    b"me and removing it\ndeletes it from the regis"
    b"ter; every change stays on record\nhere, newe"
    b"st first, read now. Printing it renames and "
    b"removes\nnothing.</p>\n<table><tr><th>Change</"
    b"th><th>Category (as recorded)</th>\n<th>By</t"
    b'h><th>When</th></tr><tr><td colspan="4">No c'
    b"ause category has been renamed or removed ye"
    b't.</td></tr></table>\n<div class="sign"><div>'
    b"Prepared by / date</div>\n<div>Reviewed by / "
    b"date</div></div>\n</body></html>"
)


CAUSE_POPULATED = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta '
    b'charset="utf-8">\n<title>Printable pattern-ca'
    b"use decisions</title>\n<style>\nbody{font-fami"
    b"ly:system-ui,sans-serif;margin:2rem auto;max"
    b"-width:56rem;\npadding:0 1rem;line-height:1.4"
    b"5;color:#1a1a1a}\ntable{border-collapse:colla"
    b"pse;margin:.6rem 0;width:100%}\ntd,th{border:"
    b"1px solid #bbb;padding:.3rem .55rem;text-ali"
    b"gn:left}\n.sign{margin-top:2.5rem;display:fle"
    b"x;gap:3rem}\n.sign div{flex:1;border-top:1px "
    b"solid #1a1a1a;padding-top:.3rem}\n@media prin"
    b"t{\n.no-print{display:none}\nbody{margin:0;max"
    b"-width:none}\n}\n</style></head><body>\n<p clas"
    b's="no-print"><a href="/errors">Back to Repea'
    b'ted errors</a>\n<a href="/errors/cause-decisi'
    b'ons.csv">Download pattern-cause\ndecisions as'
    b" CSV</a>\nUse your browser's print command fo"
    b"r a paper or PDF copy; this line\ndoes not pr"
    b"int.</p>\n<h1>Printable pattern-cause decisio"
    b"ns</h1>\n<p>Decisions 4: recorded 2 \xc2\xb7 clear"
    b"ed 2.\nMedian pattern-cause decisions per a"
    b"ctor: 1.00\n(the middle recorded pattern-ca"
    b"use recording/clearing\ndecision count per "
    b"actor named in this register, each\nsuch ac"
    b"tor weighted equally; NIST/SEMATECH e-Hand"
    b"book\n1.3.5.1, no typical decision count im"
    b"posed). Recording\na cause replaces the pat"
    b"tern'"
    b"s standing cause and\nclearing returns it to uncategorised; "
    b"every decision\nstays on recor"
    b"d here, newest first, read now. Printing\n"
    b"it records and clears nothing.</p>\n<table><tr><"
    b"th>Decision</th><th>Pattern (as recorded)</t"
    b"h>\n<th>By</th><th>When</th></tr><tr><td>reco"
    b'rded</td><td dir="auto">\xd8\xb3\xd8\xa8\xd8\xa8 &lt;7&gt; &am'
    b'p; &quot;quoted&quot;</td><td dir="auto">\xd9\x84\xd9'
    b"\x8a\xd9\x84\xd9\x89</td><td>2026-12-30 10:00</td></tr><tr>"
    b'<td>cleared</td><td dir="auto">not recorded<'
    b'/td><td dir="auto">not recorded</td><td>2026'
    b"-12-29 09:00</td></tr><tr><td>mystery-kind</"
    b'td><td dir="auto">not recorded</td><td dir="'
    b'auto">Karim &lt;K&gt;</td><td>2026-12-28 08:'
    b'00</td></tr><tr><td>recorded</td><td dir="au'
    b'to">plain &amp; simple</td><td dir="auto">\xd8\xb3'
    b"\xd8\xa7\xd8\xb1\xd8\xa9</td><td>2026-12-27 07:00</td></tr></t"
    b'able>\n<div class="sign"><div>Prepared by / d'
    b"ate</div>\n<div>Reviewed by / date</div></div"
    b">\n</body></html>"
)


CAUSE_EMPTY = (
    b'<!DOCTYPE html><html lang="en"><head>\n<meta '
    b'charset="utf-8">\n<title>Printable pattern-ca'
    b"use decisions</title>\n<style>\nbody{font-fami"
    b"ly:system-ui,sans-serif;margin:2rem auto;max"
    b"-width:56rem;\npadding:0 1rem;line-height:1.4"
    b"5;color:#1a1a1a}\ntable{border-collapse:colla"
    b"pse;margin:.6rem 0;width:100%}\ntd,th{border:"
    b"1px solid #bbb;padding:.3rem .55rem;text-ali"
    b"gn:left}\n.sign{margin-top:2.5rem;display:fle"
    b"x;gap:3rem}\n.sign div{flex:1;border-top:1px "
    b"solid #1a1a1a;padding-top:.3rem}\n@media prin"
    b"t{\n.no-print{display:none}\nbody{margin:0;max"
    b"-width:none}\n}\n</style></head><body>\n<p clas"
    b's="no-print"><a href="/errors">Back to Repea'
    b'ted errors</a>\n<a href="/errors/cause-decisi'
    b'ons.csv">Download pattern-cause\ndecisions as'
    b" CSV</a>\nUse your browser's print command fo"
    b"r a paper or PDF copy; this line\ndoes not pr"
    b"int.</p>\n<h1>Printable pattern-cause decisio"
    b"ns</h1>\n<p>Decisions 0: recorded 0 \xc2\xb7 clear"
    b"ed 0.\nMedian pattern-cause decisions per a"
    b"ctor: undefined\n(the middle recorded patte"
    b"rn-cause recording/clearing\ndecision count"
    b" per actor named in this register, each\nsu"
    b"ch actor weighted equally; NIST/SEMATECH e"
    b"-Handbook\n1.3.5.1, no typical decision cou"
    b"nt imposed). Recording\na cause replaces th"
    b"e pattern'"
    b"s standing cause and\nclearing returns it to uncategorised; "
    b"every decision\nstays on recor"
    b"d here, newest first, read now. Printing\n"
    b"it records and clears nothing.</p>\n<table><tr><"
    b"th>Decision</th><th>Pattern (as recorded)</t"
    b"h>\n<th>By</th><th>When</th></tr><tr><td cols"
    b'pan="4">No pattern cause has been recorded o'
    b"r cleared yet.</td></tr></table>\n<div class="
    b'"sign"><div>Prepared by / date</div>\n<div>Re'
    b"viewed by / date</div></div>\n</body></html>"
)


class TwoKindDecisionPrintPageGoldenTest(unittest.TestCase):
    def test_backup_sheet_bytes(self) -> None:
        self.assertEqual(
            backup_sheet(entries("backup-created", "backup-restored")),
            BACKUP_POPULATED,
        )
        self.assertEqual(backup_sheet([]), BACKUP_EMPTY)

    def test_cause_category_sheet_bytes(self) -> None:
        self.assertEqual(
            cause_category_sheet(
                entries("cause-category-renamed", "cause-category-removed")
            ),
            CAUSE_CATEGORY_POPULATED,
        )
        self.assertEqual(cause_category_sheet([]), CAUSE_CATEGORY_EMPTY)

    def test_cause_sheet_bytes(self) -> None:
        self.assertEqual(
            cause_sheet(entries("pattern-cause-recorded", "pattern-cause-cleared")),
            CAUSE_POPULATED,
        )
        self.assertEqual(cause_sheet([]), CAUSE_EMPTY)


if __name__ == "__main__":
    unittest.main()
