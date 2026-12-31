"""Project grouping + archive/retention.

Example: fixtures/annual/projects.csv A100+B50+Unassigned14=164
imported, 98+49+14=161 delivered, 2+1+0=3 excluded; every column
sums to Total. Live tests use small batches with expected counts.
"""

from __future__ import annotations

import csv
import hashlib
import os
import tempfile
import unittest
from typing import TYPE_CHECKING

from labelward import exporters
from labelward.importers import parse_csv
from labelward.store import Store
from labelward.store_common import StoreError
from tests.http_helper import HttpDay

if TYPE_CHECKING:
    from labelward.store_periods_issue_types import IssuedPeriodRow

LABELS = ["positive", "negative", "neutral"]
ROOT = os.path.join(os.path.dirname(__file__), "..", "fixtures", "annual")


def make_batch(
    store: Store,
    name: str,
    count: int,
    answer: str = "none",
    recorded: str = "2027-04-10",
    actor: str = "Lead",
) -> int:
    lines = ["id,text"] + [f"{i},msg {name} {i}" for i in range(1, count + 1)]
    result = parse_csv("\n".join(lines) + "\n", LABELS)
    assert not result["errors"], result["errors"]
    batch_id, _ = store.create_batch_from_import(
        name,
        "classification",
        LABELS,
        "csv",
        result,
        recorded_date=recorded,
        project_answer=answer,
        project_actor=actor,
    )
    if not isinstance(batch_id, int):
        raise AssertionError(f"import of {name!r} created no batch")
    return batch_id


def finish_agreed(store: Store, batch_id: int, label: str = "positive") -> None:
    sara = store._labeler_id("Sara")
    omar = store._labeler_id("Omar")
    store.assign_batch(batch_id, [sara, omar], len(store.list_items(batch_id)))
    for labeler in store.list_labelers():
        for a in store.assignments_for_labeler(labeler["id"]):
            if a["batch_id"] == batch_id:
                store.submit(a["id"], [{"label": label, "bbox": None, "coord": None}])


def issue_year(store: Store, project_answer: str = "none") -> IssuedPeriodRow | None:
    store.set_fiscal_start_month(4, "Lead")
    months = [(2027, m) for m in range(4, 13)] + [(2028, m) for m in range(1, 4)]
    for year, month in months:
        batch_id = make_batch(
            store,
            f"Y {year}-{month:02d}",
            1,
            answer=project_answer,
            recorded=f"{year}-{month:02d}-10",
        )
        finish_agreed(store, batch_id)
        exporters.make_delivery(store, batch_id, "csv", created_by="Lead")
        store.issue_period(
            "month",
            f"{year}-{month:02d}",
            issuer="Lead",
            issued_date=f"{year}-{month:02d}-28",
            no_note=True,
        )
    for period in ("2027-04", "2027-07", "2027-10", "2028-01"):
        store.issue_period(
            "quarter", period, issuer="Lead", issued_date="2028-04-05", no_note=True
        )
    return store.issue_period(
        "year", "2027-04", issuer="Lead", issued_date="2028-04-06", no_note=True
    )


