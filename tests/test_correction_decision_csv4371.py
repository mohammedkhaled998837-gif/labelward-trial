"""Golden CSV bytes for the five correction decision registers (4371).

The client feedback, delivery checklist, quality gate, rework queue,
and span review decision CSVs write through the shared
``correction_decision_csv`` helper; these bytes are all five exactly
as they printed before the unification on main ``e434980``
(populated with one corrected, one withdrawn, and one restored entry
carrying Arabic text, formula-leading cells, an empty reason, actor,
and person printed empty with no "not recorded" fallback, a batch
with a comma, and a subject with quotes, and empty), so any drift
in the shared shape fails here.
"""

import unittest
from typing import cast

from labelward.pages.client_feedback_decisions_print import (
    ClientFeedbackDecisionsPrintPagesMixin,
)
from labelward.pages.delivery_checklist_decisions_print import (
    DeliveryChecklistDecisionsPrintPagesMixin,
)
from labelward.pages.quality_gate_decisions_print import (
    QualityGateDecisionsPrintPagesMixin,
)
from labelward.pages.rework_queue_decisions_print import (
    ReworkQueueDecisionsPrintPagesMixin,
)
from labelward.pages.span_review_decisions_print import (
    SpanReviewDecisionsPrintPagesMixin,
)

BASE = [
    {
        "batch_name": "دفعة أ",
        "subject": "=ref-1",
        "person": "سارة",
        "old_value": "open",
        "new_value": "addressed",
        "reason": "مراجعة العميل",
        "actor": "منى",
        "created_at": "2026-12-30T10:00:00",
    },
    {
        "batch_name": "Batch, B",
        "subject": "ref-2",
        "person": "",
        "old_value": "standing",
        "new_value": "withdrawn",
        "reason": "",
        "actor": "",
        "created_at": "2026-12-29T09:00:00",
    },
    {
        "batch_name": "Gamma",
        "subject": 'قال "تمام"',
        "person": "=Person",
        "old_value": "withdrawn",
        "new_value": "standing",
        "reason": "=still valid",
        "actor": "=Lead",
        "created_at": "2026-12-28T08:00:00",
    },
]


def rows(subject_key: str, person_key: str | None = None) -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []
    for entry in BASE:
        row = {
            key: value
            for key, value in entry.items()
            if key not in ("subject", "person")
        }
        row[subject_key] = entry["subject"]
        if person_key is not None:
            row[person_key] = entry["person"]
        entries.append(row)
    return entries


class Store:
    def __init__(self, entries: list[dict[str, str]], method: str) -> None:
        self._entries = entries
        setattr(self, method, lambda: self._entries)


def sheet_csv(
    page_class: type,
    store_method: str,
    csv_method: str,
    entries: list[dict[str, str]],
) -> bytes:
    page = page_class()
    page.store = Store(entries, store_method)
    return cast(bytes, getattr(page, csv_method)())


SINGLE_ROWS = (
    "corrected,دفعة أ,'=ref-1,open,addressed,مراجعة العميل,منى,"
    "2026-12-30T10:00:00\r\n"
    'withdrawn,"Batch, B",ref-2,standing,withdrawn,,,'
    "2026-12-29T09:00:00\r\n"
    'restored,Gamma,"قال ""تمام""",withdrawn,standing,'
    "'=still valid,'=Lead,2026-12-28T08:00:00\r\n"
)
PAIR_ROWS = (
    "corrected,دفعة أ,'=ref-1,سارة,open,addressed,مراجعة العميل,منى,"
    "2026-12-30T10:00:00\r\n"
    'withdrawn,"Batch, B",ref-2,,standing,withdrawn,,,'
    "2026-12-29T09:00:00\r\n"
    'restored,Gamma,"قال ""تمام""",\'=Person,withdrawn,standing,'
    "'=still valid,'=Lead,2026-12-28T08:00:00\r\n"
)

CASES = [
    (
        ClientFeedbackDecisionsPrintPagesMixin,
        "list_client_feedback_decision_events",
        "client_feedback_decisions_csv",
        rows("reference"),
        "action,batch,reference,old_value,new_value,reason,by,when,"
        "median_client_feedback_decisions_per_batch,"
        "median_all_client_feedback_decisions_per_actor\r\n",
        # Hand: three named batches record one decision each
        # (counts 1, 1, 1, median 1.00); two named actors record
        # one each and the blank actor stays outside (counts
        # 1, 1, median 1.00), on every row.
        SINGLE_ROWS.replace("\r\n", ",1.00,1.00\r\n"),
    ),
    (
        DeliveryChecklistDecisionsPrintPagesMixin,
        "list_delivery_checklist_decision_events",
        "delivery_checklist_decisions_csv",
        rows("item"),
        "action,batch,item,old_value,new_value,reason,by,when,"
        "median_delivery_checklist_decisions_per_batch,"
        "median_all_delivery_checklist_decisions_per_actor\r\n",
        # Each named batch records one decision, and each named
        # actor records one decision (the blank actor stays
        # outside), so both medians are 1.00 on every row.
        SINGLE_ROWS.replace("\r\n", ",1.00,1.00\r\n"),
    ),
    (
        QualityGateDecisionsPrintPagesMixin,
        "list_quality_gate_decision_events",
        "quality_gate_decisions_csv",
        rows("basis"),
        "action,batch,basis,old_value,new_value,reason,by,when,"
        "median_quality_gate_decisions_per_batch,"
        "median_all_quality_gate_decisions_per_actor\r\n",
        # Hand: three named batches record one decision each
        # (counts 1, 1, 1, median 1.00); two named actors record
        # one each and the blank actor stays outside (counts
        # 1, 1, median 1.00), on every row.
        SINGLE_ROWS.replace("\r\n", ",1.00,1.00\r\n"),
    ),
    (
        ReworkQueueDecisionsPrintPagesMixin,
        "list_rework_queue_decision_events",
        "rework_queue_decisions_csv",
        rows("item", "assignee"),
        "action,batch,item,assignee,old_value,new_value,reason,by,when,"
        "median_rework_queue_decisions_per_batch,"
        "median_all_rework_queue_decisions_per_actor\r\n",
        # Hand: batch counts 1, 1, 1 give median 1.00; named
        # actor counts 1, 1 (blank outside) give median 1.00.
        PAIR_ROWS.replace("\r\n", ",1.00,1.00\r\n"),
    ),
    (
        SpanReviewDecisionsPrintPagesMixin,
        "list_span_review_decision_events",
        "span_review_decisions_csv",
        rows("task", "reviewer"),
        "action,batch,task,reviewer,old_value,new_value,reason,by,when,"
        "median_span_review_decisions_per_batch,"
        "median_all_span_review_decisions_per_actor\r\n",
        # Hand: batch counts 1, 1, 1 give median 1.00; named
        # actor counts 1, 1 (blank outside) give median 1.00.
        PAIR_ROWS.replace("\r\n", ",1.00,1.00\r\n"),
    ),
]


class CorrectionDecisionCsvTest(unittest.TestCase):
    def test_populated_registers_are_byte_exact(self) -> None:
        for page_class, store_method, csv_method, entries, header, body in CASES:
            with self.subTest(csv=csv_method):
                self.assertEqual(
                    sheet_csv(page_class, store_method, csv_method, entries),
                    header + body,
                )

    def test_empty_registers_are_header_only(self) -> None:
        for page_class, store_method, csv_method, _entries, header, _body in CASES:
            with self.subTest(csv=csv_method):
                self.assertEqual(
                    sheet_csv(page_class, store_method, csv_method, []),
                    header,
                )


if __name__ == "__main__":
    unittest.main()
