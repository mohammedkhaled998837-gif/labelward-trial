"""A 500 page shows a generic sentence and a reference, never the
internal error text (sheet 6112).

Both places in web_http.py: a GET that raises and a POST that
raises. The full error text and the same reference go to the log
only. The POST page keeps saying nothing from the unfinished
transaction was saved.
"""

import io
import json
import re
import unittest
from unittest import mock

from labelward.observability import configure_logging
from labelward.store import Store
from labelward.web_get import HandlerGetMixin
from tests.http_helper import HttpDay

SECRET = "internal-secret-6112"


def _error_records(stream: io.StringIO) -> list[dict[str, object]]:
    return [
        record
        for line in stream.getvalue().splitlines()
        if line.strip()
        for record in [json.loads(line)]
        if record["event"] == "unexpected_error"
    ]


def _reference(body: str) -> str:
    match = re.search(r"Reference: ([0-9a-f]+)", body)
    assert match is not None, body
    return match.group(1)


class Error500Reference6112Test(unittest.TestCase):
    def setUp(self) -> None:
        self.day = HttpDay()
        self.addCleanup(self.day.close)
        self.stream = io.StringIO()
        configure_logging(self.stream)

    def test_get_500_page_hides_internal_text_log_keeps_it(self) -> None:
        def boom(_self: object) -> None:
            raise RuntimeError(f"disk exploded {SECRET}")

        with mock.patch.object(HandlerGetMixin, "_get", boom):
            status, body = self.day.get("/health")

        self.assertEqual(status, 500)
        self.assertNotIn(SECRET, body)
        self.assertNotIn("disk exploded", body)
        reference = _reference(body)
        errors = _error_records(self.stream)
        self.assertEqual(len(errors), 1, self.stream.getvalue())
        self.assertIn(SECRET, str(errors[0]["error"]))
        self.assertEqual(errors[0]["reference"], reference)

    def test_post_500_page_hides_internal_text_log_keeps_it(self) -> None:
        def boom(_store: Store, *_args: object, **_kwargs: object) -> object:
            raise RuntimeError(f"disk exploded {SECRET}")

        with mock.patch.object(Store, "add_labeler", boom):
            status, body, _ = self.day.post_form("/labelers", {"name": "Ghost6112"})

        self.assertEqual(status, 500)
        self.assertNotIn(SECRET, body)
        self.assertNotIn("disk exploded", body)
        self.assertIn("nothing from the unfinished transaction was saved", body)
        reference = _reference(body)
        errors = _error_records(self.stream)
        self.assertEqual(len(errors), 1, self.stream.getvalue())
        self.assertIn(SECRET, str(errors[0]["error"]))
        self.assertEqual(errors[0]["reference"], reference)


if __name__ == "__main__":
    unittest.main()
