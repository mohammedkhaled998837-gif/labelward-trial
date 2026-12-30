"""The app and store surfaces GET routing uses (App in web.py)."""

from typing import Protocol

from .web_get_types_app_batch import _GetAppBatch
from .web_get_types_app_core import _GetAppCore
from .web_get_types_app_ops import _GetAppOps
from .web_get_types_store import _GetStore as _GetStore
from .web_http import _App as _HttpApp


class _GetApp(_GetAppCore, _GetAppOps, _GetAppBatch, _HttpApp, Protocol):
    """The app surface GET routing uses (App in web.py)."""
