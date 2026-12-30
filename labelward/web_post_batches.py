"""Import/batch/item/assignment POST actions, composed by action
family; behavior unchanged."""

from .web_post_batches_lifecycle import HandlerPostBatchesLifecycleMixin
from .web_post_batches_quality import HandlerPostBatchesQualityMixin
from .web_post_batches_setup import HandlerPostBatchesSetupMixin
from .web_post_types import PostContext


class HandlerPostBatchesMixin(
    HandlerPostBatchesSetupMixin,
    HandlerPostBatchesQualityMixin,
    HandlerPostBatchesLifecycleMixin,
):
    def _post_batches(self, ctx: PostContext) -> str | tuple[int, bytes] | None:
        for handler in (
            self._post_batches_setup,
            self._post_batches_quality,
            self._post_batches_lifecycle,
        ):
            result = handler(ctx)
            if result is not None:
                return result
        return None
