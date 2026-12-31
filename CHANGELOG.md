# Changelog

All notable changes to Labelward are recorded here. The format is
based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and releases are tagged `vMAJOR.MINOR.PATCH`.

## [Unreleased]

## [0.2.0] - 2026-12-31

### Added

- Hours and pay: wage statements per period with the rate and
  currency recorded on each line, payout batches that copy only
  growth, bank returns that keep the returned reference and date,
  and one transfer paying many lines while a returned reference
  pays none.
- Shift handover, guideline versions with acknowledgement, a
  guideline quiz, calibration, review samples and packets, span
  review, and a delivery checklist.
- Structured JSON logs and Prometheus metrics; the only runtime
  libraries are structlog and prometheus-client.
- A morning list on the home page naming what still needs the
  lead: overdue and missing work, open rework, disagreements
  awaiting adjudication, unanswered questions, and statements
  awaiting payout, each until its outcome is recorded.

### Fixed

- Pay corrected downward after it was paid is deducted as a dated line
  from that person's next payout, and paid back the same way when the
  correction is undone. The paid batch and its month do not move.
- A copied month total stays as issued; a later correction shows
  as its own difference and never rewrites a closed month.
- Work dated tomorrow is refused by name, and pending work cannot
  wait on, be restored for, or be answered by a labeler who left.
- A labeler with no joined date reads "joined date not recorded",
  never the record timestamp; a labeler who joined after the
  period is named on the wage statement.
- An unexpected error page shows a generic sentence and a
  reference; the full error text and the same reference are in
  the log only.

## [0.1.0] - 2026-12-29

### Added

- Import a labeling batch from CSV, a Label Studio export, or COCO,
  with every row error named by line or record and nothing imported
  silently.
- Assign work with a double-labeled subset chosen by the lead, see
  agreement, Cohen's kappa, and Krippendorff's alpha with their
  counts, and adjudicate disagreements with a written reason.
- Per-labeler error patterns, rework with the original answer kept
  visible, and instruction versions cited by the work they governed.
- Deliver the final batch as CSV, Label Studio JSON, or COCO with a
  quality report; delivered finals change only through a named
  correction that leaves the frozen delivery byte-identical.
- Month, quarter, and year reports that reconcile imported,
  delivered, and excluded counts; backup and restore from the screen.
- Every screen action can be undone or corrected from the screen,
  with the history of what changed kept visible.
