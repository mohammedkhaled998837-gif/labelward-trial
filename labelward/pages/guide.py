"""Guide screens (import, instructions, errors, training), composed
by screen family; behavior unchanged."""

from .guide_errors import GuideErrorsPagesMixin
from .guide_import import GuideImportPagesMixin
from .guide_instructions import GuideInstructionsPagesMixin
from .guide_training import GuideTrainingPagesMixin
from .guide_types import GuidePageContract


class GuidePagesMixin(
    GuideImportPagesMixin,
    GuideInstructionsPagesMixin,
    GuideErrorsPagesMixin,
    GuideTrainingPagesMixin,
    GuidePageContract,
):
    """All guide screen methods, composed by screen family."""
