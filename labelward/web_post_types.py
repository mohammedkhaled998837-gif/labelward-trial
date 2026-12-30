"""Types for the POST action mixins: the context web.py hands them."""

from collections.abc import Callable
from typing import Protocol

from .pages.batches_item_types import CorrectionPreview
from .store import Store
from .store_batches_types import ItemRow
from .store_common import Annotation, StoreError
from .store_work_submit import AssignmentRow
from .web_http import Fields, Files


class PostApp(Protocol):
    """The app surface the POST actions use (App in web.py)."""

    def do_import(self, fields: Fields, files: Files) -> str: ...

    def parse_boxes(self, text: str | None) -> list[Annotation]: ...

    def correction_preview_page(
        self, preview: CorrectionPreview, fields: dict[str, str]
    ) -> bytes: ...


class PostContext(Protocol):
    """What Handler._post in web.py passes to each POST group.

    The need_* helpers raise StoreError naming the missing record;
    need_item/need_assignment also return the row they found.
    """

    # Read-only: web.py hands over its dataclass context, whose
    # app/field members are narrower than this surface.
    @property
    def app(self) -> PostApp: ...

    @property
    def store(self) -> Store: ...

    @property
    def path(self) -> str: ...

    @property
    def fields(self) -> Fields: ...

    @property
    def files(self) -> Files: ...

    @property
    def field(self) -> Callable[[str], str]: ...

    @property
    def need_batch(self) -> Callable[[int], None]: ...

    @property
    def need_item(self) -> Callable[[int], ItemRow]: ...

    @property
    def need_assignment(self) -> Callable[[int], AssignmentRow]: ...

    @property
    def need_labeler(self) -> Callable[[int], None]: ...

    @property
    def need_name(self) -> Callable[[str, str], None]: ...

    @property
    def int_field(self) -> Callable[[str, str], int]: ...


def checkbox(fields: Fields, name: str, label: str) -> bool:
    """Read a confirmation checkbox as typed.

    The form sends ``1`` ticked and omits the field unticked. Any
    other typed value (``0``, ``no``, ...) is the opposite of a
    confirmation, so it is refused naming the field and the typed
    value instead of silently confirming.
    """
    values = fields.get(name) or []
    if not values:
        return False
    if values == ["1"]:
        return True
    typed = ", ".join(repr(value) for value in values)
    raise StoreError(
        f"{label} ({name}) was typed as {typed}, which is not a "
        "confirmation; tick the box to confirm or leave it unticked, "
        "and nothing was saved"
    )
