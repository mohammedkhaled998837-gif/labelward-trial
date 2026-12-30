"""Concurrent merge/backup/archive.

Example: opposite merges A->B and B->A at the same moment — exactly
one wins, the other is a named refusal, and no cycle
A.merged_into=B / B.merged_into=A is left behind. Concurrent backups
each keep a distinct verified pair; concurrent archives of one year
keep exactly one bundle/row and refuse the rest by name. No raw
sqlite3/OSError reaches the screen.
"""

import os
import tempfile
import threading
import unittest
from collections.abc import Callable, Mapping, Sequence
from typing import ClassVar, Literal, TypeVar

from labelward.store import Store, StoreError
from tests.test_project_archive import issue_year

T = TypeVar("T")

# One concurrent call's outcome: ("ok", value) or ("error", exception).
Result = tuple[Literal["ok"], T] | tuple[Literal["error"], BaseException]

# issue_year is annotated in its own module; this is its real
# one-argument shape (store, optional project answer defaulted).
_issue_year: Callable[[Store], None] = issue_year


def run_concurrent(calls: Sequence[Callable[[], T]]) -> list[Result[T]]:
    barrier = threading.Barrier(len(calls))
    results: list[Result[T] | None] = [None] * len(calls)

    def worker(index: int, call: Callable[[], T]) -> None:
        barrier.wait(timeout=30)
        try:
            results[index] = ("ok", call())
        except BaseException as exc:  # noqa: BLE001 - classified below
            results[index] = ("error", exc)

    threads = [
        threading.Thread(target=worker, args=(i, call)) for i, call in enumerate(calls)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    assert all(not t.is_alive() for t in threads), "worker hung"
    finished = [result for result in results if result is not None]
    assert len(finished) == len(calls), "worker produced no result"
    return finished


def split(
    results: Sequence[Result[T]],
) -> tuple[list[T], list[BaseException]]:
    ok: list[T] = []
    errors: list[BaseException] = []
    for result in results:
        if result[0] == "ok":
            ok.append(result[1])
        else:
            errors.append(result[1])
    return ok, errors


class ConcurrentMergeTest(unittest.TestCase):
    tmp: tempfile.TemporaryDirectory[str]
    db_path: str
    store: Store
    other: Store

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "live.sqlite3")
        self.store = Store(self.db_path)
        self.other = Store(self.db_path)

    def tearDown(self) -> None:
        self.store.close()
        self.other.close()
        self.tmp.cleanup()

    def test_opposite_merges_one_wins_no_cycle(self) -> None:
        for round_no in range(10):
            a = self.store.create_project(f"A{round_no}", "Lead")
            b = self.store.create_project(f"B{round_no}", "Lead")
            results = run_concurrent(
                [
                    lambda a=a, b=b: self.store.merge_projects(
                        a["id"], b["id"], "Lead", reason="same client"
                    ),
                    lambda a=a, b=b: self.other.merge_projects(
                        b["id"], a["id"], "Lead", reason="same client"
                    ),
                ]
            )
            ok, errors = split(results)
            self.assertEqual(len(ok), 1, results)
            self.assertEqual(len(errors), 1, results)
            self.assertIsInstance(errors[0], StoreError, results)
            pa = self.store.get_project(a["id"])
            pb = self.store.get_project(b["id"])
            self.assertFalse(
                pa["merged_into_id"] == b["id"] and pb["merged_into_id"] == a["id"],
                f"cycle left behind: {pa} {pb}",
            )
            merges = [
                h
                for h in self.store.project_history()
                if h["action"] == "merge" and h["project_id"] in (a["id"], b["id"])
            ]
            self.assertEqual(len(merges), 1, merges)

    def test_same_project_two_targets_one_wins(self) -> None:
        for round_no in range(10):
            a = self.store.create_project(f"S{round_no}", "Lead")
            b = self.store.create_project(f"T{round_no}", "Lead")
            c = self.store.create_project(f"U{round_no}", "Lead")
            results = run_concurrent(
                [
                    lambda a=a, b=b: self.store.merge_projects(
                        a["id"], b["id"], "Lead", reason="same client"
                    ),
                    lambda a=a, c=c: self.other.merge_projects(
                        a["id"], c["id"], "Lead", reason="same client"
                    ),
                ]
            )
            ok, errors = split(results)
            self.assertEqual(len(ok), 1, results)
            self.assertEqual(len(errors), 1, results)
            self.assertIsInstance(errors[0], StoreError, results)
            merges = [
                h
                for h in self.store.project_history()
                if h["action"] == "merge" and h["project_id"] == a["id"]
            ]
            self.assertEqual(len(merges), 1, merges)
            self.assertIn(
                self.store.get_project(a["id"])["merged_into_id"], (b["id"], c["id"])
            )

    def test_same_store_opposite_merges_one_wins(self) -> None:
        for round_no in range(5):
            a = self.store.create_project(f"X{round_no}", "Lead")
            b = self.store.create_project(f"Y{round_no}", "Lead")
            results = run_concurrent(
                [
                    lambda a=a, b=b: self.store.merge_projects(
                        a["id"], b["id"], "Lead", reason="same client"
                    ),
                    lambda a=a, b=b: self.store.merge_projects(
                        b["id"], a["id"], "Lead", reason="same client"
                    ),
                ]
            )
            ok, errors = split(results)
            self.assertEqual(len(ok), 1, results)
            self.assertIsInstance(errors[0], StoreError, results)


