"""A typo'd joined date can be corrected from the Labelers screen.

Hand example (sheet 5696 D3): Amina is added joined 2025-03-04, then
the lead corrects it to 2025-03-05 from the screen. The corrected
date is what the roster screen, printable roster, roster CSV, the
labeler print, and the month report.md show; 2025-03-04 is gone.
Blank and impossible (2025-02-30) corrections are refused with a
message and change nothing; a foreign-Origin POST and a tokenless
POST are refused and change nothing.
"""

import csv
import io
import unittest
import urllib.parse

from labelward.importers import parse_csv
from tests.http_helper import HttpDay


class JoinedDateCorrectTest(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()

    def tearDown(self) -> None:
        self.day.close()

    def joined(self, labeler_id: int) -> str | None:
        labeler = self.day.store.get_labeler(labeler_id)
        self.assertIsNotNone(labeler)
        assert labeler is not None
        value: str | None = labeler["joined_date"]
        return value

    def test_correct_joined_date_from_screen(self) -> None:
        day = self.day
        status, _, _ = day.post_form(
            "/labelers", {"name": "Amina5709", "joined_date": "2025-03-04"}
        )
        self.assertIn(status, (200, 303))
        amina = next(r for r in day.store.list_labelers() if r["name"] == "Amina5709")
        # One assigned task so Amina stands in the month report.
        result = parse_csv("id,text\nt1,hello\n", ["positive", "negative"])
        self.assertEqual(result["errors"], [])
        batch_id, _ = day.store.create_batch_from_import(
            "joined5709", "classification", ["positive", "negative"], "csv", result
        )
        day.store.assign_batch(int(batch_id), [amina["id"]], 0)

        # The correction form is on the roster screen, prefilled.
        status, page = day.get("/labelers")
        self.assertEqual(status, 200)
        self.assertIn(f"/labelers/{amina['id']}/joined-date", page)
        self.assertIn('value="2025-03-04"', page)

        # Blank is refused with a message; nothing changes.
        status, _, location = day.post_form(
            f"/labelers/{amina['id']}/joined-date",
            {"joined_date": ""},
            referer="/labelers",
        )
        self.assertEqual(status, 303)
        self.assertIn("err=", location or "")
        status, body = day.follow(location)
        self.assertEqual(status, 200)
        self.assertIn("joined date is required", body)
        self.assertEqual(self.joined(amina["id"]), "2025-03-04")

        # An impossible date is refused with a message; nothing changes.
        status, _, location = day.post_form(
            f"/labelers/{amina['id']}/joined-date",
            {"joined_date": "2025-02-30"},
            referer="/labelers",
        )
        self.assertEqual(status, 303)
        self.assertIn("err=", location or "")
        status, body = day.follow(location)
        self.assertEqual(status, 200)
        self.assertIn("joined date must be a real date", body)
        self.assertEqual(self.joined(amina["id"]), "2025-03-04")

        # Foreign Origin is refused even with a valid token.
        body_text = urllib.parse.urlencode(
            {"joined_date": "2025-03-05", "csrf_token": day.csrf()}
        )
        status, raw, _ = day.request(
            "POST",
            f"/labelers/{amina['id']}/joined-date",
            body_text,
            {
                "Content-Type": "application/x-www-form-urlencoded",
                "Origin": "http://evil.example",
                "Host": f"127.0.0.1:{day.port}",
            },
        )
        self.assertEqual(status, 403)
        self.assertIn("different", raw.decode("utf-8"))
        self.assertEqual(self.joined(amina["id"]), "2025-03-04")

        # No token is refused.
        body_text = urllib.parse.urlencode({"joined_date": "2025-03-05"})
        status, raw, _ = day.request(
            "POST",
            f"/labelers/{amina['id']}/joined-date",
            body_text,
            {
                "Content-Type": "application/x-www-form-urlencoded",
                "Origin": f"http://127.0.0.1:{day.port}",
                "Host": f"127.0.0.1:{day.port}",
            },
        )
        self.assertEqual(status, 403)
        self.assertIn("security token", raw.decode("utf-8"))
        self.assertEqual(self.joined(amina["id"]), "2025-03-04")

        # The correction itself: 2025-03-04 -> 2025-03-05.
        status, _, location = day.post_form(
            f"/labelers/{amina['id']}/joined-date", {"joined_date": "2025-03-05"}
        )
        self.assertIn(status, (200, 303))
        self.assertIsNotNone(location)
        self.assertEqual(self.joined(amina["id"]), "2025-03-05")

        status, page = day.get("/labelers")
        self.assertEqual(status, 200)
        self.assertIn("joined 2025-03-05", page)
        self.assertNotIn("2025-03-04", page)

        status, sheet = day.get("/labelers/print")
        self.assertEqual(status, 200)
        self.assertIn("joined 2025-03-05", sheet)
        self.assertNotIn("2025-03-04", sheet)

        status, text = day.get("/labelers.csv")
        self.assertEqual(status, 200)
        rows = {r["labeler"]: r for r in csv.DictReader(io.StringIO(text))}
        self.assertEqual(rows["Amina5709"]["joined"], "2025-03-05")

        status, report = day.get(f"/labeler/{amina['id']}/print")
        self.assertEqual(status, 200)
        self.assertIn("joined 2025-03-05", report)
        self.assertNotIn("2025-03-04", report)

        status, month = day.get("/month/report.md?start=2000-01-01&end=2099-12-31")
        self.assertEqual(status, 200)
        self.assertIn("Amina5709", month)
        self.assertIn("joined 2025-03-05", month)
        self.assertNotIn("2025-03-04", month)


if __name__ == "__main__":
    unittest.main()
