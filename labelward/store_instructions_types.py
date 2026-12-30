"""Row shapes for store_instructions.

The TypedDicts name every stored column the instruction methods
return, checked against store_core_schema (activated_date is added
by the store.py migration); label_set_json is read back as
label_set and the version label is added beside it. Behavior
unchanged.
"""

import json
import sqlite3
from typing import TypedDict

from .store_common import StoreError


class InstructionVersionRow(TypedDict):
    """One instruction_versions row joined with its set, as
    _get_instruction_version returns it."""

    id: int
    instruction_set_id: int
    version_no: int
    text: str
    reason: str | None
    status: str
    created_by: str
    created_at: str
    activated_by: str | None
    activated_at: str | None
    withdrawn_by: str | None
    withdrawn_at: str | None
    withdraw_reason: str | None
    activated_date: str | None
    set_name: str
    label_set: list[str]
    label: str


class InstructionSetRow(TypedDict):
    """One instruction_sets row with its versions, as
    list_instruction_sets returns it."""

    id: int
    name: str
    created_by: str
    created_at: str
    label_set: list[str]
    versions: list[InstructionVersionRow]


class AssignmentVersionRow(TypedDict):
    """One instruction version cited by an assignment of a batch."""

    version_id: int
    version_no: int
    set_name: str
    label: str
    assignments: int


class CitationCorrectionRow(TypedDict):
    """The recorded citation-correction event for a batch."""

    detail: str
    actor: str | None
    created_at: str


class BatchInstructionsRow(TypedDict):
    """The instruction version attached to a batch, as
    batch_instructions returns it."""

    assignment_versions: list[AssignmentVersionRow]
    citation_correction: CitationCorrectionRow | None
    instruction_set_id: int
    set_name: str
    version_id: int
    version_no: int
    status: str
    text: str
    reason: str | None
    created_by: str
    created_at: str


def parse_label_set(text: str) -> list[str]:
    """Read a stored label_set_json back as a list of label names."""
    loaded: object = json.loads(text)
    if not isinstance(loaded, list) or not all(
        isinstance(entry, str) for entry in loaded
    ):
        raise StoreError(
            "the stored label set of an instruction set is not "
            "a list of text; nothing was changed"
        )
    return loaded


def instruction_set_row(
    row: sqlite3.Row, versions: list[InstructionVersionRow]
) -> InstructionSetRow:
    """One instruction_sets row with its versions, key order as the
    old dict(row) build produced."""
    return {
        "id": int(row["id"]),
        "name": str(row["name"]),
        "created_by": str(row["created_by"]),
        "created_at": str(row["created_at"]),
        "label_set": parse_label_set(str(row["label_set_json"])),
        "versions": versions,
    }
