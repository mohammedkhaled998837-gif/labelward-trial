# Changelog

All notable changes to Labelward are recorded here. The format is
based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and releases are tagged `vMAJOR.MINOR.PATCH`.

## [Unreleased]

### Fixed

- The adversarial NUL-byte fixture no longer uses a Windows reserved
  device name, so the repository can be checked out on Windows; a
  test now forbids reserved device names anywhere in the tree.

### Added

- Continuous integration: lint, format check, type check, the test
  suite on Python 3.10, 3.11, 3.12, and 3.13, and a dependency audit.
- `LICENSE`, `SECURITY.md`, this changelog, and pinned lock files.
  The only runtime libraries are structlog and prometheus-client.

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
