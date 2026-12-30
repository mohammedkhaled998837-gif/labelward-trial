"""Golden CSV bytes for the five action decision registers (4414).

The handover, instruction, labeler status, training, and
year-archive decision CSVs write through the shared
``action_decision_csv`` helper; these bytes are all five exactly
as they printed before the unification on main ``d5d60e6``
(populated with Arabic text carrying markup, a comma, and quotes,
a formula-leading detail and actor, ``None`` and empty detail,
``None`` and empty actor printing "not recorded", and an unknown
kind where the register's action names pass it through, and
empty), so any drift in the shared shape fails here.

Median column, by hand from the fixture rows: the named actors
are the first row's actor once and "=Lead" once; the ``None``
and empty actors stay outside, so the per-actor counts are
[1, 1] and the median is (1 + 1) / 2 = 1.00 on every populated
row. Empty registers are header only, median column included.
"""

import unittest
from typing import cast

from labelward.pages.handover_decisions_print import (
    HandoverDecisionsPrintPagesMixin,
)
from labelward.pages.instruction_decisions_print import (
    InstructionDecisionsPrintPagesMixin,
)
from labelward.pages.labeler_status_history_print import (
    LabelerStatusHistoryPrintPagesMixin,
)
from labelward.pages.training_decisions_print import (
    TrainingDecisionsPrintPagesMixin,
)
from labelward.pages.year_archive_decisions_print import (
    YearArchiveDecisionsPrintPagesMixin,
)


def entries(
    first_kind: str, second_kind: str, third_kind: str
) -> list[dict[str, str | int | None]]:
    return [
        {
            "id": 1,
            "batch_id": None,
            "item_id": None,
            "kind": first_kind,
            "actor": "سارة",
            "detail": 'وردية ليلية, "أ" <b>',
            "created_at": "2026-12-30T10:00:00",
        },
        {
            "id": 2,
            "batch_id": None,
            "item_id": None,
            "kind": second_kind,
            "actor": None,
            "detail": None,
            "created_at": "2026-12-29T09:00:00",
        },
        {
            "id": 3,
            "batch_id": None,
            "item_id": None,
            "kind": third_kind,
            "actor": "",
            "detail": "=formula",
            "created_at": "2026-12-28T08:00:00",
        },
        {
            "id": 4,
            "batch_id": None,
            "item_id": None,
            "kind": first_kind,
            "actor": "=Lead",
            "detail": "",
            "created_at": "2026-12-27T07:00:00",
        },
    ]


class Store:
    def __init__(
        self, recorded: list[dict[str, str | int | None]], method: str
    ) -> None:
        self._entries = recorded
        setattr(self, method, lambda: self._entries)


def sheet_csv(
    page_class: type,
    store_method: str,
    csv_method: str,
    recorded: list[dict[str, str | int | None]],
) -> bytes:
    page = page_class()
    page.store = Store(recorded, store_method)
    return cast(bytes, getattr(page, csv_method)())


def body(first_action: str, second_action: str, third_action: str) -> str:
    return (
        f'{first_action},"وردية ليلية, ""أ"" <b>",سارة,'
        "2026-12-30T10:00:00,1.00\r\n"
        f"{second_action},,not recorded,2026-12-29T09:00:00,1.00\r\n"
        f"{third_action},'=formula,not recorded,"
        "2026-12-28T08:00:00,1.00\r\n"
        f"{first_action},,'=Lead,2026-12-27T07:00:00,1.00\r\n"
    )


CASES = [
    (
        HandoverDecisionsPrintPagesMixin,
        "list_handover_decision_events",
        "handover_decisions_csv",
        entries("handover_created", "handover_withdrawn", "handover_created"),
        "action,shift,by,when,median_handover_decisions_per_actor\r\n",
        body("created", "withdrawn", "created"),
    ),
    (
        InstructionDecisionsPrintPagesMixin,
        "list_instruction_decision_events",
        "instruction_decisions_csv",
        entries(
            "instruction-set-created",
            "instruction-version-withdrawn",
            "mystery-kind",
        ),
        "action,detail,by,when,median_instruction_decisions_per_actor\r\n",
        body("set-created", "version-withdrawn", "mystery-kind"),
    ),
    (
        LabelerStatusHistoryPrintPagesMixin,
        "list_labeler_status_events",
        "labeler_status_history_csv",
        entries("labeler_left", "labeler_reactivated", "labeler_left"),
        "action,detail,by,when,median_labeler_status_decisions_per_actor\r\n",
        body("left", "reactivated", "left"),
    ),
    (
        TrainingDecisionsPrintPagesMixin,
        "list_training_decision_events",
        "training_decisions_csv",
        entries("training-created", "training-cancelled", "mystery-kind"),
        "action,detail,by,when,median_training_decisions_per_actor\r\n",
        body("created", "cancelled", "mystery-kind"),
    ),
    (
        YearArchiveDecisionsPrintPagesMixin,
        "list_year_archive_decision_events",
        "year_archive_decisions_csv",
        entries("year-archived", "year-deleted", "mystery-kind"),
        "action,detail,by,when,median_year_archive_decisions_per_actor\r\n",
        body("archived", "deleted", "mystery-kind"),
    ),
]


class ActionDecisionCsvTest(unittest.TestCase):
    def test_populated_registers_are_byte_exact(self) -> None:
        for page_class, store_method, csv_method, recorded, header, rows in CASES:
            with self.subTest(csv=csv_method):
                self.assertEqual(
                    sheet_csv(page_class, store_method, csv_method, recorded),
                    header + rows,
                )

    def test_empty_registers_are_header_only(self) -> None:
        for page_class, store_method, csv_method, _recorded, header, _rows in CASES:
            with self.subTest(csv=csv_method):
                self.assertEqual(
                    sheet_csv(page_class, store_method, csv_method, []),
                    header,
                )


if __name__ == "__main__":
    unittest.main()
