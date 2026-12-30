"""wd2033 (queue job 2, sheet5834b items 1-6): money/final presses
are one transaction across two connections on one file.

Each test lets connection A's check pass, then connection B slips
the delivery (or, for delete_year, a new batch in the year) in
before A's write. Hand expectation for every press: either B is
refused as busy because A already holds the write lock, or B wins
and A's stale press must not change the delivered/final record.
Before the fix B wins and A still writes, so every test fails.
"""

from __future__ import annotations

import contextlib
import os
import tempfile
import unittest
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from labelward import exporters
from labelward.importers import parse_csv
from labelward.store import Store

if TYPE_CHECKING:
    from labelward.store_common import Annotation

LABELS = ["up", "down"]


def ann(label: str) -> list[Annotation]:
    return [{"label": label, "bbox": None, "coord": None}]


class Race:
    """Patch one check on A; after it passes, try B's move once."""

    def __init__(self, a: Store, check: str, move: Callable[[], None]) -> None:
        self.a = a
        self.check = check
        self.move = move
        self.done = False
        self.b_won = False
        self.error = ""
        self.original = getattr(a, check)

    def __enter__(self) -> Race:
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            result = self.original(*args, **kwargs)
            if not self.done:
                self.done = True
                try:
                    self.move()
                except Exception as exc:
                    self.b_won = False
                    self.error = str(exc)
                else:
                    self.b_won = True
            return result

        setattr(self.a, self.check, wrapper)
        return self

    def __exit__(self, *exc: object) -> None:
        setattr(self.a, self.check, self.original)


class AtomicMoneyFinalPressesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        path = os.path.join(self.tmp.name, "race.sqlite3")
        self.a = Store(path)
        self.b = Store(path)
        self.b.db.execute("PRAGMA busy_timeout = 0")
        self.ana, _ = self.a.add_labeler("AnaWd2033")
        self.omar, _ = self.a.add_labeler("OmarWd2033")

    def tearDown(self) -> None:
        self.a.close()
        self.b.close()
        self.tmp.cleanup()

    def make_batch(
        self, store: Store, name: str, recorded: str | None = None, count: int = 1
    ) -> int:
        rows = "".join(f"{name}{i},task {name} {i}\n" for i in range(1, count + 1))
        result = parse_csv(f"id,text\n{rows}", LABELS)
        assert not result["errors"], result["errors"]
        batch_id, _ = store.create_batch_from_import(
            name,
            "classification",
            LABELS,
            "csv",
            result,
            recorded_date=recorded,
            project_answer="none",
            project_actor="LeadWd2033",
        )
        assert isinstance(batch_id, int)
        return batch_id

    def agreed_batch(self, name: str = "BatchWd2033") -> tuple[int, int, int]:
        """Batch, item, Ana's assignment; Ana+Omar both said 'up'."""
        batch_id = self.make_batch(self.a, name)
        item_id = self.a.list_items(batch_id)[0]["id"]
        self.a.assign_batch(batch_id, [self.ana["id"], self.omar["id"]], 1)
        ana_assignment = 0
        for labeler in (self.ana, self.omar):
            for assignment in self.a.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == batch_id:
                    self.a.submit(assignment["id"], ann("up"))
                    if labeler is self.ana:
                        ana_assignment = assignment["id"]
        return batch_id, item_id, ana_assignment

    def deliver_b(self, batch_id: int) -> Callable[[], None]:
        def move() -> None:
            exporters.make_delivery(self.b, batch_id, "csv", created_by="LeadWd2033")

        return move

    def assert_race_real(self, race: Race) -> None:
        self.assertTrue(race.done)
        if not race.b_won:
            self.assertTrue(
                "busy" in race.error.lower() or "lock" in race.error.lower(),
                f"B move failed for a non-lock reason: {race.error}",
            )

    def final_and_deliver_b(self, batch_id: int, item_id: int) -> Callable[[], None]:
        def move() -> None:
            self.b.adjudicate(
                item_id,
                ann("up"),
                "checked",
                "LeadWd2033",
            )
            exporters.make_delivery(self.b, batch_id, "csv", created_by="LeadWd2033")

        return move

    def test_delete_batch_never_deletes_delivered_batch(self) -> None:
        batch_id, _item, _assignment = self.agreed_batch()
        with (
            Race(self.a, "_refuse_delivered_batch", self.deliver_b(batch_id)) as race,
            contextlib.suppress(Exception),
        ):
            self.a.delete_batch(batch_id, "BatchWd2033")
        self.assert_race_real(race)
        if race.b_won:
            self.assertIsNotNone(self.a.get_batch(batch_id))
            deliveries = self.a.db.execute(
                "SELECT COUNT(*) FROM deliveries WHERE batch_id = ?",
                (batch_id,),
            ).fetchone()[0]
            self.assertGreater(deliveries, 0)

    def test_delete_year_never_deletes_unarchived_batch(self) -> None:
        self.a.set_fiscal_start_month(4, "LeadWd2033")
        old = self.make_batch(self.a, "OldWd2033", recorded="2027-04-10")
        self.a.db.execute(
            "INSERT INTO archives (period, period_start, period_end, "
            "version_no, path, manifest_sha256, retention_until, "
            "created_by, created_at, verified_at) VALUES "
            "('2027-04', '2027-04-01', '2028-03-31', 1, 'seed', 'seed', "
            "'2030-04-01', 'LeadWd2033', '2028-04-10', '2028-04-11')"
        )
        self.a.db.commit()
        late: list[int] = []

        def move() -> None:
            late.append(self.make_batch(self.b, "LateWd2033", recorded="2027-05-10"))

        with Race(self.a, "list_archives", move) as race:
            self.a.delete_year(
                "2027-04",
                typed_period="2027-04",
                reason="retention passed",
                actor="LeadWd2033",
                today="2030-04-02",
            )
        self.assert_race_real(race)
        self.assertIsNone(self.a.get_batch(old))
        self.assert_race_real(race)
        if race.b_won:
            self.assertIsNotNone(self.a.get_batch(late[0]))

    def test_submit_never_replaces_delivered_final_quietly(self) -> None:
        batch_id, item_id, assignment_id = self.agreed_batch()
        with (
            Race(
                self.a,
                "_refuse_quiet_final_change",
                self.final_and_deliver_b(batch_id, item_id),
            ) as race,
            contextlib.suppress(Exception),
        ):
            self.a.submit(assignment_id, ann("down"))
        self.assert_race_real(race)
        if race.b_won:
            row = self.a.db.execute(
                "SELECT label FROM submissions WHERE assignment_id = ?",
                (assignment_id,),
            ).fetchone()
            self.assertEqual(row["label"], "up")

    def test_withdraw_never_withdraws_delivered_final_quietly(self) -> None:
        batch_id, item_id, assignment_id = self.agreed_batch()
        with (
            Race(
                self.a,
                "_refuse_quiet_final_change",
                self.final_and_deliver_b(batch_id, item_id),
            ) as race,
            contextlib.suppress(Exception),
        ):
            self.a.withdraw_label(assignment_id, actor="LeadWd2033")
        self.assert_race_real(race)
        if race.b_won:
            row = self.a.db.execute(
                "SELECT status FROM submissions WHERE assignment_id = ?",
                (assignment_id,),
            ).fetchone()
            self.assertEqual(row["status"], "active")

    def test_reassign_never_moves_delivered_final_quietly(self) -> None:
        batch_id = self.make_batch(self.a, "BatchWd2033")
        item_id = self.a.list_items(batch_id)[0]["id"]
        pia, _ = self.a.add_labeler("PiaWd2033")
        self.a.assign_batch(batch_id, [self.ana["id"], self.omar["id"]], 1)
        ana_assignment = next(
            x["id"]
            for x in self.a.assignments_for_labeler(self.ana["id"])
            if x["batch_id"] == batch_id
        )
        omar_assignment = next(
            x["id"]
            for x in self.a.assignments_for_labeler(self.omar["id"])
            if x["batch_id"] == batch_id
        )
        self.a.submit(omar_assignment, ann("up"))
        with (
            Race(
                self.a,
                "_refuse_quiet_final_change",
                self.final_and_deliver_b(batch_id, item_id),
            ) as race,
            contextlib.suppress(Exception),
        ):
            self.a.reassign_assignment(ana_assignment, pia["id"], actor="LeadWd2033")
        self.assert_race_real(race)
        if race.b_won:
            row = self.a.db.execute(
                "SELECT labeler_id FROM assignments WHERE id = ?",
                (ana_assignment,),
            ).fetchone()
            self.assertEqual(row["labeler_id"], self.ana["id"])

    def test_exclude_never_excludes_delivered_task_quietly(self) -> None:
        batch_id, item_id, _assignment = self.agreed_batch()
        with (
            Race(
                self.a,
                "_delivered_in_current_version",
                self.final_and_deliver_b(batch_id, item_id),
            ) as race,
            contextlib.suppress(Exception),
        ):
            self.a.exclude_item(item_id, "bad task", "LeadWd2033")
        self.assert_race_real(race)
        if race.b_won:
            row = self.a.db.execute(
                "SELECT COUNT(*) FROM exclusions WHERE item_id = ?",
                (item_id,),
            ).fetchone()[0]
            self.assertEqual(row, 0)

    def test_unexclude_never_undoes_frozen_exclusion_quietly(self) -> None:
        # Two tasks: one excluded, one agreed, so B can deliver.
        batch_id = self.make_batch(self.a, "BatchWd2033", count=2)
        items = self.a.list_items(batch_id)
        item_id = items[0]["id"]
        self.a.assign_batch(batch_id, [self.ana["id"], self.omar["id"]], 2)
        for labeler in (self.ana, self.omar):
            for assignment in self.a.assignments_for_labeler(labeler["id"]):
                if assignment["batch_id"] == batch_id:
                    self.a.submit(assignment["id"], ann("up"))
        self.a.exclude_item(item_id, "bad task", "LeadWd2033")
        with (
            Race(self.a, "_has_deliveries", self.deliver_b(batch_id)) as race,
            contextlib.suppress(Exception),
        ):
            self.a.unexclude_item(item_id, actor="LeadWd2033")
        self.assert_race_real(race)
        if race.b_won:
            row = self.a.db.execute(
                "SELECT COUNT(*) FROM exclusions WHERE item_id = ?",
                (item_id,),
            ).fetchone()[0]
            self.assertEqual(row, 1)

    def test_swap_names_never_rewrites_delivered_names_quietly(self) -> None:
        batch_id, _item, _assignment = self.agreed_batch()
        with (
            Race(self.a, "_refuse_labeler_delivered", self.deliver_b(batch_id)) as race,
            contextlib.suppress(Exception),
        ):
            self.a.swap_labeler_names(
                self.ana["id"], self.omar["id"], actor="LeadWd2033"
            )
        self.assert_race_real(race)
        if race.b_won:
            ana = self.a.get_labeler(self.ana["id"])
            assert ana is not None
            self.assertEqual(ana["name"], "AnaWd2033")

    def _pia_batch(self) -> int:
        pia, _ = self.a.add_labeler("PiaWd2033")
        batch_id = self.make_batch(self.a, "PiaBatchWd2033")
        self.a.assign_batch(batch_id, [pia["id"]], 0)
        assignment = next(
            x["id"]
            for x in self.a.assignments_for_labeler(pia["id"])
            if x["batch_id"] == batch_id
        )
        self.a.submit(assignment, ann("down"))
        return int(pia["id"])

    def test_merge_labelers_never_moves_delivered_work_quietly(self) -> None:
        batch_id, _item, _assignment = self.agreed_batch()
        pia_id = self._pia_batch()
        with (
            Race(self.a, "_refuse_labeler_delivered", self.deliver_b(batch_id)) as race,
            contextlib.suppress(Exception),
        ):
            self.a.merge_labelers(pia_id, self.omar["id"], actor="LeadWd2033")
        self.assert_race_real(race)
        if race.b_won:
            row = self.a.db.execute(
                "SELECT COUNT(*) FROM assignments WHERE labeler_id = ?",
                (self.omar["id"],),
            ).fetchone()[0]
            self.assertGreater(row, 0)

    def test_undo_merge_never_moves_delivered_work_quietly(self) -> None:
        batch_id, _item, _assignment = self.agreed_batch()
        pia_id = self._pia_batch()
        merge_id = self.a.merge_labelers(pia_id, self.omar["id"], actor="LeadWd2033")
        with (
            Race(self.a, "_refuse_labeler_delivered", self.deliver_b(batch_id)) as race,
            contextlib.suppress(Exception),
        ):
            self.a.undo_merge_labelers(merge_id, actor="LeadWd2033")
        self.assert_race_real(race)
        if race.b_won:
            row = self.a.db.execute(
                "SELECT undone_at FROM labeler_merges WHERE id = ?",
                (merge_id,),
            ).fetchone()
            self.assertIsNone(row["undone_at"])


if __name__ == "__main__":
    unittest.main()
