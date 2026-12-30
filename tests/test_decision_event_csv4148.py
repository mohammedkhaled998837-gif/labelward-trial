"""Golden bytes for the shared decision-event register CSV.

Derived by hand from the seven decision registers this helper replaced
(backup, cause, item-note, quiz, wage-entry, wage-statement and
archive-history): header ``decision,detail,by,when`` with CRLF line
endings, an unrecorded detail printing empty while an unrecorded
actor prints "not recorded", formula-leading cells prefixed with a
single quote, and ordinary CSV quoting for commas and quotes. Six
registers print an unknown kind as-is; the archive register's strict
lookup raises instead, and both choices stay with the caller.
"""

import unittest

from labelward.pages.register_common import decision_event_csv
from labelward.store_admin_types import EventRow

HEADER = ["decision", "detail", "by", "when"]
LABELS = {"backup-created": "created", "backup-restored": "restored"}


def event(
    kind: str, detail: str | None, actor: str | None, created_at: str
) -> EventRow:
    return {
        "id": 1,
        "batch_id": 2,
        "item_id": None,
        "kind": kind,
        "actor": actor,
        "detail": detail,
        "created_at": created_at,
    }


class DecisionEventCsvTest(unittest.TestCase):
    def test_empty_register_is_header_only(self) -> None:
        self.assertEqual(
            decision_event_csv([], HEADER, lambda kind: LABELS.get(kind, kind)),
            "decision,detail,by,when\r\n",
        )

    def test_golden_bytes_unknown_kind_as_is(self) -> None:
        events = [
            event("backup-created", None, None, "2026-12-30 01:02:03"),
            event("mystery-kind", "=clear, now", "@lead", "2026-12-30 02:03:04"),
            event("backup-restored", 'say "hi"', "", "2026-12-30 03:04:05"),
        ]
        self.assertEqual(
            decision_event_csv(events, HEADER, lambda kind: LABELS.get(kind, kind)),
            "decision,detail,by,when\r\n"
            "created,,not recorded,2026-12-30 01:02:03\r\n"
            "mystery-kind,\"'=clear, now\",'@lead,2026-12-30 02:03:04\r\n"
            'restored,"say ""hi""",not recorded,2026-12-30 03:04:05\r\n',
        )

    def test_strict_lookup_raises_on_unknown_kind(self) -> None:
        events = [event("mystery-kind", "plain", "Sara", "2026-12-30 01:02:03")]
        with self.assertRaises(KeyError):
            decision_event_csv(events, HEADER, lambda kind: LABELS[kind])


if __name__ == "__main__":
    unittest.main()
