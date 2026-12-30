"""Assignment load per labeler against target shares the lead enters.

Standing assignments are pending, submitted, and rework work;
cancelled assignments are named beside the total and never count
as load, and gold and excluded tasks never enter (the caller
passes real counts only). There is no default target and no
sourced fair share: the lead writes one ``labeler=percent`` line
per labeler, the percents must sum to 100, and only then are
expected counts and deltas shown or exported. An assigned
labeler with no target line and a targeted labeler with no
assignments both stay visible; a target naming nobody on the
roster is refused by name rather than inventing a person.
"""

import io
from decimal import Decimal, InvalidOperation
from typing import TypedDict

from .csv_writer import csv_writer
from .store_common import StoreError, _csv_cell
from .store_wages_money import exact_decimal_text, exact_sum

HUNDRED = Decimal(100)


class FairnessRow(TypedDict):
    """One labeler: standing load/share and, if entered, target."""

    labeler: str
    assigned: int
    actual_share_percent: Decimal | None
    target_percent: Decimal | None
    expected_count: Decimal | None
    delta_count: Decimal | None
    delta_percent_points: Decimal | None


class FairnessReport(TypedDict):
    """Standing total, cancelled beside it, and per-labeler rows."""

    standing_total: int
    cancelled_assignments: int
    targets_entered: bool
    herfindahl: Decimal | None
    gini: Decimal | None
    theil_t: Decimal | None
    theil_l: Decimal | None
    hoover_index: Decimal | None
    coefficient_of_variation: Decimal | None
    atkinson_index: Decimal | None
    jain_fairness_index: Decimal | None
    busiest_to_least_ratio: Decimal | None
    median_assigned: Decimal | None
    total_variation_percent_points: Decimal | None
    rows: list[FairnessRow]


def parse_fairness_targets(
    text: str | None, roster: list[str]
) -> dict[str, Decimal] | None:
    """The lead's target percents by roster name, or a refusal.

    Absence is not an error: the screen shows actual shares and
    asks. A malformed line, a labeler written twice, a percent
    outside 0..100, a name nobody on the roster carries, or a
    sum other than 100 is refused by name.
    """
    if text is None or not text.strip():
        return None
    by_folded: dict[str, list[str]] = {}
    for roster_name in roster:
        by_folded.setdefault(roster_name.casefold(), []).append(roster_name)
    targets: dict[str, Decimal] = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        # Split from the right: a labeler name may itself
        # contain "=", and the percent is the last field.
        name, sep, value = line.rpartition("=")
        name = name.strip()
        if not sep or not name:
            raise StoreError(
                f"target line {line!r} is not labeler=percent; "
                "nothing was compared or exported"
            )
        # Names are unique as written, so "Mona" and "MONA" can be
        # two labelers: an exact spelling names its own person,
        # and a folded spelling is used only when it folds to one
        # roster name. An ambiguous folded spelling is refused
        # rather than given to either namesake.
        if name in roster:
            canonical = name
        else:
            folded = by_folded.get(name.casefold(), [])
            if len(folded) > 1:
                raise StoreError(
                    f"target names {name!r}, which matches more than "
                    "one labeler on the roster when case is folded; "
                    "write the name as it stands; nothing was "
                    "compared or exported"
                )
            if not folded:
                raise StoreError(
                    f"target names {name!r}, who is not a labeler on "
                    "the roster; nothing was compared or exported"
                )
            canonical = folded[0]
        if canonical in targets:
            raise StoreError(
                f"target for {canonical!r} is written twice; "
                "nothing was compared or exported"
            )
        try:
            percent = Decimal(value.strip())
        except InvalidOperation:
            raise StoreError(
                f"target percent for {canonical!r} is "
                f"{value.strip()!r}, not a number; nothing was "
                "compared or exported"
            ) from None
        if not percent.is_finite() or percent < 0 or percent > HUNDRED:
            raise StoreError(
                f"target percent for {canonical!r} is {percent}, "
                "outside 0 to 100; nothing was compared or exported"
            )
        targets[canonical] = percent
    total = exact_sum(targets.values())
    if total != HUNDRED:
        raise StoreError(
            f"target percents sum to {total}, not 100; nothing was compared or exported"
        )
    return targets


