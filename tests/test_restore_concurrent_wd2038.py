"""Concurrent restore: a target being written is refused by name,
and two restores at once keep distinct undo snapshots."""

import os
import pathlib
import sqlite3
import tempfile
import threading
import unittest
from unittest import mock

from labelward.store import Store
from labelward.store_common import StoreError


def markers(path: pathlib.Path) -> list[str]:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        rows = conn.execute("SELECT name FROM labelers ORDER BY name")
        return [row[0] for row in rows]
    finally:
        conn.close()


class RestoreConcurrentTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.live = Store(str(self.root / "live.sqlite3"))
        self.backups: dict[str, str] = {}
        for tag, name in (("A", "Alpha"), ("B", "Beta")):
            src = Store(str(self.root / f"src{tag}.sqlite3"))
            src.add_labeler(name)
            self.backups[tag] = src.create_backup(str(self.root / f"backups{tag}"))[
                "backup_path"
            ]
            src.close()

    def tearDown(self) -> None:
        self.live.close()
        self.tmp.cleanup()

    def make_target(self, name: str) -> pathlib.Path:
        target = self.root / name
        store = Store(str(target))
        store.add_labeler("OldTarget")
        store.close()
        return target

    def test_restore_over_target_being_written_refused(self) -> None:
        for journal in ("DELETE", "WAL"):
            with self.subTest(journal=journal):
                target = self.make_target(f"target-{journal}.sqlite3")
                writer = sqlite3.connect(str(target))
                writer.execute(f"PRAGMA journal_mode={journal}")
                writer.execute("BEGIN IMMEDIATE")
                writer.execute(
                    "INSERT INTO labelers(name, created_at) "
                    "VALUES ('WriterRow', '2026-12-30T00:00:00')"
                )
                try:
                    with self.assertRaises(StoreError) as caught:
                        self.live.restore_backup(
                            self.backups["A"], str(target), confirm_overwrite=True
                        )
                    self.assertIn("being written", str(caught.exception))
                finally:
                    writer.commit()
                    writer.close()
                # Nothing was replaced: the writer's row and the old
                # target both survive, the backup was not applied.
                self.assertEqual(markers(target), ["OldTarget", "WriterRow"])

    def test_two_restores_at_once_keep_distinct_snapshots(self) -> None:
        for round_no in range(2):
            target = self.make_target(f"race-{round_no}.sqlite3")
            results: dict[str, dict[str, object]] = {}
            errors: dict[str, Exception] = {}
            barrier = threading.Barrier(2)

            def run(
                tag: str,
                round_no: int = round_no,
                barrier: threading.Barrier = barrier,
                results: dict[str, dict[str, object]] = results,
                errors: dict[str, Exception] = errors,
                target: pathlib.Path = target,
            ) -> None:
                store = Store(str(self.root / f"live-{round_no}-{tag}.sqlite3"))
                try:
                    barrier.wait(timeout=60)
                    results[tag] = dict(
                        store.restore_backup(
                            self.backups[tag],
                            str(target),
                            confirm_overwrite=True,
                            actor=tag,
                        )
                    )
                except Exception as exc:  # noqa: BLE001 - reported below
                    errors[tag] = exc  # noqa: B023 - exc is the except binding
                finally:
                    store.close()

            threads = [threading.Thread(target=run, args=(tag,)) for tag in ("A", "B")]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=120)
            # One restore may win and the other be refused by name
            # while the target is being written; neither may lose
            # the old target or leave a partial copy.
            self.assertTrue(results, errors)
            for exc in errors.values():
                self.assertIsInstance(exc, StoreError)
                self.assertIn("being written", str(exc))
            snapshots = [
                str(result["pre_restore_snapshot"]) for result in results.values()
            ]
            self.assertEqual(len(set(snapshots)), len(snapshots), snapshots)
            snapshot_markers = [markers(pathlib.Path(snap)) for snap in snapshots]
            self.assertIn(["OldTarget"], snapshot_markers)
            self.assertIn(markers(target), (["Alpha"], ["Beta"]))

    def test_two_restores_to_new_target_one_refused_by_name(self) -> None:
        # Target does not exist yet and overwrite is not confirmed:
        # exactly one restore may land, the other must be refused by
        # name instead of silently overwriting the winner.
        target = self.root / "new-target.sqlite3"
        results: dict[str, dict[str, object]] = {}
        errors: dict[str, Exception] = {}
        barrier = threading.Barrier(2)

        def run(tag: str) -> None:
            store = Store(str(self.root / f"live-new-{tag}.sqlite3"))
            try:
                barrier.wait(timeout=60)
                results[tag] = dict(
                    store.restore_backup(self.backups[tag], str(target), actor=tag)
                )
            except Exception as exc:  # noqa: BLE001 - reported below
                errors[tag] = exc
            finally:
                store.close()

        threads = [threading.Thread(target=run, args=(tag,)) for tag in ("A", "B")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=120)
        self.assertEqual(len(results), 1, (results, errors))
        self.assertEqual(len(errors), 1, (results, errors))
        ((loser_tag, loser_error),) = errors.items()
        self.assertIsInstance(loser_error, StoreError)
        self.assertTrue(
            "another restore" in str(loser_error)
            or "already exists" in str(loser_error),
            loser_error,
        )
        winner_tag = next(iter(results))
        self.assertNotEqual(winner_tag, loser_tag)
        self.assertIsNone(results[winner_tag]["pre_restore_snapshot"])
        self.assertEqual(markers(target), ["Alpha"] if winner_tag == "A" else ["Beta"])
        # No claim or placeholder is left behind.
        self.assertFalse(pathlib.Path(str(target) + ".restore-claim").exists())

    def test_existing_restore_claim_refused_and_kept(self) -> None:
        target = self.root / "claimed.sqlite3"
        claim = pathlib.Path(str(target) + ".restore-claim")
        claim.write_text("held by another restore\n", encoding="utf-8")
        with self.assertRaises(StoreError) as caught:
            self.live.restore_backup(self.backups["A"], str(target))
        self.assertIn("another restore", str(caught.exception))
        self.assertFalse(target.exists())
        # A refused restore must not remove someone else's claim.
        self.assertEqual(claim.read_text(encoding="utf-8"), "held by another restore\n")

    def test_snapshot_reservation_oserror_is_named_store_error(self) -> None:
        target = self.make_target("snapshot-denied.sqlite3")
        real_open = os.open

        def denying_open(path: str, flags: int, mode: int = 0o777) -> int:
            if ".pre-restore-" in str(path):
                raise PermissionError("snapshot directory denied by test")
            return real_open(path, flags, mode)

        with (
            mock.patch.object(os, "open", denying_open),
            self.assertRaises(StoreError) as caught,
        ):
            self.live.restore_backup(
                self.backups["A"], str(target), confirm_overwrite=True
            )
        self.assertIn("snapshot", str(caught.exception))
        self.assertEqual(markers(target), ["OldTarget"])
        self.assertFalse(pathlib.Path(str(target) + ".restore-claim").exists())


if __name__ == "__main__":
    unittest.main()
