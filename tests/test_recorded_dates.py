"""Recorded (business) dates entered by the lead, and Q-D citation.

Quarter run stop 1: story dates could not be entered, so Jan/Feb/Mar
reports were empty. Stop 2: reassignment under instruction v2 still
cited v1, and imported answers cited no version after first attach.
"""

import unittest

from labelward import exporters
from labelward.importers import parse_csv
from labelward.store import Store, StoreError

LABELS = ["positive", "negative", "neutral"]


def make_batch(
    store: Store,
    name: str,
    recorded_date: str | None = None,
    rows: tuple[str, ...] = ("1,a", "2,b"),
) -> int:
    result = parse_csv("id,text\n" + "\n".join(rows) + "\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id: int | None
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result, recorded_date=recorded_date
    )
    if batch_id is None:
        raise AssertionError("clean import created no batch")
    return batch_id


class RecordedDatesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")

    def test_batch_recorded_date_decides_month_belonging(self) -> None:
        make_batch(self.store, "Q-B", recorded_date="2027-01-31")
        jan = self.store.month("2027-01-01", "2027-01-31")
        feb = self.store.month("2027-02-01", "2027-02-28")
        self.assertEqual([b["name"] for b in jan["batches"]], ["Q-B"])
        self.assertEqual(jan["totals"]["imported"], 2)
        self.assertEqual(feb["batches"], [])
        self.assertEqual(feb["totals"]["imported"], 0)

    def test_invalid_recorded_date_refused_nothing_imported(self) -> None:
        with self.assertRaises(StoreError):
            make_batch(self.store, "Bad", recorded_date="31/01/2027")
        self.assertEqual(self.store.list_batches(), [])

    def test_join_leave_activation_dates_recorded(self) -> None:
        layla, _ = self.store.add_labeler("Layla", joined_date="2027-02-03")
        self.assertEqual(layla["joined_date"], "2027-02-03")
        omar, _ = self.store.add_labeler("Omar", joined_date="2027-01-05")
        left = self.store.mark_labeler_left(
            omar["id"], "left the team", "lead", left_date="2027-02-10"
        )
        self.assertEqual(left["left_date"], "2027-02-10")
        iset = self.store.create_instruction_set("sentiment", LABELS, "v1 text", "lead")
        v2 = self.store.add_instruction_version(
            iset["id"], "v2 text", "clearer", "lead"
        )
        active = self.store.activate_instruction_version(
            v2["id"], "lead", activated_date="2027-02-11"
        )
        self.assertEqual(active["activated_date"], "2027-02-11")

    def test_reassignment_cites_in_force_version_and_report_names_both(self) -> None:
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        layla, _ = self.store.add_labeler("Layla")
        iset = self.store.create_instruction_set("sentiment", LABELS, "v1 text", "lead")
        v1 = iset["versions"][0] if "versions" in iset else None
        if v1 is None:
            v1 = self.store.list_instruction_sets()[0]["versions"][0]
        batch_id = make_batch(self.store, "Q-D", recorded_date="2027-02-01")
        self.store.attach_instructions(batch_id, v1["id"], "lead")
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 2)
        v2 = self.store.add_instruction_version(
            iset["id"], "v2 text", "clearer", "lead"
        )
        self.store.activate_instruction_version(
            v2["id"], "lead", activated_date="2027-02-11"
        )
        omar_assignments = [
            a
            for a in self.store.assignments_for_labeler(omar["id"])
            if a["batch_id"] == batch_id
        ]
        for a in omar_assignments:
            self.store.reassign_assignment(a["id"], layla["id"], "lead")
        layla_versions = {
            a["instruction_version_id"]
            for a in self.store.assignments_for_labeler(layla["id"])
        }
        self.assertEqual(layla_versions, {v2["id"]})
        instructions = self.store.batch_instructions(self.store.get_batch(batch_id))
        cited = {v["version_no"] for v in instructions["assignment_versions"]}
        self.assertEqual(cited, {1, 2})

    def test_first_attach_cites_imported_answers(self) -> None:
        result = parse_csv("id,text,label,annotator\n1,a,positive,Sara\n", LABELS)
        batch_id, _ = self.store.create_batch_from_import(
            "Q-A", "classification", LABELS, "csv", result, recorded_date="2027-01-10"
        )
        self.store.create_instruction_set("sentiment", LABELS, "v1 text", "lead")
        v1 = self.store.list_instruction_sets()[0]["versions"][0]
        self.store.attach_instructions(batch_id, v1["id"], "lead")
        patterns = self.store.error_patterns(batch_ids=[batch_id])
        self.assertNotIn("no instructions recorded", str(patterns))
        sara = self.store.list_labelers()[0]
        versions = {
            a["instruction_version_id"]
            for a in self.store.assignments_for_labeler(sara["id"])
        }
        self.assertEqual(versions, {v1["id"]})

    def test_delivery_training_correction_dates(self) -> None:
        sara, _ = self.store.add_labeler("Sara")
        omar, _ = self.store.add_labeler("Omar")
        batch_id = make_batch(
            self.store, "Q-A", recorded_date="2027-01-10", rows=("1,a",)
        )
        self.store.assign_batch(batch_id, [sara["id"], omar["id"]], 1)
        for labeler, label in ((sara, "positive"), (omar, "negative")):
            a = self.store.assignments_for_labeler(labeler["id"])[0]
            self.store.submit(a["id"], [{"label": label, "bbox": None, "coord": None}])
        item = self.store.list_items(batch_id)[0]
        self.store.adjudicate(
            item["id"],
            [{"label": "positive", "bbox": None, "coord": None}],
            "lead call",
            "lead",
        )
        delivery = exporters.make_delivery(
            self.store, batch_id, "csv", created_by="lead", recorded_date="2027-02-02"
        )
        versions = self.store.list_delivery_versions(batch_id)
        self.assertEqual(versions[-1]["recorded_date"], "2027-02-02")
        self.assertEqual(delivery["recorded_date"], "2027-02-02")
        session = self.store.create_training_session(
            omar["id"],
            "March training",
            "return",
            60,
            "lead",
            recorded_date="2027-03-20",
        )
        self.assertEqual(session["recorded_date"], "2027-03-20")
        march = self.store.month("2027-03-01", "2027-03-31")
        self.assertEqual(
            [s["name"] for s in march["training_sessions"]], ["March training"]
        )
        correction = exporters.correct_final(
            self.store,
            item["id"],
            [{"label": "negative", "bbox": None, "coord": None}],
            "new fact",
            "reason",
            "lead",
            recorded_date="2027-03-25",
        )
        self.assertEqual(correction["recorded_date"], "2027-03-25")


if __name__ == "__main__":
    unittest.main()
