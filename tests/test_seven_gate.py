"""Seven recurring errors gate: restore stale -wal, truncated list says so."""

import pathlib
import sqlite3
import tempfile
import unittest

from labelward.importers import parse_csv
from labelward.store import Store
from tests.http_helper import HttpDay

LABELS = ["oak", "pine"]


def seed_batch(
    store: Store, name: str = "gate batch", content_hash: str = "gate-hash"
) -> int:
    result = parse_csv("id,text\ns1,alpha\ns2,beta\n", LABELS)
    batch_id: int | None
    batch_id, _ = store.create_batch_from_import(
        name, "classification", LABELS, "csv", result, content_hash=content_hash
    )
    if batch_id is None:
        raise AssertionError("clean import did not create a batch")
    return batch_id


class RestoreStaleWalTest(unittest.TestCase):
    def test_restore_over_wal_target_does_not_replay_stale_wal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            live = Store(str(root / "live.sqlite3"))
            try:
                seed_batch(live)
                manifest = live.create_backup(str(root / "backups"), created_by="Lead")
                target = root / "target.sqlite3"
                # Target is a WAL-mode database whose -wal still holds
                # pages (program still open elsewhere, or a crash left it).
                conn = sqlite3.connect(str(target))
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("CREATE TABLE stale_marker (v TEXT)")
                conn.execute("INSERT INTO stale_marker VALUES ('stale')")
                conn.commit()
                conn.execute("INSERT INTO stale_marker VALUES ('wal-only')")
                conn.commit()
                self.assertTrue((root / "target.sqlite3-wal").exists())
                live.restore_backup(
                    manifest["backup_path"],
                    str(target),
                    confirm_overwrite=True,
                    actor="Lead",
                )
                conn.close()
                self.assertFalse(
                    (root / "target.sqlite3-wal").exists(),
                    "stale -wal survived the restore and would replay "
                    "over the restored copy",
                )
                check = sqlite3.connect(str(target))
                try:
                    tables = {
                        row[0]
                        for row in check.execute(
                            "SELECT name FROM sqlite_master WHERE type='table'"
                        )
                    }
                    self.assertIn("batches", tables)
                    self.assertNotIn("stale_marker", tables)
                    names = [
                        row[0] for row in check.execute("SELECT name FROM batches")
                    ]
                    self.assertEqual(names, ["gate batch"])
                finally:
                    check.close()
            finally:
                live.close()


class TruncatedEventsListTest(unittest.TestCase):
    def test_recent_events_heading_states_how_many_of_how_many(self) -> None:
        day = HttpDay()
        try:
            batch_id = seed_batch(day.store, "events batch", "events-hash")
            for i in range(35):
                day.store.db.execute(
                    "INSERT INTO events (batch_id, item_id, kind, actor, "
                    "detail, created_at) VALUES (?, NULL, 'probe', 'Lead', "
                    "?, '2026-12-29T00:00:00Z')",
                    (batch_id, f"event-{i}"),
                )
            day.store.db.commit()
            total = day.store.db.execute(
                "SELECT COUNT(*) FROM events WHERE batch_id = ?", (batch_id,)
            ).fetchone()[0]
            status, page = day.get(f"/batch/{batch_id}")
            self.assertEqual(status, 200)
            self.assertIn(f"latest 30 of {total}", page)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
