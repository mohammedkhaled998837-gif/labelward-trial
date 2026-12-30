"""5792: one press, one transaction.

1. Correcting a delivered final: decision + correction record +
   delivery version + files are one transaction. Failing each step
   in turn leaves the database exactly as it was (hand check: the
   accepted-single final 'up' by Lead5792 is still there, no
   correction row, version 1 still current).
2. Wages, two connections on one file: both screens read 8 h.
   First corrects 8 -> 9 (pay 9 x 20 = 180.00). Second, still
   holding the 8 h screen, corrects to 10 and is refused by name;
   history holds exactly one row, 8 -> 9. Adding to a statement
   cancelled through the other connection is refused too.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from typing import TYPE_CHECKING
from unittest import mock

from labelward import export_correction, exporters
from labelward.importers import parse_csv
from labelward.store import Store, StoreError

if TYPE_CHECKING:
    from labelward.store_common import Annotation

LABELS = ["up", "down"]


def ann(label: str) -> list[Annotation]:
    return [{"label": label, "bbox": None, "coord": None}]


def dump(store: Store) -> list[str]:
    return sorted(store.db.iterdump())


def delivered_accepted(store: Store) -> tuple[int, int]:
    result = parse_csv("id,text,label,annotator\n579201,task one,up,Ana5792\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        "Batch5792", "classification", LABELS, "csv", result
    )
    assert isinstance(batch_id, int)
    item = store.list_items(batch_id)[0]
    store.accept_single(item["id"], "Lead5792", "only labeler, checked")
    for fmt in ("csv", "report", "report_json"):
        exporters.make_delivery(store, batch_id, fmt, created_by="Lead5792")
    return batch_id, item["id"]


class CorrectionAtomicTest(unittest.TestCase):
    def test_each_step_failure_restores_database_exactly(self) -> None:
        steps = [
            "adjudicate",
            "record_final_correction",
            "ensure_delivery_version",
            "make_delivery",
            "update_delivery_version_snapshot",
        ]
        for step in steps:
            with self.subTest(step=step):
                store = Store(":memory:")
                try:
                    batch_id, item_id = delivered_accepted(store)
                    before = dump(store)
                    boom = RuntimeError(f"5792 boom at {step}")
                    if step == "make_delivery":
                        patch = mock.patch.object(
                            export_correction, "make_delivery", side_effect=boom
                        )
                    else:
                        patch = mock.patch.object(store, step, side_effect=boom)
                    with patch, self.assertRaises(RuntimeError):
                        exporters.correct_final(
                            store,
                            item_id,
                            ann("down"),
                            "new fact 5792",
                            "reason 5792",
                            "Lead5792",
                        )
                    self.assertEqual(dump(store), before)
                    state = store.item_state(item_id)
                    self.assertIsNotNone(state["accepted_single"])
                    self.assertEqual(store.list_final_corrections(batch_id), [])
                    current = store.current_delivery_version(batch_id)
                    assert current is not None
                    self.assertEqual(current["version_no"], 1)
                finally:
                    store.close()


class WageTwoConnectionsTest(unittest.TestCase):
    def test_stale_screen_refused_and_cancelled_statement_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "wages5792.sqlite3")
            first = Store(path)
            second = Store(path)
            try:
                labeler, _ = first.add_labeler("Sara5792")
                statement_id = first.create_wage_statement(
                    "2026-12-01",
                    "2026-12-31",
                    "EGP",
                    "2",
                    created_by="Lead5792",
                )
                entry_id = first.add_wage_entry(
                    statement_id,
                    labeler["id"],
                    "8",
                    "20",
                    recorded_by="Lead5792",
                )
                # Both screens read 8 h x 20. First saves 9 h.
                first.correct_wage_entry(
                    statement_id,
                    entry_id,
                    "9",
                    "20",
                    reason="extra hour",
                    actor="Lead5792",
                    expected_hours="8",
                    expected_hourly_rate="20",
                )
                with self.assertRaises(StoreError) as ctx:
                    second.correct_wage_entry(
                        statement_id,
                        entry_id,
                        "10",
                        "20",
                        reason="stale screen",
                        actor="Other5792",
                        expected_hours="8",
                        expected_hourly_rate="20",
                    )
                self.assertIn("9", str(ctx.exception))
                history = first.wage_entry_history(entry_id)
                self.assertEqual(len(history), 1)
                self.assertEqual(history[0]["old_hours"], "8")
                self.assertEqual(history[0]["new_hours"], "9")
                statement = first.get_wage_statement(statement_id)
                assert statement is not None
                # Hand: 9 x 20 = 180.00.
                self.assertEqual(statement["total_pay"], "180.00")
                # Cancel through one connection; add through other.
                first.cancel_wage_statement(
                    statement_id, reason="wrong period", actor="Lead5792"
                )
                other, _ = second.add_labeler("Omar5792")
                with self.assertRaises(StoreError):
                    second.add_wage_entry(
                        statement_id,
                        other["id"],
                        "5",
                        "20",
                        recorded_by="Other5792",
                    )
            finally:
                first.close()
                second.close()


if __name__ == "__main__":
    unittest.main()
