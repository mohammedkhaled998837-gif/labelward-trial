"""Types for the guide screens (import, instructions, errors, training).

The shapes are the store rows those screens read, named per method so
the mixin's contract is checked instead of assumed. Behavior unchanged.
"""

from typing import TYPE_CHECKING, Protocol

from ..import_common import ImportResult
from ..store_batches_types import BatchRow
from ..store_instructions_causes import CauseCategoryRow
from ..store_instructions_types import InstructionSetRow
from ..store_training import ErrorPatterns
from ..store_training_types import TrainingSessionRow
from .batches_overview import LabelerEntry
from .common import PagesShellContract

# The real store rows these screens read, named as the screens name them.
InstructionSet = InstructionSetRow
CauseCategory = CauseCategoryRow
TrainingSessionSummary = TrainingSessionRow
TrainingSession = TrainingSessionRow


class GuideStore(Protocol):
    """The store surface the guide screens use."""

    def create_batch_from_import(
        self,
        name: str,
        task_type: str,
        label_set: list[str] | None,
        source_format: str,
        parse_result: ImportResult,
        box_coord: str | None = None,
        content_hash: str | None = None,
        encoding: str | None = None,
        label_from_name: str | None = None,
        recorded_date_value: str | None = None,
        project_answer: str | None = None,
        project_actor: str | None = None,
        **kw: str | None,
    ) -> tuple[int | None, int]: ...

    def list_instruction_sets(self) -> list[InstructionSet]: ...

    def error_patterns(
        self,
        batch_id: int | None = None,
        batch_ids: list[int] | None = None,
    ) -> ErrorPatterns: ...

    def list_cause_categories(self) -> list[CauseCategory]: ...

    def list_labelers(self) -> list[LabelerEntry]: ...

    def list_batches(self) -> list[BatchRow]: ...

    def list_training_sessions(self) -> list[TrainingSessionSummary]: ...

    def get_training_session(self, session_id: int) -> TrainingSession | None: ...


# Form data as parse_multipart returns it: text fields by name, and
# uploaded files by name as (filename, bytes).
FormFields = dict[str, list[str]]
FormFiles = dict[str, tuple[str, bytes]]

# A page banner: the message or error shown above the screen, if any.
PageMessage = str | None


class GuidePageContract(PagesShellContract):
    """What the guide screens need from the App that hosts them."""

    # Set by App.__init__ in web.py; declared here so the screens'
    # own contract is checked instead of assumed.
    if TYPE_CHECKING:
        # Read-only: App holds the real Store, which satisfies
        # this narrower surface and every sibling mixin's.
        @property
        def store(self) -> GuideStore: ...