def fairness_report(
    counts: dict[str, int],
    cancelled: int,
    targets: dict[str, Decimal] | None,
) -> FairnessReport:
    """Standing load/shares, compared only if targets were entered.

    Actual share is undefined, never 0, when the batch has no
    standing assignments at all.
    """
    total = sum(counts.values())
    names = sorted(
        set(counts) | set(targets or {}),
        key=lambda name: (-counts.get(name, 0), name.casefold()),
    )
    rows: list[FairnessRow] = []
    for name in names:
        assigned = counts.get(name, 0)
        share = Decimal(assigned) * HUNDRED / Decimal(total) if total else None
        target = targets.get(name) if targets is not None else None
        expected = target * Decimal(total) / HUNDRED if target is not None else None
        rows.append(
            {
                "labeler": name,
                "assigned": assigned,
                "actual_share_percent": share,
                "target_percent": target,
                "expected_count": expected,
                "delta_count": (
                    Decimal(assigned) - expected if expected is not None else None
                ),
                "delta_percent_points": (
                    share - target if share is not None and target is not None else None
                ),
            }
        )
    total_variation: Decimal | None = None
    if (
        total
        and targets is not None
        and all(row["delta_percent_points"] is not None for row in rows)
    ):
        # Total variation distance: half the L1 distance between
        # the actual and entered target distributions. A row
        # without an entered target makes it undefined above:
        # an omitted target is never silently treated as 0.
        total_variation = sum(
            (
                abs(row["delta_percent_points"])
                for row in rows
                if row["delta_percent_points"] is not None
            ),
            Decimal(0),
        ) / Decimal(2)
    # Herfindahl concentration: sum of squared actual shares
    # (shares as fractions, so 0..1), as in the Herfindahl-
    # Hirschman index (https://www.justice.gov/atr/
    # herfindahl-hirschman-index). Undefined, never 0, with no
    # standing assignments; no concentration band is imposed.
    herfindahl: Decimal | None = None
    if total:
        herfindahl = sum(
            ((Decimal(row["assigned"]) / Decimal(total)) ** 2 for row in rows),
            Decimal(0),
        )
    # Gini coefficient of the standing counts over the rows shown
    # (assigned or targeted labelers): the average of all pairwise
    # absolute differences normalized by twice the mean, as the
    # World Bank defines the Gini index
    # (https://databank.worldbank.org/metadataglossary/
    # world-development-indicators/series/SI.POV.GINI), so
    # G = sum_ij |xi-xj| / (2 * n * total). Sorted counts give the
    # exact integer numerator sum (2i-n-1)*x_i over i=1..n, divided
    # by n*total. 0 is perfect equality (a real value); undefined,
    # never 0, with no standing assignments; no band is imposed.
    gini: Decimal | None = None
    if total and rows:
        ordered = sorted(row["assigned"] for row in rows)
        n = len(ordered)
        numerator = sum(
            (2 * (index + 1) - n - 1) * count for index, count in enumerate(ordered)
        )
        gini = Decimal(numerator) / Decimal(n * total)
    # Theil T inequality of the standing counts over the rows
    # shown: T = sum s_i * ln(n * s_i), s_i the actual share as a
    # fraction and n the row count, after Theil (1967),
    # Economics and Information Theory
    # (https://en.wikipedia.org/wiki/Theil_index). A zero-count
    # row contributes 0 (the limit of s*ln(n*s) as s -> 0). 0 is
    # perfect equality (a real value); one row carrying all gives
    # ln(n); undefined, never 0, with no standing assignments; no
    # fair/unfair band is imposed.
    theil_t: Decimal | None = None
    if total and rows:
        n_rows = len(rows)
        theil_t = sum(
            (
                (Decimal(row["assigned"]) / Decimal(total))
                * (Decimal(row["assigned"] * n_rows) / Decimal(total)).ln()
                for row in rows
                if row["assigned"]
            ),
            Decimal(0),
        )
    # Theil L (mean log deviation) of the standing counts over
    # the rows shown: L = (1/n) * sum ln(mean / count), the
    # second Theil measure beside Theil T, after Theil (1967),
    # Economics and Information Theory
    # (https://en.wikipedia.org/wiki/Theil_index). 0 is perfect
    # equality (a real value); a zero-count row makes
    # ln(mean / 0) undefined, so the index is undefined then,
    # never a large invented number; undefined, never 0, with
    # no standing assignments; no fair/unfair band is imposed.
    theil_l: Decimal | None = None
    if total and rows and all(row["assigned"] for row in rows):
        mean = Decimal(total) / Decimal(len(rows))
        theil_l = sum(
            ((mean / Decimal(row["assigned"])).ln() for row in rows),
            Decimal(0),
        ) / Decimal(len(rows))
    # Hoover index of the standing counts over the rows shown:
    # half the sum of |share - 1/n|, the share of assignments
    # that would have to move for equal load, after Hoover
    # (1936), The measurement of industrial localization,
    # Review of Economics and Statistics 18, 162-171
    # (https://en.wikipedia.org/wiki/Hoover_index). Computed
    # exactly as sum |n*x_i - total| / (2 * n * total). 0 is
    # perfect equality (a real value); one row carrying all
    # gives (n-1)/n; undefined, never 0, with no standing
    # assignments; no fair/unfair band is imposed.
    hoover_index: Decimal | None = None
    if total and rows:
        n_rows = len(rows)
        hoover_index = Decimal(
            sum(abs(n_rows * row["assigned"] - total) for row in rows)
        ) / Decimal(2 * n_rows * total)
    # Coefficient of variation of the standing counts over the
    # rows shown: population standard deviation divided by the
    # mean, the relative spread Pearson (1896), Mathematical
    # contributions to the theory of evolution, Philosophical
    # Transactions of the Royal Society A 187, 253-318
    # (https://en.wikipedia.org/wiki/Coefficient_of_variation).
    # Computed exactly as sqrt(n*sum(x^2) - total^2) / total.
    # 0 is perfect equality (a real value); one row carrying all
    # among two gives 1; undefined, never 0, with no standing
    # assignments; no fair/unfair band is imposed.
    coefficient_of_variation: Decimal | None = None
    if total and rows:
        n_rows = len(rows)
        coefficient_of_variation = Decimal(
            n_rows * sum(row["assigned"] ** 2 for row in rows) - total**2
        ).sqrt() / Decimal(total)
    # Atkinson index of the standing counts over the rows shown
    # at inequality aversion epsilon = 1, named wherever the
    # value appears because the index needs that parameter:
    # the equally distributed equivalent is then the geometric
    # mean, so A = 1 - geometric mean / arithmetic mean, after
    # Atkinson (1970), On the measurement of inequality,
    # Journal of Economic Theory 2, 244-263
    # (https://en.wikipedia.org/wiki/Atkinson_index). 0 is
    # perfect equality (a real value); a zero-count row makes
    # the geometric mean 0, so A is exactly 1; undefined, never
    # 0, with no standing assignments; no fair/unfair band is
    # imposed.
    atkinson_index: Decimal | None = None
    if total and rows:
        if any(row["assigned"] == 0 for row in rows):
            atkinson_index = Decimal(1)
        else:
            mean_log = sum(
                (Decimal(row["assigned"]).ln() for row in rows), Decimal(0)
            ) / Decimal(len(rows))
            atkinson_index = Decimal(1) - mean_log.exp() / (
                Decimal(total) / Decimal(len(rows))
            )
    # Jain's fairness index of the standing counts over the rows
    # shown: (sum x)^2 / (n * sum x^2), after Jain, Chiu & Hawe
    # (1984), A Quantitative Measure of Fairness and
    # Discrimination for Resource Allocation in Shared Computer
    # Systems, DEC-TR-301
    # (https://en.wikipedia.org/wiki/Fairness_measure). 1 is
    # perfect equality (a real value); one row carrying all
    # gives the 1/n floor; undefined, never 0, with no standing
    # assignments; no fair/unfair band is imposed.
    jain_fairness_index: Decimal | None = None
    if total and rows:
        jain_fairness_index = Decimal(total**2) / Decimal(
            len(rows) * sum(row["assigned"] ** 2 for row in rows)
        )
    # Busiest-to-least load ratio of the standing counts over
    # the rows shown: the largest count divided by the smallest,
    # so the leader reads directly how many times the least
    # loaded labeler's load the busiest carries, beside Jain's
    # index above. 1 is perfect equality (a real value); a
    # zero-count row makes the division undefined, never a
    # large invented number; undefined, never 0, with no
    # standing assignments; no fair/unfair band is imposed.
    busiest_to_least_ratio: Decimal | None = None
    if total and rows and all(row["assigned"] for row in rows):
        busiest_to_least_ratio = Decimal(
            max(row["assigned"] for row in rows)
        ) / Decimal(min(row["assigned"] for row in rows))
    # Median standing assignments per labeler over the rows
    # shown: the middle count, or the mean of the two middle
    # counts for an even number of rows, after NIST/SEMATECH
    # e-Handbook 1.3.5.1
    # (https://www.itl.nist.gov/div898/handbook/eda/section3/
    # eda351.htm). A zero-count row still counts as a row, so
    # counts 7 and 0 give median 3.50; undefined, never 0,
    # with no standing assignments; no typical-load target is
    # imposed.
    median_assigned: Decimal | None = None
    if total and rows:
        ordered = sorted(row["assigned"] for row in rows)
        middle = len(ordered) // 2
        if len(ordered) % 2:
            median_assigned = Decimal(ordered[middle])
        else:
            median_assigned = Decimal(ordered[middle - 1] + ordered[middle]) / 2
    return {
        "standing_total": total,
        "cancelled_assignments": cancelled,
        "targets_entered": targets is not None,
        "herfindahl": herfindahl,
        "gini": gini,
        "theil_t": theil_t,
        "theil_l": theil_l,
        "hoover_index": hoover_index,
        "coefficient_of_variation": coefficient_of_variation,
        "atkinson_index": atkinson_index,
        "jain_fairness_index": jain_fairness_index,
        "busiest_to_least_ratio": busiest_to_least_ratio,
        "median_assigned": median_assigned,
        "total_variation_percent_points": total_variation,
        "rows": rows,
    }


