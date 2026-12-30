"""Reproducible train/validation/test allocation.

The QA lead declares the three shares, the seed, and whether the
split is stratified by final label; nothing here assumes a share,
a seed, or a stratification choice. Counts use the largest-
remainder method so they always sum to the population: each split
gets floor(population * share / 100), and the leftover tasks go to
the largest fractional remainders, ties in train, validation, test
order. Stratified, the same allocation runs inside each final
label, so stratified totals may differ slightly from the global
shares. Which tasks land where is decided by SHA-256 of
``seed:batch_id:external_id`` ascending, the same declared method
as the review sample, so the same declared inputs on the same
population reproduce the same assignment.
"""

import hashlib
from decimal import Decimal, InvalidOperation

from .store_common import StoreError
from .store_wages_money import exact_sum

SPLIT_NAMES = ("train", "validation", "test")


def parse_shares(
    train_text: str, validation_text: str, test_text: str
) -> tuple[Decimal, Decimal, Decimal]:
    shares: list[Decimal] = []
    for name, text in zip(
        SPLIT_NAMES, (train_text, validation_text, test_text), strict=True
    ):
        cleaned = text.strip()
        if not cleaned:
            raise StoreError(f"{name} share is blank; write the percent you declare")
        try:
            value = Decimal(cleaned)
        except InvalidOperation:
            raise StoreError(f"{name} share {text!r} is not a percent number") from None
        if not value.is_finite() or value < 0 or value > 100:
            raise StoreError(f"{name} share {text!r} is outside 0 to 100 percent")
        shares.append(value)
    total = exact_sum(shares)
    if total != 100:
        raise StoreError(
            f"shares add up to {total} percent, not 100; "
            "adjust train, validation, and test"
        )
    return shares[0], shares[1], shares[2]


def allocate(population: int, shares: tuple[Decimal, Decimal, Decimal]) -> list[int]:
    """Largest-remainder counts for one population, summing exactly."""
    exact = [Decimal(population) * share / 100 for share in shares]
    counts = [int(value) for value in exact]
    leftover = population - sum(counts)
    order = sorted(range(3), key=lambda index: (-(exact[index] - counts[index]), index))
    for index in order[:leftover]:
        counts[index] += 1
    return counts


def hash_order(seed: str, batch_id: int, external_ids: list[str]) -> list[str]:
    return sorted(
        external_ids,
        key=lambda external_id: hashlib.sha256(
            f"{seed}:{batch_id}:{external_id}".encode()
        ).hexdigest(),
    )


def assign(
    seed: str,
    batch_id: int,
    labelled: list[tuple[str, str]],
    shares: tuple[Decimal, Decimal, Decimal],
    stratified: bool,
) -> dict[str, str]:
    """Map external_id -> split name for (external_id, label) pairs."""
    result: dict[str, str] = {}
    if stratified:
        groups: dict[str, list[str]] = {}
        for external_id, label in labelled:
            groups.setdefault(label, []).append(external_id)
        populations = [groups[label] for label in sorted(groups)]
    else:
        populations = [[external_id for external_id, _ in labelled]]
    for population in populations:
        ordered = hash_order(seed, batch_id, population)
        counts = allocate(len(ordered), shares)
        start = 0
        for name, count in zip(SPLIT_NAMES, counts, strict=True):
            for external_id in ordered[start : start + count]:
                result[external_id] = name
            start += count
    return result
