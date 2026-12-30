"""Sum of printed lines = printed total (sheet 4093).

Hand calc: Sara 10h x 7.50 = 75.00; Omar 7.33h x 10.25 = 75.1325
-> 75.13 half-up per line; Mona 0.5h x 0 = 0.00. Hours 17.83,
pay 150.13. Payout lines sum to 150.13; Sara paid leaves 75.13.

Month: batch Old recorded 2026-11-15 with a send-back sent
2026-12-10, batch Dec recorded 2026-12-05 with a send-back sent
2026-12-12. December prints only the Dec batch row (1 sent,
0 reworked, 1 open), so the printed month total and the printed
per-labeler rows must sum to 1/0/1, never counting Old.

Throughput: two labelers with one 0.00004s timed answer each
print 0.0000 + 0.0000 at four places, so the printed total
recorded seconds must be 0.0000, not the raw-sum 0.0001.
"""

import csv
import io
import unittest
from decimal import Decimal

from labelward.importers import parse_csv
from labelward.store import Store
from labelward.throughput import throughput_report
from tests.http_helper import HttpDay

LABELS = ["positive", "negative"]


def make_batch(store: Store, name: str, recorded_date: str) -> int:
    result = parse_csv("id,text\n1,one\n2,two\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result, recorded_date=recorded_date
    )
    return int(batch_id)


def send_back(store: Store, batch_id: int, labeler_id: int, sent: str) -> None:
    store.assign_batch(batch_id, [labeler_id], 0)
    assignment = store.assignments_for_labeler(labeler_id)[0]
    store.submit(assignment["id"], [{"label": "positive", "bbox": None, "coord": None}])
    store.request_rework(assignment["id"], "fix it", "Lead", recorded_date=sent)


class SumLinesTotal4093Test(unittest.TestCase):
    def test_wages_and_payout_lines_sum_to_total(self) -> None:
        store = Store(":memory:")
        self.addCleanup(store.close)
        ids = {}
        for name in ("Sara", "Omar", "Mona"):
            labeler, _ = store.add_labeler(name)
            ids[name] = labeler["id"]
        statement_id = store.create_wage_statement(
            "2026-12-21", "2026-12-27", "EGP", "2", created_by="Lead"
        )
        store.add_wage_entry(
            statement_id, ids["Sara"], "10", "7.50", recorded_by="Lead"
        )
        store.add_wage_entry(
            statement_id, ids["Omar"], "7.33", "10.25", recorded_by="Lead"
        )
        store.add_wage_entry(statement_id, ids["Mona"], "0.5", "0", recorded_by="Lead")
        statement = store.get_wage_statement(statement_id)
        assert statement is not None
        active = [e for e in statement["entries"] if not e["cancelled_at"]]
        self.assertEqual(
            sum(Decimal(e["hours"]) for e in active),
            Decimal(statement["total_hours"]),
        )
        self.assertEqual(
            sum(Decimal(e["pay"]) for e in active),
            Decimal(statement["total_pay"]),
        )
        self.assertEqual(statement["total_pay"], "150.13")
        rows = list(
            csv.reader(io.StringIO(store.wage_statement_csv(statement_id).decode()))
        )
        total_row = [r for r in rows if r and r[0] == "Total"][0]
        self.assertEqual(total_row[1], "17.83")
        self.assertEqual(total_row[4], "150.13")

        batch_id = store.create_payout_batch(statement_id, "Dec pay", "cash", "Lead")
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        self.assertEqual(
            sum(Decimal(line["amount"]) for line in batch["lines"]),
            Decimal(batch["total"]),
        )
        sara_line = [line for line in batch["lines"] if line["labeler_name"] == "Sara"][
            0
        ]
        store.mark_payout_paid(batch_id, sara_line["id"], "2026-12-28", "Lead", "ref-1")
        batch = store.get_payout_batch(batch_id)
        assert batch is not None
        paid_lines = sum(
            Decimal(line["amount"])
            for line in batch["lines"]
            if line["status"] == "paid"
        )
        self.assertEqual(paid_lines, Decimal(batch["paid_total"]))
        self.assertEqual(
            Decimal(batch["paid_total"]) + Decimal(batch["remaining"]),
            Decimal(batch["total"]),
        )
        self.assertEqual(batch["remaining"], "75.13")

    def test_month_rework_total_sums_printed_batch_rows(self) -> None:
        store = Store(":memory:")
        self.addCleanup(store.close)
        old_labeler, _ = store.add_labeler("OldHand")
        dec_labeler, _ = store.add_labeler("DecHand")
        old_batch = make_batch(store, "Old", "2026-11-15")
        dec_batch = make_batch(store, "Dec", "2026-12-05")
        send_back(store, old_batch, old_labeler["id"], "2026-12-10")
        send_back(store, dec_batch, dec_labeler["id"], "2026-12-12")

        month = store.month("2026-12-01", "2026-12-31")
        self.assertEqual([b["name"] for b in month["batches"]], ["Dec"])
        for key in ("rework_sent_back", "rework_reworked", "rework_still_open"):
            self.assertEqual(
                sum(b[key] for b in month["batches"]),
                month["totals"][key],
                key,
            )
            self.assertEqual(
                sum(p[key] for p in month["per_labeler"]),
                month["totals"][key],
                key,
            )
        self.assertEqual(month["totals"]["rework_sent_back"], 1)
        self.assertNotIn("OldHand", [p["name"] for p in month["per_labeler"]])

    def test_throughput_printed_total_sums_printed_lines(self) -> None:
        report = throughput_report(
            [(1, "Sara"), (2, "Omar")],
            [(1, "Sara", 0.00004), (2, "Omar", 0.00004)],
        )
        printed_lines = [f"{row['total_seconds']:.4f}" for row in report["labelers"]]
        self.assertEqual(printed_lines, ["0.0000", "0.0000"])
        printed_total = f"{sum(row['total_seconds'] for row in report['labelers']):.4f}"
        self.assertEqual(
            sum(Decimal(line) for line in printed_lines),
            Decimal(printed_total),
        )

    def test_month_screen_total_matches_batch_rows(self) -> None:
        day = HttpDay()
        self.addCleanup(day.close)
        store = day.store
        old_labeler, _ = store.add_labeler("OldHand")
        dec_labeler, _ = store.add_labeler("DecHand")
        old_batch = make_batch(store, "Old", "2026-11-15")
        dec_batch = make_batch(store, "Dec", "2026-12-05")
        send_back(store, old_batch, old_labeler["id"], "2026-12-10")
        send_back(store, dec_batch, dec_labeler["id"], "2026-12-12")
        status, page = day.get("/month?start=2026-12-01&end=2026-12-31")
        self.assertEqual(status, 200)
        self.assertIn("Send-backs:\n            1 sent", page)
        self.assertNotIn("OldHand", page)


if __name__ == "__main__":
    unittest.main()
