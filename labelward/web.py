"""The local web screen; page methods live in pages/*.py."""

import socket
import sys
from collections.abc import Callable
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING, Protocol
from urllib.parse import unquote, urlparse

from .store import Store
from .store_batches_types import ItemRow
from .store_common import StoreError, check_no_control_chars, typed_id
from .store_work_submit import AssignmentRow
from .web_app import App
from .web_get import HandlerGetMixin
from .web_http import Fields, Files, HandlerHttpMixin
from .web_post_admin import HandlerPostAdminMixin
from .web_post_batches import HandlerPostBatchesMixin
from .web_post_ops import HandlerPostOpsMixin
from .web_post_types import PostContext as PostContextProtocol


class FieldFn(Protocol):
    """Reads one submitted field, stripped, or its default."""

    def __call__(self, name: str, default: str = "") -> str: ...


@dataclass
class PostContext:
    """What a POST action group receives: the request's fields and
    files plus the named-refusal helpers built for this request."""

    app: App
    store: Store
    path: str
    fields: Fields
    files: Files
    field: FieldFn
    need_batch: Callable[[int], None]
    need_item: Callable[[int], ItemRow]
    need_assignment: Callable[[int], AssignmentRow]
    need_labeler: Callable[[int], None]
    need_name: Callable[[str, str], None]
    int_field: Callable[[str, str], int]


# A POST action group answers with a redirect location, a
# (status, body) pair, or None when the path is not theirs.
PostResult = str | tuple[int, str | bytes] | None


def make_handler(app: App) -> type[BaseHTTPRequestHandler]:
    class Handler(
        HandlerGetMixin,
        HandlerHttpMixin,
        HandlerPostAdminMixin,
        HandlerPostBatchesMixin,
        HandlerPostOpsMixin,
        BaseHTTPRequestHandler,
    ):
        protocol_version = "HTTP/1.1"

        if TYPE_CHECKING:
            # Provided by the sibling POST mixins in the Handler
            # MRO; declared here with the context they receive.
            def _post_admin(
                self, ctx: PostContextProtocol
            ) -> str | tuple[int, bytes] | None: ...

            def _post_batches(
                self, ctx: PostContextProtocol
            ) -> str | tuple[int, bytes] | None: ...

            def _post_ops(
                self, ctx: PostContextProtocol
            ) -> str | tuple[int, bytes] | None: ...

        def _post(self, fields: Fields, files: Files) -> str | tuple[int, str | bytes]:
            store = app.store
            path = unquote(urlparse(self.path).path)

            def field(name: str, default: str = "") -> str:
                values = fields.get(name) or [default]
                # Read as typed before stripping: strip() would
                # silently drop whitespace control characters
                # (VT/FF/NEL) around the value, so the store guards
                # would never see them and the clean spelling would
                # save. Tab and line breaks stay allowed.
                check_no_control_chars(
                    values[0], f"the {name} field", allow_newlines=True
                )
                return values[0].strip()

            def need_batch(batch_id: int) -> None:
                if not store.get_batch(batch_id):
                    raise StoreError(f"batch {batch_id} not found; nothing was saved")

            def need_item(item_id: int) -> ItemRow:
                item = store.get_item(item_id)
                if not item:
                    raise StoreError(f"task {item_id} not found; nothing was saved")
                return item

            def need_assignment(assignment_id: int) -> AssignmentRow:
                assignment = store.get_assignment(assignment_id)
                if not assignment:
                    raise StoreError(
                        f"assignment {assignment_id} not found; nothing was saved"
                    )
                return assignment

            def need_labeler(labeler_id: int) -> None:
                if not store.get_labeler(labeler_id):
                    raise StoreError(
                        f"labeler {labeler_id} not found; nothing was saved"
                    )

            def need_name(value: str, what: str) -> None:
                if len(value) > 300:
                    raise StoreError(
                        f"{what} is {len(value)} characters; the "
                        "limit is 300; shorten it; nothing was saved"
                    )

            def int_field(name: str, what: str) -> int:
                # Raw value, not field(): its strip would silently
                # drop whitespace control characters around the id.
                values = fields.get(name) or [""]
                return typed_id(values[0], what)

            ctx = PostContext(
                app=app,
                store=store,
                path=path,
                fields=fields,
                files=files,
                field=field,
                need_batch=need_batch,
                need_item=need_item,
                need_assignment=need_assignment,
                need_labeler=need_labeler,
                need_name=need_name,
                int_field=int_field,
            )
            for group in (self._post_admin, self._post_batches, self._post_ops):
                location = group(ctx)
                if location is not None:
                    return location
            raise StoreError(f"unknown action {path}")

    Handler.app = app
    return Handler


class QuietDisconnectServer(ThreadingHTTPServer):
    # Set by make_server below.
    app: App

    def handle_error(
        self,
        request: socket.socket | tuple[bytes, socket.socket],
        client_address: tuple[str, int],
    ) -> None:
        # A client that disconnects before its request line has
        # even arrived is not a server error; name it in one
        # quiet line instead of socketserver's full traceback.
        # Anything else keeps the default traceback.
        if isinstance(sys.exc_info()[1], ConnectionError):
            print(
                "Labelward: a client disconnected before its "
                "request finished; that request ended there.",
                file=sys.stderr,
            )
            return
        super().handle_error(request, client_address)


def make_server(store: Store, host: str, port: int) -> QuietDisconnectServer:
    app = App(store, host, port)
    server = QuietDisconnectServer((host, port), make_handler(app))
    server.app = app
    if port == 0:
        app.port = server.server_address[1]
    return server
