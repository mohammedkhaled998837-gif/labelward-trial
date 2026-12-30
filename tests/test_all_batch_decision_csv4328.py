"""Shared all-batch decision CSV shape, byte for byte.

Hand-written first from the four registers' recorded behaviour:
header ``action,batch,detail,by,when`` with CRLF line ends, the
action as the register names it, a formula-leading detail
quote-prefixed, an empty detail printed empty, an empty actor
printed "not recorded", Arabic kept as written, and csv quoting
for a batch with a comma and a detail with quotes. An empty
register is the header only; an unknown kind raises KeyError.
"""

import unittest

from labelward.pages.register_csv import all_batch_decision_csv
from labelward.store_common import KindDecisionRow

ACTIONS = {"rework_requested": "sent_back", "rework_recalled": "recalled"}


class AllBatchDecisionCsvTest(unittest.TestCase):
    def test_populated_rows_are_byte_exact(self) -> None:
        entries: list[KindDecisionRow] = [
            {
                "kind": "rework_requested",
                "batch_name": "دفعة أ",
                "detail": "=cmd",
                "actor": "",
                "created_at": "2026-12-30T00:00:00",
            },
            {
                "kind": "rework_recalled",
                "batch_name": "Batch, B",
                "detail": "",
                "actor": "منى",
                "created_at": "2026-12-30T01:00:00",
            },
            {
                "kind": "rework_requested",
                "batch_name": "Batch C",
                "detail": 'قال "تمام"',
                "actor": "=Lead",
                "created_at": "2026-12-30T02:00:00",
            },
        ]
        self.assertEqual(
            all_batch_decision_csv(entries, ACTIONS),
            "action,batch,detail,by,when\r\n"
            "sent_back,دفعة أ,'=cmd,not recorded,2026-12-30T00:00:00\r\n"
            'recalled,"Batch, B",,منى,2026-12-30T01:00:00\r\n'
            'sent_back,Batch C,"قال ""تمام""",\'=Lead,2026-12-30T02:00:00\r\n',
        )

    def test_empty_register_is_header_only(self) -> None:
        self.assertEqual(
            all_batch_decision_csv([], ACTIONS),
            "action,batch,detail,by,when\r\n",
        )

    def test_unknown_kind_raises_key_error(self) -> None:
        entries: list[KindDecisionRow] = [
            {
                "kind": "something_else",
                "batch_name": "Batch A",
                "detail": "note",
                "actor": "Mona",
                "created_at": "2026-12-30T00:00:00",
            }
        ]
        with self.assertRaises(KeyError):
            all_batch_decision_csv(entries, ACTIONS)


class AllBatchDecisionCsvNoActorFallbackTest(unittest.TestCase):
    """The acceptance/adjudication/exclusion registers print an
    unrecorded actor empty, as their sheets do; the flag keeps
    that byte for byte instead of "not recorded"."""

    def test_populated_rows_are_byte_exact(self) -> None:
        entries: list[KindDecisionRow] = [
            {
                "kind": "accepted_single",
                "batch_name": "دفعة أ",
                "detail": "=cmd",
                "actor": "",
                "created_at": "2026-12-30T00:00:00",
            },
            {
                "kind": "accept_single_undone",
                "batch_name": "Batch, B",
                "detail": "",
                "actor": "منى",
                "created_at": "2026-12-30T01:00:00",
            },
            {
                "kind": "accepted_single",
                "batch_name": "Batch C",
                "detail": 'قال "تمام"',
                "actor": "=Lead",
                "created_at": "2026-12-30T02:00:00",
            },
        ]
        actions = {
            "accepted_single": "accepted",
            "accept_single_undone": "undone",
        }
        self.assertEqual(
            all_batch_decision_csv(entries, actions, actor_not_recorded=False),
            "action,batch,detail,by,when\r\n"
            "accepted,دفعة أ,'=cmd,,2026-12-30T00:00:00\r\n"
            'undone,"Batch, B",,منى,2026-12-30T01:00:00\r\n'
            'accepted,Batch C,"قال ""تمام""",\'=Lead,2026-12-30T02:00:00\r\n',
        )

    def test_empty_register_is_header_only(self) -> None:
        self.assertEqual(
            all_batch_decision_csv([], ACTIONS, actor_not_recorded=False),
            "action,batch,detail,by,when\r\n",
        )

    def test_unknown_kind_raises_key_error(self) -> None:
        entries: list[KindDecisionRow] = [
            {
                "kind": "something_else",
                "batch_name": "Batch A",
                "detail": "note",
                "actor": "",
                "created_at": "2026-12-30T00:00:00",
            }
        ]
        with self.assertRaises(KeyError):
            all_batch_decision_csv(entries, ACTIONS, actor_not_recorded=False)


if __name__ == "__main__":
    unittest.main()