class ProjectArchiveTest(unittest.TestCase):
    def setUp(self) -> None:
        self.store: Store = Store(":memory:")

    def tearDown(self) -> None:
        self.store.close()

    def test_1_import_answer_required_and_no_project_unassigned(self) -> None:
        with self.assertRaises(StoreError) as ctx:
            make_batch(self.store, "Unanswered", 1, answer="")
        self.assertIn("project", str(ctx.exception).lower())
        self.assertEqual(self.store.list_batches(), [])
        batch_id = make_batch(self.store, "No project batch", 2, answer="none")
        finish_agreed(self.store, batch_id)
        month = self.store.month("2027-04-01", "2027-04-30")
        rows = {r["project"]: r for r in month["project_split"]}
        self.assertEqual(rows["Unassigned"]["imported"], 2)
        self.assertEqual(rows["Total"]["imported"], 2)
        # Screen: unanswered import refused, nothing imported.
        day = HttpDay()
        try:
            status, page, location = day.post_multipart(
                "/import",
                {
                    "batch_name": "Screen unanswered",
                    "format": "csv",
                    "task_type": "classification",
                    "label_set": "positive\nnegative",
                    "encoding": "utf-8",
                    "project_answer": "",
                },
                "batch_file",
                "x.csv",
                b"id,text\n1,hi\n",
            )
            _, page = day.follow(location)
            self.assertIn("project", page.lower())
            self.assertEqual(day.store.list_batches(), [])
        finally:
            day.close()

    def test_2_fixture_split_sums_and_live_split_exact(self) -> None:
        with open(
            os.path.join(ROOT, "projects.csv"), newline="", encoding="utf-8"
        ) as handle:
            rows = list(csv.DictReader(handle))
        total = rows[-1]
        for column in total:
            if column == "project":
                continue
            self.assertEqual(
                sum(int(r[column]) for r in rows[:-1]), int(total[column]), column
            )
        self.assertEqual(
            (int(total["imported"]), int(total["delivered"]), int(total["excluded"])),
            (164, 161, 3),
        )
        a = make_batch(self.store, "A batch", 3, answer="new:Project A")
        b = make_batch(self.store, "B batch", 2, answer="new:Project B")
        u = make_batch(self.store, "U batch", 1, answer="none")
        for batch_id in (a, b, u):
            finish_agreed(self.store, batch_id)
        month = self.store.month("2027-04-01", "2027-04-30")
        split = {r["project"]: r for r in month["project_split"]}
        self.assertEqual(
            [
                (
                    split[n]["imported"],
                    split[n]["delivered"],
                    split[n]["ready"],
                    split[n]["compared_original"],
                    split[n]["agreed_original"],
                )
                for n in ("Project A", "Project B", "Unassigned", "Total")
            ],
            [(3, 0, 3, 3, 3), (2, 0, 2, 2, 2), (1, 0, 1, 1, 1), (6, 0, 6, 6, 6)],
        )
        self.assertIn(
            "Project A",
            exporters.monthly_report(self.store, "2027-04-01", "2027-04-30").decode(
                "utf-8"
            ),
        )

    def test_3_rename_merge_unmerge_history_and_refusals(self) -> None:
        a = self.store.create_project("Alpha", "Lead")
        b = self.store.create_project("Beta", "Lead")
        with self.assertRaises(StoreError):
            self.store.create_project("alpha", "Lead")
        batch_id = make_batch(
            self.store, "Alpha batch", 1, answer=f"existing:{a['id']}"
        )
        self.store.rename_project(
            a["id"], "Alpha renamed", "Lead", reason="Client renamed it"
        )
        with self.assertRaises(StoreError):
            self.store.merge_projects(a["id"], b["id"], "Lead", reason="")
        with self.assertRaises(StoreError):
            self.store.delete_project(a["id"], "Lead", reason="tidy")
        self.store.merge_projects(a["id"], b["id"], "Lead", reason="Same client")
        merged = self.store.get_batch(batch_id)
        if merged is None:
            raise AssertionError("merged batch vanished")
        self.assertEqual(merged["project_name"], "Beta")
        self.store.unmerge_project(a["id"], "Lead", reason="Merge was wrong")
        unmerged = self.store.get_batch(batch_id)
        if unmerged is None:
            raise AssertionError("unmerged batch vanished")
        self.assertEqual(unmerged["project_name"], "Alpha renamed")
        actions = [h["action"] for h in self.store.project_history()]
        for action in ("create", "rename", "merge", "unmerge"):
            self.assertIn(action, actions)
        empty = self.store.create_project("Empty", "Lead")
        self.store.withdraw_project(empty["id"], "Lead", reason="Never used")
        self.store.restore_project(empty["id"], "Lead", reason="Needed again")

    def test_4_assignment_after_issue_delta_hash_identical(self) -> None:
        self.store.set_fiscal_start_month(4, "Lead")
        batch_id = make_batch(self.store, "April batch", 2, answer="new:Project A")
        finish_agreed(self.store, batch_id)
        issued = self.store.issue_period(
            "month", "2027-04", issuer="Lead", issued_date="2027-04-30", no_note=True
        )
        if issued is None:
            raise AssertionError("month was not issued")
        before = hashlib.sha256(issued["report_md"]).hexdigest()
        project_b = self.store.create_project("Project B", "Lead")
        self.store.assign_batch_project(
            batch_id,
            f"existing:{project_b['id']}",
            "Lead",
            reason="Filed under the wrong project",
        )
        again = self.store.get_issued_period(issued["id"])
        if again is None:
            raise AssertionError("issued period vanished")
        self.assertEqual(hashlib.sha256(again["report_md"]).hexdigest(), before)
        view = self.store.period_view("month", "2027-04")
        measures = [d["measure"] for d in view["delta_lines"]]
        self.assertTrue(any("Project B" in m for m in measures), measures)

    def test_5_archive_unissued_refused_issued_bundle_verifies(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(StoreError) as ctx:
                self.store.archive_year(
                    "2027-04", folder, retention_until="2030-04-01", actor="Lead"
                )
            self.assertIn("not issued", str(ctx.exception))
            issue_year(self.store)
            archive = self.store.archive_year(
                "2027-04", folder, retention_until="2030-04-01", actor="Lead"
            )
            self.assertTrue(
                os.path.isfile(os.path.join(archive["path"], "manifest.json"))
            )
            result = self.store.verify_archive(archive["id"])
            self.assertTrue(result["ok"], result["errors"])
            manifest = result["manifest"]
            if manifest is None:
                raise AssertionError("verify returned no manifest")
            totals = manifest["totals"]
            if not isinstance(totals, dict):
                raise AssertionError("manifest totals is not a mapping")
            self.assertEqual(totals["imported"], 12)

    def test_6_corrupt_archived_file_verify_fails_named(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            issue_year(self.store)
            archive = self.store.archive_year(
                "2027-04", folder, retention_until="2030-04-01", actor="Lead"
            )
            victim = os.path.join(archive["path"], "database.sqlite3")
            with open(victim, "ab") as handle:
                handle.write(b"tamper")
            result = self.store.verify_archive(archive["id"])
            self.assertFalse(result["ok"])
            self.assertTrue(
                any("database.sqlite3" in e for e in result["errors"]), result["errors"]
            )
            self.assertIsNone(self.store.list_archives()[0]["verified_at"])

    def test_7_drill_regenerates_and_over_live_refused(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            issue_year(self.store)
            archive = self.store.archive_year(
                "2027-04", folder, retention_until="2030-04-01", actor="Lead"
            )
            target = os.path.join(folder, "drill.sqlite3")
            drill = self.store.drill_archive(archive["id"], target, actor="Lead")
            self.assertTrue(drill["ok"], drill)
            self.assertEqual(drill["totals"]["imported"], 12)
            self.assertEqual(self.store.list_archives()[0]["drill_result"], "ok")
            live = Store(os.path.join(folder, "live.sqlite3"))
            try:
                with self.assertRaises(StoreError):
                    live.drill_archive(archive["id"], live.path, actor="Lead")
            finally:
                live.close()

    def test_8_delete_gating_tombstone_other_years_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            issue_year(self.store)
            archive = self.store.archive_year(
                "2027-04", folder, retention_until="2030-04-01", actor="Lead"
            )
            with self.assertRaises(StoreError) as ctx:
                self.store.delete_year(
                    "2027-04",
                    typed_period="2027-04",
                    reason="Retention passed",
                    actor="Lead",
                    today="2030-04-01",
                )
            self.assertIn("2030-04-01", str(ctx.exception))
            # A batch in another year must survive.
            other = make_batch(
                self.store, "Later batch", 1, answer="none", recorded="2029-05-10"
            )
            tombstone = self.store.delete_year(
                "2027-04",
                typed_period="2027-04",
                reason="Retention passed",
                actor="Lead",
                today="2030-04-02",
            )
            self.assertEqual(tombstone["manifest_sha256"], archive["manifest_sha256"])
            self.assertIn("Sara", tombstone["retained_shared"])
            self.assertIsNotNone(self.store.get_batch(other))
            self.assertEqual(
                [b["name"] for b in self.store.list_batches()], ["Later batch"]
            )

    def test_9_retention_unset_refused_form_no_preselect(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            issue_year(self.store)
            with self.assertRaises(StoreError):
                self.store.archive_year(
                    "2027-04", folder, retention_until="", actor="Lead"
                )
        day = HttpDay()
        try:
            day.store.set_fiscal_start_month(4, "Lead")
            _, page = day.get("/periods?level=year&period=2027-04")
            start = page.index('action="/periods/archive"')
            form = page[start : page.index("</form>", start)]
            self.assertNotIn("selected", form)
            self.assertNotIn("checked", form)
            _, projects = day.get("/projects")
            self.assertIn("Projects", projects)
        finally:
            day.close()


if __name__ == "__main__":
    unittest.main()
