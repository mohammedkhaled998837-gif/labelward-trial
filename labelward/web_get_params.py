"""Link parameters each GET page reads, by route family."""

import re
import unicodedata

# The link parameters each user page reads, beside msg/err which
# every page reads for its banner. A name outside this set is a
# typo the page would otherwise ignore in silence, showing the
# default period or list as if that were what was asked.
_PAGE_PARAMETERS_OVERVIEW: dict[str, frozenset[str]] = {
    "/": frozenset(),
    "/batches/print": frozenset(),
    "/batches.csv": frozenset(),
    "/batches/deleted/print": frozenset(),
    "/batches/deleted.csv": frozenset(),
    "/dashboard/print": frozenset(),
    "/dashboard.csv": frozenset(),
    "/import-reports/print": frozenset(),
    "/import-reports.csv": frozenset(),
    "/labelers": frozenset(),
    "/labelers.csv": frozenset(),
    "/labelers/print": frozenset(),
    "/labelers/merges.csv": frozenset(),
    "/labelers/merges/print": frozenset(),
    "/labelers/name-swaps.csv": frozenset(),
    "/labelers/name-swaps/print": frozenset(),
    "/labelers/status-history.csv": frozenset(),
    "/labelers/status-history/print": frozenset(),
    "/month": frozenset({"start", "end"}),
    "/month/report.md": frozenset({"start", "end"}),
    "/month/report.json": frozenset({"start", "end"}),
    "/month/print": frozenset({"start", "end"}),
    "/month.csv": frozenset({"start", "end"}),
    "/month/corrections/print": frozenset({"start", "end"}),
    "/month/corrections.csv": frozenset({"start", "end"}),
    "/month/pooled/print": frozenset({"start", "end"}),
    "/month/pooled.csv": frozenset({"start", "end"}),
    "/periods": frozenset({"level", "period"}),
    "/periods/print": frozenset({"level", "period"}),
    "/periods.csv": frozenset({"level", "period"}),
    "/periods/fiscal/print": frozenset(),
    "/periods/fiscal.csv": frozenset(),
    "/periods/archive-decisions/print": frozenset(),
    "/periods/archive-decisions.csv": frozenset(),
    "/calibration/decisions/print": frozenset(),
    "/calibration/decisions.csv": frozenset(),
}
_PAGE_PARAMETERS_OPERATIONS: dict[str, frozenset[str]] = {
    "/projects": frozenset(),
    "/projects.csv": frozenset(),
    "/projects/print": frozenset(),
    "/projects/history.csv": frozenset(),
    "/projects/history/print": frozenset(),
    "/import": frozenset(),
    "/import/print": frozenset(),
    "/import.csv": frozenset(),
    "/instructions": frozenset(),
    "/instructions/print": frozenset(),
    "/instructions.csv": frozenset(),
    "/instructions/decisions/print": frozenset(),
    "/instructions/decisions.csv": frozenset(),
    "/client-feedback/decisions/print": frozenset(),
    "/client-feedback/decisions.csv": frozenset(),
    "/quality-gate/decisions/print": frozenset(),
    "/quality-gate/decisions.csv": frozenset(),
    "/span-review/decisions/print": frozenset(),
    "/span-review/decisions.csv": frozenset(),
    "/errors": frozenset(),
    "/errors/print": frozenset(),
    "/errors.csv": frozenset(),
    "/errors/categories/print": frozenset(),
    "/errors/categories.csv": frozenset(),
    "/errors/cause-decisions/print": frozenset(),
    "/errors/cause-decisions.csv": frozenset(),
    "/errors/category-changes/print": frozenset(),
    "/errors/category-changes.csv": frozenset(),
    "/training": frozenset(),
    "/training/print": frozenset(),
    "/training.csv": frozenset(),
    "/training/decisions/print": frozenset(),
    "/training/decisions.csv": frozenset(),
    "/backup": frozenset({"folder"}),
    "/backup/print": frozenset({"folder"}),
    "/backup.csv": frozenset({"folder"}),
    "/backup/decisions/print": frozenset(),
    "/backup/decisions.csv": frozenset(),
}
_PAGE_PARAMETERS_REGISTERS: dict[str, frozenset[str]] = {
    "/wages": frozenset(),
    "/wages/print": frozenset(),
    "/wages.csv": frozenset(),
    "/wages/decisions/print": frozenset(),
    "/wages/decisions.csv": frozenset(),
    "/wages/entry-decisions/print": frozenset(),
    "/wages/entry-decisions.csv": frozenset(),
    "/quiz": frozenset(),
    "/quiz/print": frozenset(),
    "/quiz.csv": frozenset(),
    "/quiz/decisions/print": frozenset(),
    "/quiz/decisions.csv": frozenset(),
    "/handover": frozenset(),
    "/handover.csv": frozenset(),
    "/handover/print": frozenset(),
    "/handover/open-items/print": frozenset(),
    "/handover/open-items.csv": frozenset(),
    "/handover/decisions/print": frozenset(),
    "/handover/decisions.csv": frozenset(),
    "/item-notes": frozenset(),
    "/item-notes.csv": frozenset(),
    "/item-notes/print": frozenset(),
    "/item-notes/decisions/print": frozenset(),
    "/item-notes/decisions.csv": frozenset(),
    "/guideline/decisions/print": frozenset(),
    "/guideline/decisions.csv": frozenset(),
    "/send-back-decisions/print": frozenset(),
    "/send-back-decisions.csv": frozenset(),
    "/exclusion-decisions/print": frozenset(),
    "/exclusion-decisions.csv": frozenset(),
    "/withdrawn-label-decisions/print": frozenset(),
    "/withdrawn-label-decisions.csv": frozenset(),
    "/gold-decisions/print": frozenset(),
    "/gold-decisions.csv": frozenset(),
    "/all-gold-tasks/print": frozenset(),
    "/all-gold-tasks.csv": frozenset(),
    "/rework-note-decisions/print": frozenset(),
    "/rework-note-decisions.csv": frozenset(),
    "/quality-bar-decisions/print": frozenset(),
    "/quality-bar-decisions.csv": frozenset(),
    "/instruction-attachment-decisions/print": frozenset(),
    "/instruction-attachment-decisions.csv": frozenset(),
    "/all-accepted-singles/print": frozenset(),
    "/all-accepted-singles.csv": frozenset(),
    "/all-events/print": frozenset(),
    "/all-events.csv": frozenset(),
    "/remaining-work/print": frozenset(),
    "/remaining-work.csv": frozenset(),
    "/all-adjudication-aging/print": frozenset({"as_of", "max_wait_days"}),
    "/all-adjudication-aging.csv": frozenset({"as_of", "max_wait_days"}),
    "/all-deliveries/print": frozenset(),
    "/all-deliveries.csv": frozenset(),
    "/batch-identity-decisions/print": frozenset(),
    "/batch-identity-decisions.csv": frozenset(),
    "/review-verdict-decisions/print": frozenset(),
    "/review-verdict-decisions.csv": frozenset(),
    "/reassignment-decisions/print": frozenset(),
    "/reassignment-decisions.csv": frozenset(),
    "/sample-decisions/print": frozenset(),
    "/sample-decisions.csv": frozenset(),
    "/label-change-decisions/print": frozenset(),
    "/label-change-decisions.csv": frozenset(),
    "/batch-archive-decisions/print": frozenset(),
    "/batch-archive-decisions.csv": frozenset(),
    "/workload": frozenset({"from", "to"}),
    "/workload.csv": frozenset({"from", "to"}),
    "/workload/print": frozenset({"from", "to"}),
    "/labeler-load": frozenset({"capacities"}),
    "/labeler-load.csv": frozenset({"capacities"}),
    "/labeler-load/print": frozenset({"capacities"}),
    "/batch-compare": frozenset({"left", "right"}),
    "/batch-compare.csv": frozenset({"left", "right"}),
    "/batch-compare/print": frozenset({"left", "right"}),
}
_PAGE_PARAMETERS: dict[str, frozenset[str]] = {
    **_PAGE_PARAMETERS_OVERVIEW,
    **_PAGE_PARAMETERS_OPERATIONS,
    **_PAGE_PARAMETERS_REGISTERS,
}
_DETAIL_PATH = re.compile(
    r"/(?:period-report/\d+(?:\.(?:md|json|csv)|/print)|training/\d+(?:/print(?:\.csv)?)?|labeler/\d+(?:/print(?:\.csv)?|/queue(?:\.csv|/print))?"
    r"|import-report/\d+(?:\.csv|/print)?|batch/\d+(?:/(?:items(?:\.csv|/print)?|disagreements(?:\.csv|/print)?|deliver"
    r"|quality(?:\.csv|/print)?|boxes(?:\.csv|/print)?|triage(?:\.csv|/print)?|duplicates(?:\.csv|/print)?|balance(?:\.csv|/print)?"
    r"|confusion(?:\.csv|/print)?|pairs(?:\.csv|/print)?|fleiss(?:\.csv|/print)?"
    r"|label-agreement(?:\.csv|/print)?|adjudication-aging(?:\.csv|/print)?"
    r"|throughput(?:\.csv|/print)?"
    r"|time-outliers(?:\.csv|/print)?"
    r"|error-trend(?:\.csv|/print)?|gold(?:\.csv)?|gold-difficulty(?:\.csv|/print)?|gold-coverage(?:\.csv|/print)?|gold-print(?:\.csv)?"
    r"|split(?:\.csv|/print)?|assignment-fairness(?:\.csv|/print)?|delivery-checklist(?:\.csv|/print)?|delivery-print(?:\.csv)?|client-feedback(?:\.csv|/print)?|guideline-version(?:\.csv|/print)?|review-sla(?:\.csv|/print)?|archive(?:\.csv|/print)?|rework-queue(?:\.csv|/print)?|calibration(?:\.csv|/print)?|quality-gate(?:\.csv|/print)?|span-review(?:\.csv|/print)?"
    r"|summary-print(?:\.csv)?|instructions(?:\.csv|/print)|events(?:\.csv|/print)|final-corrections(?:\.csv|/print)|quality-bar(?:\.csv|/print)|deliveries(?:\.csv|/print)|label-set(?:\.csv|/print)|accepted-singles(?:\.csv|/print)|project(?:\.csv|/print)|name-history(?:\.csv|/print)|assignments(?:\.csv|/print)|removed-assignments(?:\.csv|/print)|withdrawn-labels(?:\.csv|/print)|reassigned-assignments(?:\.csv|/print)|exclusions(?:\.csv|/print)|adjudications(?:\.csv|/print)|undone-adjudications(?:\.csv|/print)|undone-acceptances(?:\.csv|/print)|acceptance-decisions(?:\.csv|/print)|cleared-verdicts(?:\.csv|/print)|review-verdicts(?:\.csv|/print)|rework-note-edits(?:\.csv|/print)|recalled-send-backs(?:\.csv|/print)|send-backs(?:\.csv|/print)|gold-tasks(?:\.csv|/print)|instructions-history(?:\.csv|/print)|restored-gold(?:\.csv|/print)|gold-events(?:\.csv|/print)|sample-cancellations(?:\.csv|/print)|sample-draws(?:\.csv|/print)|archive-history(?:\.csv|/print)"
    r"|drift(?:\.csv|/print)?|revisions(?:\.csv|/print)?|cost-per-task(?:\.csv|/print)?"
    r"|uncertainty(?:\.csv|/print)?"
    r"|capacity(?:\.csv|/print)?|review-sample(?:/\d+(?:\.csv|/print))?))?"
    r"|item/\d+(?:\.csv|/print|/history(?:\.csv|/print))?|assignment/\d+(?:\.csv|/print)?|delivery/\d+/download|wages/\d+(?:\.csv|/print|/payouts(?:\.csv|/print)|/corrections(?:\.csv|/print))?"
    r"|quiz/\d+(?:\.csv|/print)?|handover/\d+(?:\.csv|/print)?|payout/\d+(?:\.csv)?)"
)


