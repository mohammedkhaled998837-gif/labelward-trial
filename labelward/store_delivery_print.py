"""Delivery note print storage (delivery_print.py), read-only."""

from typing import TYPE_CHECKING

from .delivery_print import (
    DeliveryPrintReport,
    delivery_print_csv,
    delivery_print_report,
)
from .store_common import StoreError
from .store_contract import StoreContract
from .store_delivery_types import DeliveryVersionRow


class StoreDeliveryPrintMixin(StoreContract):
    if TYPE_CHECKING:

        def list_delivery_versions(self, batch_id: int) -> list[DeliveryVersionRow]: ...

    def delivery_print(self, batch_id: int) -> DeliveryPrintReport:
        if self.get_batch(batch_id) is None:
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        return delivery_print_report(
            self.list_delivery_versions(batch_id),
            self.list_deliveries(batch_id),
        )

    def delivery_print_csv(self, batch_id: int) -> str:
        return delivery_print_csv(self.delivery_print(batch_id))
