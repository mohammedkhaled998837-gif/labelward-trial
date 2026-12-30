"""Random review sample of a batch's finals, with an error rate.

The QA lead declares the sample size, the seed (start number), and
the confidence level; nothing is chosen for them. The draw ranks
every task that has a final (excluded and unfinished tasks are not
in the population) by SHA-256 of "seed:batch_id:external_id" and
takes the first ``size`` -- the same declared seed and size on the
same population always redraw the same tasks, and the recipe is
shown on the screen so anyone can reproduce the draw.

The lead reviews each sampled task (correct or error, by name).
The error rate is errors / reviewed with a Wilson score interval
at the declared confidence level. Wilson (1927), Journal of the
American Statistical Association 22:209-212,
https://doi.org/10.1080/01621459.1927.10502953. The interval
treats the reviewed tasks as a binomial sample; no finite
population correction is applied, and the screen says so. When
every task in the population has been reviewed the rate is a
census, exact, and the interval collapses onto it.
"""

import hashlib

from .import_common_fields import required
from .store_common import (
    StoreError,
    annotations_text,
    check_name_length,
    now_iso,
    typed_id,
)
from .store_contract import StoreContract
from .store_review_sample_verdicts import _SAMPLE_SELECT as _SAMPLE_SELECT
from .store_review_sample_verdicts import WILSON_Z as WILSON_Z
from .store_review_sample_verdicts import ReviewSampleDetailRow as ReviewSampleDetailRow
from .store_review_sample_verdicts import ReviewSampleItemRow as ReviewSampleItemRow
from .store_review_sample_verdicts import ReviewSampleRow as ReviewSampleRow
from .store_review_sample_verdicts import (
    ReviewVerdictDecisionRow4013 as ReviewVerdictDecisionRow4013,
)
from .store_review_sample_verdicts import SampleDecisionRow4024 as SampleDecisionRow4024
from .store_review_sample_verdicts import StoreReviewSampleVerdictsMixin
from .store_review_sample_verdicts import _sample_row as _sample_row
from .store_review_sample_verdicts import wilson_interval as wilson_interval

# Two-sided standard-normal quantiles for the confidence levels the
# lead can declare.


