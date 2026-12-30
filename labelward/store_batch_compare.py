"""Batch compare storage: sides from the existing quality report."""

from .batch_compare import (
    CompareReport,
    CompareSide,
    adjudication_percent,
    agreement_percent,
    compare_csv,
    compare_report,
    final_percent,
    median_compare_compared_per_pair,
    open_rework_percent,
)
from .store_common import StoreError
from .store_contract import StoreContract


class StoreBatchCompareMixin(StoreContract):
    def _compare_side(self, batch_id: int) -> CompareSide:
        batch = self.get_batch(batch_id)
        if batch is None:
            raise StoreError(f"batch {batch_id} not found; nothing was compared")
        report = self.quality(batch_id)
        pairwise = report["pairwise"]
        kappa = pairwise[0]["kappa"] if len(pairwise) == 1 else None
        return {
            "batch_id": batch_id,
            "name": batch["name"],
            "tasks": report["items_total"],
            "agreed": report["raw_agreed"],
            "compared": report["raw_compared"],
            "agreement_percent": agreement_percent(
                report["raw_agreed"], report["raw_compared"]
            ),
            "kappa": kappa,
            "alpha": report["alpha"],
            "final": report["final_total"],
            "final_percent": final_percent(
                report["final_total"], report["items_total"]
            ),
            "no_final": sum(report["no_final_counts"].values()),
            "adjudications": len(report["adjudications"]),
            "adjudication_percent": adjudication_percent(
                len(report["adjudications"]), report["items_total"]
            ),
            "open_rework": len(report["open_rework"]),
            "open_rework_percent": open_rework_percent(
                len(report["open_rework"]), report["items_total"]
            ),
            "pairs": len(pairwise),
            "median_compare_compared_per_pair": (
                median_compare_compared_per_pair(pair["compared"] for pair in pairwise)
            ),
        }

    def batch_compare(self, left_id: int, right_id: int) -> CompareReport:
        if left_id == right_id:
            raise StoreError(
                f"left and right are the same batch {left_id}; "
                "choose two different batches, nothing was compared"
            )
        return compare_report(self._compare_side(left_id), self._compare_side(right_id))

    def batch_compare_csv(self, left_id: int, right_id: int) -> str:
        return compare_csv(self.batch_compare(left_id, right_id))