class ConcurrentBackupTest(unittest.TestCase):
    tmp: tempfile.TemporaryDirectory[str]
    db_path: str
    store: Store
    folder: str

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "live.sqlite3")
        self.store = Store(self.db_path)
        self.store.create_project("Alpha", "Lead")
        self.folder = os.path.join(self.tmp.name, "backups")

    def tearDown(self) -> None:
        self.store.close()
        self.tmp.cleanup()

    def assert_distinct_verified(
        self, results: Sequence[Result[Mapping[str, str]]], count: int
    ) -> None:
        ok, errors = split(results)
        self.assertEqual(errors, [], results)
        self.assertEqual(len(ok), count, results)
        paths = [m["backup_path"] for m in ok]
        self.assertEqual(len(set(paths)), count, paths)
        for manifest in ok:
            check = self.store.verify_backup(manifest["backup_path"])
            self.assertTrue(check["ok"], check["errors"])
            self.assertTrue(os.path.isfile(manifest["manifest_path"]))
        leftovers = [n for n in os.listdir(self.folder) if n.endswith(".partial")]
        self.assertEqual(leftovers, [])

    def test_concurrent_backup_same_store_x8(self) -> None:
        results = run_concurrent(
            [
                lambda: self.store.create_backup(self.folder, created_by="Lead")
                for _ in range(8)
            ]
        )
        self.assert_distinct_verified(results, 8)

    def test_concurrent_backup_separate_stores_x8(self) -> None:
        stores = [Store(self.db_path) for _ in range(8)]
        try:
            results = run_concurrent(
                [
                    (lambda s=s: s.create_backup(self.folder, created_by="Lead"))
                    for s in stores
                ]
            )
        finally:
            for store in stores:
                store.close()
        self.assert_distinct_verified(results, 8)


class ConcurrentArchiveTest(unittest.TestCase):
    # One issued year shared by both tests (issuing 12 months is
    # the slow part); each test archives the next version.
    tmp: ClassVar[tempfile.TemporaryDirectory[str]]
    db_path: ClassVar[str]
    store: ClassVar[Store]
    folder: ClassVar[str]

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db_path = os.path.join(cls.tmp.name, "live.sqlite3")
        cls.store = Store(cls.db_path)
        _issue_year(cls.store)
        cls.folder = os.path.join(cls.tmp.name, "archives")
        os.makedirs(cls.folder)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.store.close()
        cls.tmp.cleanup()

    def assert_one_archive(
        self, results: Sequence[Result[object]], before: int
    ) -> None:
        ok, errors = split(results)
        self.assertEqual(len(ok), 1, results)
        self.assertEqual(len(errors), len(results) - 1, results)
        for error in errors:
            self.assertIsInstance(error, StoreError, results)
            self.assertNotIn("not issued", str(error), results)
        archives = self.store.list_archives()
        self.assertEqual(len(archives), before + 1, archives)
        check = self.store.verify_archive(archives[-1]["id"])
        self.assertTrue(check["ok"], check["errors"])

    def test_concurrent_archive_same_store_x4(self) -> None:
        before = len(self.store.list_archives())
        results = run_concurrent(
            [
                lambda: self.store.archive_year(
                    "2027-04", self.folder, retention_until="2030-04-01", actor="Lead"
                )
                for _ in range(4)
            ]
        )
        self.assert_one_archive(results, before)

    def test_concurrent_archive_separate_stores_x4(self) -> None:
        before = len(self.store.list_archives())
        stores = [Store(self.db_path) for _ in range(4)]
        try:
            results = run_concurrent(
                [
                    (
                        lambda s=s: s.archive_year(
                            "2027-04",
                            self.folder,
                            retention_until="2030-04-01",
                            actor="Lead",
                        )
                    )
                    for s in stores
                ]
            )
        finally:
            for store in stores:
                store.close()
        self.assert_one_archive(results, before)


if __name__ == "__main__":
    unittest.main()