class StoreReviewSampleMixin(StoreReviewSampleVerdictsMixin, StoreContract):
    def _population(self, batch_id: int) -> list[tuple[int, str, str]]:
        """(item_id, external_id, final_text) for every final task."""
        quality = self.quality(batch_id)
        population: list[tuple[int, str, str]] = []
        for state in quality["states"]:
            if state.get("exclusion") or not state["final"]:
                continue
            final = state["final"]
            final_text = final["label"] or annotations_text(final["annotations"])
            population.append(
                (state["item"]["id"], state["item"]["external_id"], final_text)
            )
        return population

    def review_population(self, batch_id: int) -> int:
        if not self.get_batch(batch_id):
            raise StoreError(f"batch {batch_id} not found; nothing was changed")
        return len(self._population(batch_id))

    def draw_review_sample(
        self,
        batch_id: int,
        size: str,
        seed: str,
        confidence: str,
        drawn_by: str,
    ) -> ReviewSampleRow:
        if not self.get_batch(batch_id):
            raise StoreError(f"batch {batch_id} not found; nothing was drawn")
        self._refuse_archived_batch(batch_id)
        actor = drawn_by.strip()
        if not actor:
            raise StoreError("who draws the sample is required; nothing was drawn")
        check_name_length(actor, "who draws the sample")
        size_n = typed_id(size, "sample size")
        seed_n = typed_id(seed, "sample seed (start number)")
        confidence_n = typed_id(confidence, "confidence level")
        if confidence_n not in WILSON_Z:
            raise StoreError(
                "confidence level must be 90, 95, or 99, got "
                f"{confidence!r}; nothing was drawn"
            )
        population = self._population(batch_id)
        if size_n < 1:
            raise StoreError(
                f"sample size must be at least 1, got {size_n}; nothing was drawn"
            )
        if size_n > len(population):
            raise StoreError(
                f"sample size {size_n} is larger than the population of "
                f"{len(population)} tasks with a final; nothing was drawn"
            )
        ranked = sorted(
            population,
            key=lambda entry: hashlib.sha256(
                f"{seed_n}:{batch_id}:{entry[1]}".encode()
            ).hexdigest(),
        )
        chosen = ranked[:size_n]
        with self.db:
            cursor = self.db.execute(
                "INSERT INTO review_samples (batch_id, size, seed, "
                "confidence, population, drawn_by, drawn_at, status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'active')",
                (
                    batch_id,
                    size_n,
                    seed_n,
                    confidence_n,
                    len(population),
                    actor,
                    now_iso(),
                ),
            )
            sample_id = int(cursor.lastrowid or 0)
            self.db.executemany(
                "INSERT INTO review_sample_items (sample_id, item_id, "
                "external_id, final_text) VALUES (?, ?, ?, ?)",
                [
                    (sample_id, item_id, external_id, final_text)
                    for item_id, external_id, final_text in chosen
                ],
            )
            self._event(
                batch_id,
                None,
                "review_sample_drawn",
                actor,
                f"sample {sample_id}: size {size_n} seed {seed_n} "
                f"confidence {confidence_n} population {len(population)}",
            )
        sample = self.get_review_sample(sample_id)
        return required(sample, "review sample just drawn")

    def list_review_samples(self, batch_id: int) -> list[ReviewSampleRow]:
        return [
            _sample_row(row)
            for row in self.db.execute(
                _SAMPLE_SELECT + "WHERE s.batch_id = ? ORDER BY s.id",
                (batch_id,),
            )
        ]

    def get_review_sample(self, sample_id: int) -> ReviewSampleDetailRow | None:
        row = self.db.execute(
            _SAMPLE_SELECT + "WHERE s.id = ?", (sample_id,)
        ).fetchone()
        if row is None:
            return None
        sample = _sample_row(row)
        items: list[ReviewSampleItemRow] = [
            {
                "item_id": int(item["item_id"]),
                "external_id": str(item["external_id"]),
                "text": item["text"],
                "image": item["image"],
                "final_text": str(item["final_text"]),
                "verdict": item["verdict"],
                "reviewer": item["reviewer"],
                "note": item["note"],
                "reviewed_at": item["reviewed_at"],
            }
            for item in self.db.execute(
                "SELECT i.*, t.text AS text, t.image AS image "
                "FROM review_sample_items i "
                "JOIN items t ON t.id = i.item_id "
                "WHERE i.sample_id = ? ORDER BY i.external_id",
                (sample_id,),
            )
        ]
        reviewed, errors = sample["reviewed"], sample["errors"]
        census = reviewed == sample["population"] and reviewed > 0
        rate: float | None = None
        low: float | None = None
        high: float | None = None
        if reviewed:
            rate = errors / reviewed
            if census:
                low = high = rate
            else:
                low, high = wilson_interval(errors, reviewed, sample["confidence"])
        return {
            **sample,
            "items": items,
            "error_rate": rate,
            "interval_low": low,
            "interval_high": high,
            "census": census,
        }

    def _active_sample(self, batch_id: int, sample_id: int) -> ReviewSampleRow:
        self._refuse_archived_batch(batch_id)
        row = self.db.execute(
            _SAMPLE_SELECT + "WHERE s.id = ? AND s.batch_id = ?",
            (sample_id, batch_id),
        ).fetchone()
        if row is None:
            raise StoreError(
                f"review sample {sample_id} not found in this batch; nothing was saved"
            )
        sample = _sample_row(row)
        if sample["status"] != "active":
            raise StoreError(
                f"review sample {sample_id} is cancelled; restore it "
                "before recording verdicts; nothing was saved"
            )
        return sample