def _fmt(value: Decimal | None) -> str:
    return "" if value is None else f"{value:.4f}"


def fairness_csv(report: FairnessReport) -> str:
    """The comparison as CSV; refuses without entered targets."""
    if not report["targets_entered"]:
        raise StoreError(
            "enter target shares first (labeler=percent lines "
            "summing to 100); there is no default and nothing "
            "was exported"
        )
    out = io.StringIO()
    writer = csv_writer(out, lineterminator="\n")
    writer.writerow(
        [
            "labeler",
            "standing_assignments",
            "assigned",
            "actual_share_percent",
            "target_percent",
            "expected_count",
            "delta_count",
            "delta_percent_points",
            "herfindahl",
            "effective_labelers",
            "gini",
            "theil_t",
            "theil_l",
            "hoover_index",
            "coefficient_of_variation",
            "atkinson_index",
            "jain_fairness_index",
            "busiest_to_least_ratio",
            "median_assigned",
            "total_variation_percent_points",
        ]
    )
    for row in report["rows"]:
        writer.writerow(
            [
                _csv_cell(row["labeler"]),
                report["standing_total"],
                row["assigned"],
                _fmt(row["actual_share_percent"])
                if row["actual_share_percent"] is not None
                else "undefined",
                exact_decimal_text(row["target_percent"])
                if row["target_percent"] is not None
                else "",
                _fmt(row["expected_count"]),
                _fmt(row["delta_count"]),
                _fmt(row["delta_percent_points"]),
                _fmt(report["herfindahl"])
                if report["herfindahl"] is not None
                else "undefined",
                _fmt(Decimal(1) / report["herfindahl"])
                if report["herfindahl"]
                else "undefined",
                _fmt(report["gini"]) if report["gini"] is not None else "undefined",
                _fmt(report["theil_t"])
                if report["theil_t"] is not None
                else "undefined",
                _fmt(report["theil_l"])
                if report["theil_l"] is not None
                else "undefined",
                _fmt(report["hoover_index"])
                if report["hoover_index"] is not None
                else "undefined",
                _fmt(report["coefficient_of_variation"])
                if report["coefficient_of_variation"] is not None
                else "undefined",
                _fmt(report["atkinson_index"])
                if report["atkinson_index"] is not None
                else "undefined",
                _fmt(report["jain_fairness_index"])
                if report["jain_fairness_index"] is not None
                else "undefined",
                _fmt(report["busiest_to_least_ratio"])
                if report["busiest_to_least_ratio"] is not None
                else "undefined",
                _fmt(report["median_assigned"])
                if report["median_assigned"] is not None
                else "undefined",
                _fmt(report["total_variation_percent_points"])
                if report["total_variation_percent_points"] is not None
                else "undefined",
            ]
        )
    return out.getvalue()