def _unknown_query_error(path: str, query: dict[str, list[str]]) -> str | None:
    """Name a link parameter this page does not read, if any.

    Health, metrics, and unknown paths keep their own answers.
    A blank name is named blank and a control character in a name
    is named by its code, never shown invisibly.
    """
    if path in ("/health", "/metrics"):
        return None
    allowed = _PAGE_PARAMETERS.get(path)
    if allowed is None:
        if not _DETAIL_PATH.fullmatch(path):
            return None
        if re.fullmatch(r"/batch/\d+/(?:boxes|iou-review)(?:\.csv|/print)?", path):
            allowed = frozenset({"iou"})
        elif re.fullmatch(r"/batch/\d+/triage(?:\.csv|/print)?", path):
            allowed = frozenset({"order"})
        elif re.fullmatch(r"/batch/\d+/split(?:\.csv|/print)?", path):
            allowed = frozenset({"train", "validation", "test", "seed", "stratified"})
        elif re.fullmatch(r"/batch/\d+/capacity(?:\.csv|/print)?", path):
            allowed = frozenset({"start"}) | frozenset(
                name for name in query if re.fullmatch(r"rate_\d+", name)
            )
        elif re.fullmatch(r"/batch/\d+/duplicates(?:\.csv|/print)?", path):
            allowed = frozenset({"similarity"})
        elif re.fullmatch(r"/batch/\d+/balance(?:\.csv|/print)?", path) or re.fullmatch(
            r"/batch/\d+/assignment-fairness(?:\.csv|/print)?", path
        ):
            allowed = frozenset({"targets"})
        elif re.fullmatch(r"/batch/\d+/drift(?:\.csv|/print)?", path):
            allowed = frozenset({"other"})
        elif re.fullmatch(r"/batch/\d+/cost-per-task(?:\.csv|/print)?", path):
            allowed = frozenset({"statement"})
        elif re.fullmatch(r"/batch/\d+/uncertainty(?:\.csv|/print)?", path):
            allowed = frozenset({"threshold"})
        elif re.fullmatch(r"/batch/\d+/time-outliers(?:\.csv|/print)?", path):
            allowed = frozenset({"factor"})
        elif re.fullmatch(r"/batch/\d+/adjudication-aging(?:\.csv|/print)?", path):
            allowed = frozenset({"as_of", "max_wait_days"})
        else:
            allowed = frozenset()
    problems: list[str] = []
    for name in query:
        if name in allowed or name in ("msg", "err"):
            continue
        control = next(
            (
                char
                for char in name
                if char != "\t" and unicodedata.category(char) == "Cc"
            ),
            None,
        )
        if control is not None:
            problems.append(
                f"a parameter name containing control character U+{ord(control):04X}"
            )
        elif not name.strip(" \t"):
            problems.append("a blank parameter name")
        else:
            problems.append(f"parameter {name!r}")
    if not problems:
        return None
    return (
        "Request refused. This page does not read "
        + "; ".join(problems)
        + ", so nothing is shown rather than a period or list "
        "nobody asked for. Check the link for a mistyped "
        "parameter name."
    )
