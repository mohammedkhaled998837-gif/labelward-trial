"""Golden bytes for the shared detail/actor/when register CSV.

Derived by hand from the twelve batch-event registers this helper
replaced: header ``detail,<actor>,when`` with CRLF line endings,
an unrecorded detail printing empty while an unrecorded actor
prints "not recorded", formula-leading cells prefixed with a
single quote, and ordinary CSV quoting for commas and quotes.
"""

import unittest

from labelward.pages.register_common import detail_actor_csv
from labelward.store_admin_types import EventRow


def event(detail: str | None, actor: str | None, created_at: str) -> EventRow:
    return {
        "id": 1,
        "batch_id": 2,
        "item_id": None,
        "kind": "recorded",
        "actor": actor,
        "detail": detail,
        "created_at": created_at,
    }


class DetailActorCsvTest(unittest.TestCase):
    def test_empty_register_is_header_only(self) -> None:
        self.assertEqual(
            detail_actor_csv([], "accepted_by"),
            "detail,accepted_by,when\r\n",
        )

    def test_golden_bytes(self) -> None:
        events = [
            event(None, None, "2026-12-30 01:02:03"),
            event("=clear, now", "Sara", "2026-12-30 02:03:04"),
            event('say "hi"', "", "2026-12-30 03:04:05"),
            event("plain", "@lead", "2026-12-30 04:05:06"),
        ]
        self.assertEqual(
            detail_actor_csv(events, "reviewed_by"),
            "detail,reviewed_by,when\r\n"
            ",not recorded,2026-12-30 01:02:03\r\n"
            '"\'=clear, now",Sara,2026-12-30 02:03:04\r\n'
            '"say ""hi""",not recorded,2026-12-30 03:04:05\r\n'
            "plain,'@lead,2026-12-30 04:05:06\r\n",
        )


if __name__ == "__main__":
    unittest.main()
