"""Projects and year archives for the store: composition of the
project mixins."""

from .store_projects_archive import StoreProjectsArchiveMixin
from .store_projects_archive_drill import StoreProjectsArchiveDrillMixin
from .store_projects_delete import StoreProjectsDeleteMixin
from .store_projects_manage import StoreProjectsManageMixin


class StoreProjectsMixin(
    StoreProjectsManageMixin,
    StoreProjectsArchiveMixin,
    StoreProjectsArchiveDrillMixin,
    StoreProjectsDeleteMixin,
):
    """All StoreProjectsMixin methods, composed by domain."""
