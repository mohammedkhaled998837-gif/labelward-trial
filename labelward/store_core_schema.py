"""SQLite schema DDL split from store.py; behavior unchanged."""

from .store_core_schema_features import SCHEMA_FEATURES

SCHEMA = (
    """
CREATE TABLE IF NOT EXISTS labelers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    left_at TEXT,
    left_reason TEXT,
    left_by TEXT
);
CREATE TABLE IF NOT EXISTS batches (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    task_type TEXT NOT NULL,
    label_set_json TEXT NOT NULL,
    source_format TEXT NOT NULL,
    box_coord TEXT,
    overlap_count INTEGER,
    quality_bar_percent REAL,
    quality_bar_set_by TEXT,
    content_hash TEXT UNIQUE,
    label_from_name TEXT,
    instruction_version_id INTEGER,
    project_id INTEGER,
    archived_at TEXT,
    archived_by TEXT,
    archive_reason TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    merged_into_id INTEGER REFERENCES projects(id),
    withdrawn_at TEXT,
    withdraw_reason TEXT
);
CREATE TABLE IF NOT EXISTS project_history (
    id INTEGER PRIMARY KEY,
    project_id INTEGER,
    batch_id INTEGER,
    action TEXT NOT NULL,
    old_value TEXT,
    new_value TEXT,
    reason TEXT,
    actor TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS archives (
    id INTEGER PRIMARY KEY,
    period TEXT NOT NULL,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    version_no INTEGER NOT NULL,
    path TEXT NOT NULL,
    manifest_sha256 TEXT NOT NULL,
    retention_until TEXT NOT NULL,
    note TEXT,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    verified_at TEXT,
    drill_at TEXT,
    drill_result TEXT,
    UNIQUE(period, version_no)
);
CREATE TABLE IF NOT EXISTS tombstones (
    id INTEGER PRIMARY KEY,
    period TEXT NOT NULL,
    archive_id INTEGER REFERENCES archives(id),
    manifest_sha256 TEXT NOT NULL,
    reason TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL,
    retained_shared TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    external_id TEXT NOT NULL,
    text TEXT,
    image TEXT,
    width REAL,
    height REAL,
    metadata_json TEXT NOT NULL,
    source_json TEXT NOT NULL,
    position INTEGER NOT NULL,
    UNIQUE(batch_id, external_id)
);
CREATE TABLE IF NOT EXISTS import_reports (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER REFERENCES batches(id),
    batch_name TEXT NOT NULL,
    source_format TEXT NOT NULL,
    records_read INTEGER NOT NULL,
    records_imported INTEGER NOT NULL,
    records_rejected INTEGER NOT NULL,
    annotations_read INTEGER NOT NULL,
    annotations_imported INTEGER NOT NULL,
    annotations_rejected INTEGER NOT NULL,
    annotations_cancelled INTEGER NOT NULL,
    errors_json TEXT NOT NULL,
    warnings_json TEXT NOT NULL,
    content_hash TEXT,
    delimiter TEXT,
    encoding TEXT,
    reversed_at TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS assignments (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    item_id INTEGER NOT NULL REFERENCES items(id),
    labeler_id INTEGER NOT NULL REFERENCES labelers(id),
    kind TEXT NOT NULL,
    status TEXT NOT NULL,
    instruction_version_id INTEGER,
    created_at TEXT NOT NULL,
    UNIQUE(item_id, labeler_id)
);
CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY,
    assignment_id INTEGER NOT NULL UNIQUE REFERENCES assignments(id),
    item_id INTEGER NOT NULL REFERENCES items(id),
    labeler_id INTEGER NOT NULL REFERENCES labelers(id),
    label TEXT,
    annotations_json TEXT NOT NULL,
    status TEXT NOT NULL,
    revision INTEGER NOT NULL,
    submitted_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS submission_history (
    id INTEGER PRIMARY KEY,
    submission_id INTEGER NOT NULL REFERENCES submissions(id),
    label TEXT,
    annotations_json TEXT NOT NULL,
    submitted_at TEXT NOT NULL,
    archived_at TEXT NOT NULL,
    note TEXT
);
CREATE TABLE IF NOT EXISTS cancelled_annotations (
    id INTEGER PRIMARY KEY,
    item_id INTEGER NOT NULL REFERENCES items(id),
    labeler_id INTEGER NOT NULL REFERENCES labelers(id),
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS adjudications (
    id INTEGER PRIMARY KEY,
    item_id INTEGER NOT NULL UNIQUE REFERENCES items(id),
    final_label TEXT,
    final_annotations_json TEXT NOT NULL,
    reason TEXT NOT NULL,
    adjudicator TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS accepted_singles (
    item_id INTEGER PRIMARY KEY REFERENCES items(id),
    accepted_by TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rework_requests (
    id INTEGER PRIMARY KEY,
    assignment_id INTEGER NOT NULL REFERENCES assignments(id),
    reason TEXT NOT NULL,
    requested_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    resolved_at TEXT,
    answer_label TEXT,
    answer_annotations_json TEXT,
    recalled_at TEXT,
    recorded_date TEXT,
    resolved_recorded_date TEXT,
    recalled_recorded_date TEXT
);
CREATE TABLE IF NOT EXISTS deliveries (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    format TEXT NOT NULL,
    filename TEXT NOT NULL,
    content BLOB NOT NULL,
    sha256 TEXT NOT NULL,
    delivered_count INTEGER NOT NULL,
    excluded_count INTEGER NOT NULL,
    excluded_json TEXT NOT NULL,
    note TEXT,
    created_by TEXT,
    created_at TEXT NOT NULL,
    supersedes_id INTEGER REFERENCES deliveries(id)
);
CREATE TABLE IF NOT EXISTS delivery_versions (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    version_no INTEGER NOT NULL,
    kind TEXT NOT NULL,
    correction_id INTEGER,
    reason TEXT,
    created_by TEXT,
    created_at TEXT NOT NULL,
    supersedes_version_id INTEGER REFERENCES delivery_versions(id),
    status TEXT NOT NULL,
    snapshot_json TEXT NOT NULL DEFAULT '{}',
    UNIQUE(batch_id, version_no)
);
CREATE TABLE IF NOT EXISTS final_corrections (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    item_id INTEGER NOT NULL REFERENCES items(id),
    external_id TEXT NOT NULL,
    previous_provenance TEXT,
    previous_label TEXT,
    previous_annotations_json TEXT NOT NULL DEFAULT '[]',
    previous_reason TEXT,
    previous_by TEXT,
    previous_version_no INTEGER NOT NULL,
    new_label TEXT,
    new_annotations_json TEXT NOT NULL,
    new_fact TEXT NOT NULL,
    reason TEXT NOT NULL,
    corrected_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    version_no INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'current',
    withdrawn_by TEXT,
    withdrawn_at TEXT,
    withdraw_reason TEXT,
    previous_snapshot_json TEXT NOT NULL DEFAULT '{}',
    diff_json TEXT NOT NULL DEFAULT '{}',
    affected_json TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS exclusions (
    item_id INTEGER PRIMARY KEY REFERENCES items(id),
    reason TEXT NOT NULL,
    excluded_by TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS labeler_merges (
    id INTEGER PRIMARY KEY,
    keep_id INTEGER NOT NULL,
    merged_id INTEGER NOT NULL,
    snapshot_json TEXT NOT NULL,
    merged_by TEXT,
    created_at TEXT NOT NULL,
    undone_at TEXT
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER,
    item_id INTEGER,
    kind TEXT NOT NULL,
    actor TEXT,
    detail TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS instruction_sets (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    label_set_json TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS instruction_versions (
    id INTEGER PRIMARY KEY,
    instruction_set_id INTEGER NOT NULL REFERENCES instruction_sets(id),
    version_no INTEGER NOT NULL,
    text TEXT NOT NULL,
    reason TEXT,
    status TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    activated_by TEXT,
    activated_at TEXT,
    withdrawn_by TEXT,
    withdrawn_at TEXT,
    withdraw_reason TEXT,
    UNIQUE(instruction_set_id, version_no)
);
CREATE TABLE IF NOT EXISTS cause_categories (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pattern_causes (
    id INTEGER PRIMARY KEY,
    labeler_id INTEGER NOT NULL REFERENCES labelers(id),
    chose TEXT NOT NULL,
    final TEXT NOT NULL,
    instruction_version_id INTEGER NOT NULL DEFAULT 0,
    cause_id INTEGER NOT NULL REFERENCES cause_categories(id),
    recorded_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(labeler_id, chose, final, instruction_version_id)
);
CREATE TABLE IF NOT EXISTS training_sessions (
    id INTEGER PRIMARY KEY,
    labeler_id INTEGER NOT NULL REFERENCES labelers(id),
    labeler_name TEXT NOT NULL,
    name TEXT NOT NULL,
    bar_name TEXT NOT NULL,
    bar_percent REAL NOT NULL,
    status TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    attended_at TEXT,
    attended_recorded_by TEXT,
    completed_at TEXT,
    completed_by TEXT,
    cancelled_at TEXT,
    cancelled_by TEXT,
    cancel_reason TEXT
);
CREATE TABLE IF NOT EXISTS period_settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    fiscal_start_month INTEGER,
    set_by TEXT,
    set_at TEXT,
    change_reason TEXT
);
CREATE TABLE IF NOT EXISTS issued_period_reports (
    id INTEGER PRIMARY KEY,
    level TEXT NOT NULL,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    fiscal_start_month INTEGER,
    version_no INTEGER NOT NULL,
    status TEXT NOT NULL,
    issuer TEXT NOT NULL,
    issued_date TEXT NOT NULL,
    issued_at TEXT NOT NULL,
    note TEXT,
    reason TEXT,
    child_versions_json TEXT NOT NULL DEFAULT '[]',
    totals_json TEXT NOT NULL,
    report_md BLOB NOT NULL,
    report_json BLOB NOT NULL,
    md_sha256 TEXT NOT NULL,
    json_sha256 TEXT NOT NULL,
    supersedes_id INTEGER REFERENCES issued_period_reports(id),
    withdrawn_by TEXT,
    withdrawn_at TEXT,
    withdraw_reason TEXT,
    UNIQUE(level, period_start, version_no)
);
CREATE TABLE IF NOT EXISTS gold_tasks (
    item_id INTEGER PRIMARY KEY REFERENCES items(id),
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    expected_label TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    set_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    status_by TEXT,
    status_reason TEXT,
    status_at TEXT
);
CREATE TABLE IF NOT EXISTS training_exercises (
    id INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES training_sessions(id),
    item_id INTEGER NOT NULL REFERENCES items(id),
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    external_id TEXT NOT NULL,
    before_label TEXT,
    expected_label TEXT NOT NULL,
    answer_label TEXT,
    answered_at TEXT,
    UNIQUE(session_id, item_id)
);

CREATE TABLE IF NOT EXISTS review_samples (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    size INTEGER NOT NULL,
    seed INTEGER NOT NULL,
    confidence INTEGER NOT NULL,
    population INTEGER NOT NULL,
    drawn_by TEXT NOT NULL,
    drawn_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    cancelled_by TEXT,
    cancel_reason TEXT
);
CREATE TABLE IF NOT EXISTS review_sample_items (
    sample_id INTEGER NOT NULL REFERENCES review_samples(id),
    item_id INTEGER NOT NULL REFERENCES items(id),
    external_id TEXT NOT NULL,
    final_text TEXT NOT NULL,
    verdict TEXT,
    reviewer TEXT,
    note TEXT,
    reviewed_at TEXT,
    PRIMARY KEY (sample_id, item_id)
);"""
    + SCHEMA_FEATURES
)
