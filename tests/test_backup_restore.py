import hashlib
import json
import pathlib
import sqlite3
import tempfile
import unittest

from labelward.importers import parse_label_studio
from labelward.store import Store, StoreError
from tests.http_helper import HttpDay

FIXTURES = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
LABELS = ["positive", "negative", "neutral"]


def seed(store: Store) -> tuple[int, int]:
    content = (FIXTURES / "clean/label-studio-export.json").read_text(encoding="utf-8")
    result = parse_label_studio(
        content,
        LABELS,
        annotator_map={"11": "Sara", "12": "Omar"},
        date_field="received_date",
    )
    batch_id: int | None
    batch_id, _ = store.create_batch_from_import(
        "Support messages",
        "classification",
        LABELS,
        "label_studio",
        result,
        content_hash="seed-hash",
    )
    if batch_id is None:
        raise AssertionError("seed import created no batch")
    item = store.list_items(batch_id)[4]
    store.adjudicate(
        item["id"],
        [{"label": "negative", "bbox": None, "coord": None}],
        "A week with no reply is a complaint.",
        "Layla",
    )
    delivery_id = store.record_delivery(
        batch_id, "csv", "support-final.csv", b"hello\n", 12, [], created_by="Layla"
    )
    return batch_id, delivery_id


class BackupRestoreTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.db_path = self.root / "live.sqlite3"
        self.store = Store(str(self.db_path))
        self.batch_id, self.delivery_id = seed(self.store)

    def tearDown(self) -> None:
        self.store.close()
        self.tmp.cleanup()

    def test_backup_manifest_counts_hashes_and_restore_drill(self) -> None:
        manifest = self.store.create_backup(
            str(self.root / "backups"), created_by="Layla"
        )
        backup = pathlib.Path(manifest["backup_path"])
        manifest_path = pathlib.Path(manifest["manifest_path"])
        self.assertTrue(backup.exists())
        self.assertTrue(manifest_path.exists())
        on_disk = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(on_disk["schema_version"], Store.SCHEMA_VERSION)
        self.assertEqual(
            on_disk["sha256"], hashlib.sha256(backup.read_bytes()).hexdigest()
        )
        self.assertEqual(on_disk["size_bytes"], backup.stat().st_size)
        # Expected counts from the clean fixture: 12 tasks, Sara + Omar,
        # one adjudication above, one recorded delivery.
        self.assertEqual(on_disk["counts"]["batches"], 1)
        self.assertEqual(on_disk["counts"]["items"], 12)
        self.assertEqual(on_disk["counts"]["labelers"], 2)
        self.assertEqual(on_disk["counts"]["adjudications"], 1)
        self.assertEqual(on_disk["counts"]["deliveries"], 1)
        self.assertEqual(
            on_disk["deliveries"][0]["sha256"], hashlib.sha256(b"hello\n").hexdigest()
        )
        self.assertIn("image files", on_disk["not_included"])

        verified = self.store.verify_backup(str(backup))
        self.assertTrue(verified["ok"], verified["errors"])
        self.assertEqual(verified["counts"]["items"], 12)

        restored_path = self.root / "restored.sqlite3"
        result = self.store.restore_backup(
            str(backup), str(restored_path), actor="Layla"
        )
        self.assertEqual(result["counts"]["items"], 12)
        restored = Store(str(restored_path))
        try:
            self.assertEqual(len(restored.list_batches()), 1)
            delivery = restored.get_delivery(self.delivery_id)
            assert delivery is not None
            self.assertEqual(delivery["content"], b"hello\n")
            self.assertEqual(delivery["sha256"], hashlib.sha256(b"hello\n").hexdigest())
        finally:
            restored.close()

    def test_truncated_and_hash_mismatch_refused(self) -> None:
        manifest = self.store.create_backup(str(self.root / "backups"))
        backup = pathlib.Path(manifest["backup_path"])
        truncated = self.root / "truncated.sqlite3"
        data = backup.read_bytes()
        truncated.write_bytes(data[: len(data) // 2])
        result = self.store.verify_backup(str(truncated))
        self.assertFalse(result["ok"])
        self.assertTrue(result["errors"])
        with self.assertRaises(StoreError):
            self.store.restore_backup(str(truncated), str(self.root / "nope.sqlite3"))

        manifest_path = pathlib.Path(manifest["manifest_path"])
        tampered = json.loads(manifest_path.read_text(encoding="utf-8"))
        tampered["sha256"] = "0" * 64
        manifest_path.write_text(json.dumps(tampered), encoding="utf-8")
        result = self.store.verify_backup(str(backup))
        self.assertFalse(result["ok"])
        self.assertIn("hash", " ".join(result["errors"]).lower())

    def test_edited_manifest_incomplete_refused(self) -> None:
        manifest = self.store.create_backup(str(self.root / "backups"))
        backup = pathlib.Path(manifest["backup_path"])
        mp = pathlib.Path(manifest["manifest_path"])
        edited = json.loads(mp.read_text(encoding="utf-8"))
        edited["counts"] = {}
        edited["deliveries"] = [{"id": 999999, "sha256": "0" * 64}]
        edited["schema_version"] = 99
        mp.write_text(json.dumps(edited), encoding="utf-8")
        result = self.store.verify_backup(str(backup))
        self.assertFalse(result["ok"])
        joined = " ".join(result["errors"]).lower()
        self.assertIn("manifest", joined)

    def test_newer_schema_refused_by_verify_and_open(self) -> None:
        manifest = self.store.create_backup(str(self.root / "backups"))
        backup = pathlib.Path(manifest["backup_path"])
        conn = sqlite3.connect(backup)
        conn.execute(f"PRAGMA user_version = {Store.SCHEMA_VERSION + 1}")
        conn.commit()
        conn.close()
        result = self.store.verify_backup(str(backup))
        self.assertFalse(result["ok"])
        self.assertIn("newer", " ".join(result["errors"]).lower())
        with self.assertRaises(StoreError) as caught:
            Store(str(backup))
        self.assertIn("newer", str(caught.exception).lower())

    def test_restore_over_live_refused_and_existing_target_snapshot(self) -> None:
        manifest = self.store.create_backup(str(self.root / "backups"))
        with self.assertRaises(StoreError) as caught:
            self.store.restore_backup(
                manifest["backup_path"], str(self.db_path), confirm_overwrite=True
            )
        self.assertIn("running", str(caught.exception).lower())
        self.assertEqual(len(self.store.list_batches()), 1)

        target = self.root / "existing.sqlite3"
        other = Store(str(target))
        other.add_labeler("Someone Else")
        other.close()
        with self.assertRaises(StoreError):
            self.store.restore_backup(manifest["backup_path"], str(target))
        result = self.store.restore_backup(
            manifest["backup_path"], str(target), confirm_overwrite=True
        )
        snapshot_value = result["pre_restore_snapshot"]
        assert snapshot_value is not None
        snapshot = pathlib.Path(snapshot_value)
        self.assertTrue(snapshot.exists())
        # Undo: restoring the snapshot brings the old target back.
        self.store.restore_backup(str(snapshot), str(target), confirm_overwrite=True)
        back = Store(str(target))
        try:
            self.assertEqual(
                [entry["name"] for entry in back.list_labelers()], ["Someone Else"]
            )
            self.assertEqual(back.list_batches(), [])
        finally:
            back.close()


class BackupVerifyHardeningTest(unittest.TestCase):
    """Backup manifest guards: an empty, null, or
    non-object manifest must be refused by name (never skipped,
    never a crash), and ?/# in the backup filename must read the
    named file and create nothing beside it."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.store = Store(str(self.root / "live.sqlite3"))
        seed(self.store)
        manifest = self.store.create_backup(str(self.root / "backups"))
        self.backup = pathlib.Path(manifest["backup_path"])
        self.manifest_path = pathlib.Path(manifest["manifest_path"])
        self.good = json.loads(self.manifest_path.read_text(encoding="utf-8"))

    def tearDown(self) -> None:
        self.store.close()
        self.tmp.cleanup()

    def write_manifest(self, value: object) -> None:
        self.manifest_path.write_text(json.dumps(value), encoding="utf-8")

    def test_empty_and_null_manifest_refused_by_name(self) -> None:
        values: tuple[object, ...] = ({}, None)
        for value in values:
            self.write_manifest(value)
            result = self.store.verify_backup(str(self.backup))
            self.assertFalse(result["ok"], value)
            self.assertIn("manifest", " ".join(result["errors"]).lower())
            with self.assertRaises(StoreError):
                self.store.restore_backup(
                    str(self.backup), str(self.root / "nope.sqlite3")
                )

    def test_non_object_manifest_refused_not_crash(self) -> None:
        for value in (["x"], "hello", 5, True):
            self.write_manifest(value)
            result = self.store.verify_backup(str(self.backup))
            self.assertFalse(result["ok"], value)
            self.assertIn("manifest", " ".join(result["errors"]).lower())

    def test_malformed_delivery_entries_refused_not_crash(self) -> None:
        for deliveries in (
            [{"id": [1], "sha256": "0" * 64}],
            [{"id": "1", "sha256": "0" * 64}],
            [{"id": True, "sha256": "0" * 64}],
            ["not-an-object"],
            [{"id": self.good["deliveries"][0]["id"], "sha256": 5}],
            # Duplicate id: wrong hash first, right hash second.
            [
                {"id": self.good["deliveries"][0]["id"], "sha256": "0" * 64},
                self.good["deliveries"][0],
            ],
        ):
            edited = dict(self.good, deliveries=deliveries)
            self.write_manifest(edited)
            result = self.store.verify_backup(str(self.backup))
            self.assertFalse(result["ok"], deliveries)
            self.assertTrue(result["errors"])

    def test_bool_and_float_counts_refused(self) -> None:
        for bad in (True, 12.0, "12"):
            counts = dict(self.good["counts"], items=bad)
            self.write_manifest(dict(self.good, counts=counts))
            result = self.store.verify_backup(str(self.backup))
            self.assertFalse(result["ok"], bad)
            self.assertIn("items", " ".join(result["errors"]))

    def test_text_delivery_content_refused_not_crash(self) -> None:
        conn = sqlite3.connect(self.backup)
        conn.execute("UPDATE deliveries SET content = 'tampered'")
        conn.commit()
        conn.close()
        # Manifest hash/size no longer match either; the point is a
        # named refusal, not a TypeError out of verify.
        result = self.store.verify_backup(str(self.backup))
        self.assertFalse(result["ok"])
        self.assertIn("delivery", " ".join(result["errors"]).lower())

    def test_unknown_extra_table_refused(self) -> None:
        conn = sqlite3.connect(self.backup)
        conn.execute("CREATE TABLE stray (x TEXT)")
        conn.commit()
        conn.close()
        # Refresh hash/size so only the stray table is wrong.
        edited = dict(
            self.good,
            sha256=hashlib.sha256(self.backup.read_bytes()).hexdigest(),
            size_bytes=self.backup.stat().st_size,
        )
        self.write_manifest(edited)
        result = self.store.verify_backup(str(self.backup))
        self.assertFalse(result["ok"])
        self.assertIn("stray", " ".join(result["errors"]))

    def test_question_hash_filename_verifies_and_creates_nothing(self) -> None:
        folder = self.root / "odd"
        folder.mkdir()
        odd = folder / "b?x#y.sqlite3"
        odd.write_bytes(self.backup.read_bytes())
        (folder / "b?x#y.manifest.json").write_text(
            json.dumps(self.good), encoding="utf-8"
        )
        before = sorted(p.name for p in folder.iterdir())
        result = self.store.verify_backup(str(odd))
        self.assertTrue(result["ok"], result["errors"])
        self.assertEqual(result["counts"]["items"], 12)
        self.assertEqual(sorted(p.name for p in folder.iterdir()), before)
        restored = self.root / "odd-restored.sqlite3"
        out = self.store.restore_backup(str(odd), str(restored))
        self.assertEqual(out["counts"]["items"], 12)
        self.assertEqual(sorted(p.name for p in folder.iterdir()), before)


class BackupScreenTest(unittest.TestCase):
    def test_backup_page_create_verify_restore_copy(self) -> None:
        day = HttpDay()
        try:
            seed(day.store)
            status, page = day.get("/backup")
            self.assertEqual(status, 200)
            self.assertIn("Create backup", page)
            with tempfile.TemporaryDirectory() as tmp:
                folder = str(pathlib.Path(tmp) / "backups")
                status, _, location = day.post_form(
                    "/backup",
                    {"folder": folder, "created_by": "Layla"},
                    referer="/backup",
                )
                self.assertEqual(status, 303)
                _, page = day.follow(location)
                self.assertIn("items 12", page)
                backups = list(pathlib.Path(folder).glob("*.sqlite3"))
                self.assertEqual(len(backups), 1)
                status, _, location = day.post_form(
                    "/backup/verify",
                    {"backup_path": str(backups[0])},
                    referer="/backup",
                )
                self.assertEqual(status, 303)
                _, page = day.follow(location)
                self.assertIn("verified", page.lower())
                target = str(pathlib.Path(tmp) / "restored.sqlite3")
                status, _, location = day.post_form(
                    "/backup/restore",
                    {
                        "backup_path": str(backups[0]),
                        "target_path": target,
                        "actor": "Layla",
                    },
                    referer="/backup",
                )
                self.assertEqual(status, 303)
                _, page = day.follow(location)
                self.assertIn("restored", page.lower())
                self.assertTrue(pathlib.Path(target).exists())
        finally:
            day.close()

    def test_restore_over_non_database_target_refused_by_name(self) -> None:
        # Sheet 5698 f: confirm_overwrite over an existing file that
        # is not a database returned HTTP 500. It must be a named
        # refusal and the target file must stay byte-for-byte.
        day = HttpDay()
        try:
            seed(day.store)
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                manifest = day.store.create_backup(str(root / "backups"))
                target = root / "wrong-file.sqlite3"
                target.write_text("not a database at all", encoding="utf-8")
                before = target.read_bytes()
                status, _, location = day.post_form(
                    "/backup/restore",
                    {
                        "backup_path": manifest["backup_path"],
                        "target_path": str(target),
                        "confirm_overwrite": "1",
                        "actor": "Layla",
                    },
                    referer="/backup",
                )
                self.assertNotEqual(status, 500)
                self.assertEqual(status, 303)
                _, page = day.follow(location)
                self.assertIn("not a readable", page.lower())
                self.assertIn("nothing was restored", page.lower())
                self.assertEqual(target.read_bytes(), before)
                self.assertEqual(
                    list(root.glob("wrong-file.sqlite3.pre-restore-*.sqlite3")), []
                )
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
