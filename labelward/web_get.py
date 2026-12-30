"""GET routing split from web.py; behavior unchanged.

Route families live in web_get_routes_*.py, the link-parameter
table in web_get_params.py, and the app/store surfaces in
web_get_types*.py. Families run in the original route order;
the first one that handles the path wins.
"""

from urllib.parse import parse_qs, unquote, urlparse

from .web_get_params import _DETAIL_PATH as _DETAIL_PATH
from .web_get_params import _PAGE_PARAMETERS as _PAGE_PARAMETERS
from .web_get_params import _unknown_query_error
from .web_get_routes_batch_delivery import _WebGetRoutesBatchDeliveryMixin
from .web_get_routes_batch_gold import _WebGetRoutesBatchGoldMixin
from .web_get_routes_batch_history import _WebGetRoutesBatchHistoryMixin
from .web_get_routes_batch_quality import _WebGetRoutesBatchQualityMixin
from .web_get_routes_batch_records import _WebGetRoutesBatchRecordsMixin
from .web_get_routes_batch_review import _WebGetRoutesBatchReviewMixin
from .web_get_routes_decisions import _WebGetRoutesDecisionsMixin
from .web_get_routes_errors_training import _WebGetRoutesErrorsTrainingMixin
from .web_get_routes_operations import _WebGetRoutesOperationsMixin
from .web_get_routes_overview import _WebGetRoutesOverviewMixin
from .web_get_routes_workload_wages import _WebGetRoutesWorkloadWagesMixin
from .web_get_types import _GetApp as _GetApp
from .web_get_types import _GetStore as _GetStore


class HandlerGetMixin(
    _WebGetRoutesOverviewMixin,
    _WebGetRoutesWorkloadWagesMixin,
    _WebGetRoutesOperationsMixin,
    _WebGetRoutesDecisionsMixin,
    _WebGetRoutesErrorsTrainingMixin,
    _WebGetRoutesBatchQualityMixin,
    _WebGetRoutesBatchReviewMixin,
    _WebGetRoutesBatchDeliveryMixin,
    _WebGetRoutesBatchRecordsMixin,
    _WebGetRoutesBatchHistoryMixin,
    _WebGetRoutesBatchGoldMixin,
):
    # Set by make_handler/BaseHTTPRequestHandler in web.py; declared
    # here so the mixin's own contract is checked instead of assumed.
    app: _GetApp
    path: str

    def _get(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        # Blank values are read as typed: dropping ``level=`` would
        # silently replace the empty choice with the month default
        # and report a period nobody chose.
        query = parse_qs(parsed.query, keep_blank_values=True)
        unknown_error = _unknown_query_error(path, query)
        if unknown_error:
            return self._send(
                400, self.app.page("Bad request", "", error=unknown_error)
            )
        msg_values = query.get("msg")
        message = msg_values[0] if msg_values else None
        err_values = query.get("err")
        error = err_values[0] if err_values else None
        if self._web_get_routes_overview(path, query, message, error):
            return
        if self._web_get_routes_workload_wages(path, query, message, error):
            return
        if self._web_get_routes_operations(path, query, message, error):
            return
        if self._web_get_routes_decisions(path, query, message, error):
            return
        if self._web_get_routes_errors_training(path, query, message, error):
            return
        if self._web_get_routes_batch_quality(path, query, message, error):
            return
        if self._web_get_routes_batch_review(path, query, message, error):
            return
        if self._web_get_routes_batch_delivery(path, query, message, error):
            return
        if self._web_get_routes_batch_records(path, query, message, error):
            return
        if self._web_get_routes_batch_history(path, query, message, error):
            return
        if self._web_get_routes_batch_gold(path, query, message, error):
            return
        return self._send(404, self.app.page("Not found", ""))
