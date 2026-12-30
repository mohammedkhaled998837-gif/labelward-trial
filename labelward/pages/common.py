"""Shared screen helpers split from web.py."""

import html
import re
from collections.abc import Sequence
from typing import TYPE_CHECKING

from ..store_common import Annotation, StoreError
from ..store_common import csv_text as csv_text

if TYPE_CHECKING:
    pass

CSS = """
body{font-family:system-ui,sans-serif;margin:2rem auto;max-width:62rem;
padding:0 1rem;line-height:1.45;color:#1a1a1a}
a{color:#0b5394} table{border-collapse:collapse;margin:.6rem 0}
td,th{border:1px solid #bbb;padding:.3rem .55rem;text-align:left;
vertical-align:top}
input,select,textarea{font:inherit;padding:.3rem;margin:.15rem 0}
textarea{width:100%} fieldset{margin:1rem 0} .error{background:#fde8e8;
border:1px solid #c0392b;padding:.7rem} .ok{background:#e8f6ec;
border:1px solid #2e7d32;padding:.7rem} .warn{background:#fff8e1;
border:1px solid #b58900;padding:.7rem} .muted{color:#555}
.task-text{font-size:1.15rem;background:#f6f6f6;padding:1rem}
nav a{margin-right:1rem} code{background:#eee;padding:.1rem .3rem}
"""


class PagesShellContract:
    """What screen mixins need from the App that hosts them.

    The implementations live in sibling mixins in the App MRO
    (DashboardPagesMixin for page/form/csrf_field,
    BatchesItemPagesMixin for _boxes_text, ProjectsPagesMixin for
    _project_choices_html); declared once here so each screen's own
    contract is checked instead of assumed, without repeating the
    declarations in every mixin.
    """

    if TYPE_CHECKING:

        def page(
            self,
            title: str,
            body: str,
            message: str | None = None,
            error: str | None = None,
        ) -> bytes: ...

        def form(self, action: str, inner: str, submit_label: str) -> str: ...

        def csrf_field(self) -> str: ...

        @staticmethod
        def _boxes_text(annotations: Sequence[Annotation]) -> str: ...

        def _project_choices_html(self) -> str: ...


def esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def rate(agreed: int, compared: int) -> str:
    if not compared:
        return "not measurable (0 compared)"
    return f"{agreed}/{compared} = {agreed / compared:.4f}"


def measure(value: float | None, compared: int) -> str:
    if value is None:
        if not compared:
            return "undefined (no double-labeled tasks finished by both)"
        return f"undefined (no variation over {compared} compared tasks)"
    return f"{value:.4f}"


def parse_multipart(
    body: bytes, content_type: str
) -> tuple[dict[str, list[str]], dict[str, tuple[str, bytes]], list[str]]:
    """Minimal multipart/form-data parser: text fields and one file.

    Returns (fields dict of lists, files dict name -> (filename,
    bytes), duplicate_files list of names sent more than once with
    different filename or content). A repeated file part must not
    silently replace the first, so the caller refuses those names;
    an exact repeat of the same file is not ambiguous.
    """
    match = re.search(r"boundary=(.+)$", content_type)
    if not match:
        raise StoreError("upload is not multipart/form-data")
    boundary = match.group(1).strip().strip('"').encode()
    fields: dict[str, list[str]] = {}
    files: dict[str, tuple[str, bytes]] = {}
    duplicate_files: list[str] = []
    for part in body.split(b"--" + boundary):
        if part in (b"", b"--", b"--\r\n", b"\r\n"):
            continue
        if part.startswith(b"\r\n"):
            part = part[2:]
        if part.endswith(b"\r\n"):
            part = part[:-2]
        if part.endswith(b"--"):
            part = part[:-2].rstrip(b"\r\n")
        header_blob, _, content = part.partition(b"\r\n\r\n")
        headers = header_blob.decode("utf-8", "replace")
        name_match = re.search(r'name="([^"]*)"', headers)
        if not name_match:
            continue
        name = name_match.group(1)
        filename_match = re.search(r'filename="([^"]*)"', headers)
        if filename_match:
            part_file = (filename_match.group(1), content)
            if name in files and files[name] != part_file:
                if name not in duplicate_files:
                    duplicate_files.append(name)
            else:
                files[name] = part_file
        else:
            fields.setdefault(name, []).append(content.decode("utf-8", "strict"))
    return fields, files, duplicate_files
