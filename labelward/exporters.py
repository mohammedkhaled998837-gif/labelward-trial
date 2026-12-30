"""Delivery files: final batch and quality report.

Formats and measures carry their sources (see docs/sources.md):
- Label Studio JSON: https://labelstud.io/guide/export.html
- COCO JSON: https://cocodataset.org/dataset/format-data.htm
- Cohen's kappa: Cohen (1960), https://doi.org/10.1177/001316446002000104
- Krippendorff's alpha (nominal): Krippendorff (2011),
  https://repository.upenn.edu/asc_papers/43

Delivery rules: a task with no final label, or with rework still open, is
never silently dropped. Delivery is blocked with the counts, unless the
QA lead explicitly excludes those tasks; the exclusion, with each task id
and reason, is written into the quality report and the delivery record.
Exporting the same batch state twice gives identical batch files; the
quality report differs at most in its generation date.
"""

import calendar
import csv
import datetime
import hashlib
import io
import json
import os
import re
import sqlite3
import tempfile

from .export_common import (
    _answer_text,
    _final_by_labeler_id,
    _fmt_measure,
    _fmt_rate,
    _original_metadata,
    _signed,
    _slug,
)
from .export_correction import (
    _clone_store,
    _correction_diff,
    _final_text,
    _month_period,
    _validate_correction,
    correct_final,
    preview_final_correction,
    withdraw_final_correction,
)
from .export_delivery import (
    FORMATS,
    _content_for_format,
    _versioned_filename,
    make_delivery,
)
from .export_formats import (
    _check_delivery,
    delivery_plan,
    export_coco,
    export_csv,
    export_label_studio,
)
from .export_monthly import (
    monthly_report,
    monthly_report_json,
)
from .export_quality import (
    _agreement_lines,
    _profile_lines,
    quality_report,
    quality_report_json,
)
from .store import Store
from .store_common import (
    DETECTION_AGREEMENT_NOTE,
    DETECTION_FINAL_MATCH_NOTE,
    StoreError,
    _csv_cell,
)

__all__ = [
    "calendar",
    "csv",
    "datetime",
    "hashlib",
    "io",
    "json",
    "os",
    "re",
    "sqlite3",
    "tempfile",
    "DETECTION_AGREEMENT_NOTE",
    "DETECTION_FINAL_MATCH_NOTE",
    "Store",
    "StoreError",
    "_slug",
    "_fmt_rate",
    "_fmt_measure",
    "delivery_plan",
    "_check_delivery",
    "_original_metadata",
    "_final_by_labeler_id",
    "export_label_studio",
    "_csv_cell",
    "export_csv",
    "export_coco",
    "_agreement_lines",
    "_profile_lines",
    "_answer_text",
    "quality_report",
    "quality_report_json",
    "FORMATS",
    "_content_for_format",
    "_versioned_filename",
    "make_delivery",
    "_month_period",
    "_clone_store",
    "_final_text",
    "_signed",
    "_correction_diff",
    "_validate_correction",
    "preview_final_correction",
    "correct_final",
    "withdraw_final_correction",
    "monthly_report",
    "monthly_report_json",
]
