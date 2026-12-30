"""A non-ASCII digit version_id is refused by name, never a crash.

"²".isdigit() is True but int("²") raises, so the attach form used
to drop the request instead of naming the bad field. A version_id
with thousands of digits must be refused the same way, and nothing
may be attached either way.
"""

import unittest
import urllib.parse

from labelward.importers import parse_csv
from tests.http_helper import HttpDay

LABELS = ["positive", "negative", "neutral"]


class Version682Fix701Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.addCleanup(self.day.close)
        self.store = self.day.store
        result = parse_csv("id,text\n1,one701\n2,two701\n", LABELS)
        assert not result["errors"]
        batch, _ = self.store.create_batch_from_import(
            "Version701 batch", "classification", LABELS, "csv", result
        )
        if not isinstance(batch, int):
            raise AssertionError("clean import created no batch")
        self.batch = batch
        iset = self.store.create_instruction_set(
            "Guide701", LABELS, "v1 text701", "Lead701"
        )
        self.version_id = iset["versions"][0]["id"]

    def err(self, location: str | None) -> str:
        if location is None:
            self.fail("attach response had no Location header")
        query = urllib.parse.parse_qs(urllib.parse.urlparse(location).query)
        return (query.get("err") or [""])[0]

    def attach(self, raw_version: str) -> tuple[int, str, str | None]:
        return self.day.post_form(
            f"/batch/{self.batch}/instructions",
            {"version_id": raw_version, "actor": "Lead701", "reason": ""},
            referer=f"/batch/{self.batch}",
        )

    def test_superscript_version_id_refused_by_name(self) -> None:
        status, _, location = self.attach("²")
        self.assertEqual(status, 303)
        error = self.err(location)
        self.assertIn("version_id", error)
        self.assertIn("nothing was attached", error)
        self.assertNotIn("invalid literal", error)
        batch = self.store.get_batch(self.batch)
        self.assertIsNotNone(batch)
        assert batch is not None
        self.assertIsNone(batch["instruction_version_id"])

    def test_huge_version_id_refused_by_name(self) -> None:
        status, _, location = self.attach("9" * 5000)
        self.assertEqual(status, 303)
        error = self.err(location)
        self.assertIn("version_id", error)
        self.assertIn("nothing was attached", error)
        batch = self.store.get_batch(self.batch)
        self.assertIsNotNone(batch)
        assert batch is not None
        self.assertIsNone(batch["instruction_version_id"])

    def test_plain_version_id_still_attaches(self) -> None:
        status, _, location = self.attach(str(self.version_id))
        self.assertEqual(status, 303)
        self.assertEqual(self.err(location), "")
        batch = self.store.get_batch(self.batch)
        self.assertIsNotNone(batch)
        assert batch is not None
        self.assertEqual(batch["instruction_version_id"], self.version_id)


if __name__ == "__main__":
    unittest.main()
