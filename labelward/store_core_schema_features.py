"""SQLite schema DDL for the later feature tables.

Split from store_core_schema.py; concatenated after the core
tables, byte for byte as before.
"""

SCHEMA_FEATURES = """
CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    item_id INTEGER NOT NULL REFERENCES items(id),
    model_version TEXT NOT NULL DEFAULT '',
    predicted_label TEXT NOT NULL DEFAULT '',
    confidence TEXT
);
CREATE TABLE IF NOT EXISTS wage_statements (
    id INTEGER PRIMARY KEY,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    currency TEXT NOT NULL,
    decimal_places INTEGER NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    cancelled_at TEXT,
    cancelled_by TEXT,
    cancel_reason TEXT
);
CREATE TABLE IF NOT EXISTS wage_entries (
    id INTEGER PRIMARY KEY,
    statement_id INTEGER NOT NULL REFERENCES wage_statements(id),
    labeler_id INTEGER NOT NULL REFERENCES labelers(id),
    labeler_name TEXT NOT NULL,
    hours TEXT NOT NULL,
    hourly_rate TEXT NOT NULL,
    recorded_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    cancelled_at TEXT,
    cancelled_by TEXT,
    cancel_reason TEXT
);
CREATE TABLE IF NOT EXISTS wage_entry_history (
    id INTEGER PRIMARY KEY,
    entry_id INTEGER NOT NULL REFERENCES wage_entries(id),
    old_hours TEXT NOT NULL,
    new_hours TEXT NOT NULL,
    old_hourly_rate TEXT NOT NULL,
    new_hourly_rate TEXT NOT NULL,
    reason TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS guideline_quizzes (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    pass_mark_percent TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    withdrawn_at TEXT,
    withdrawn_by TEXT,
    withdraw_reason TEXT
);
CREATE TABLE IF NOT EXISTS quiz_questions (
    id INTEGER PRIMARY KEY,
    quiz_id INTEGER NOT NULL REFERENCES guideline_quizzes(id),
    prompt TEXT NOT NULL,
    expected_answer TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    withdrawn_at TEXT,
    withdrawn_by TEXT,
    withdraw_reason TEXT
);
CREATE TABLE IF NOT EXISTS quiz_attempts (
    id INTEGER PRIMARY KEY,
    quiz_id INTEGER NOT NULL REFERENCES guideline_quizzes(id),
    labeler_id INTEGER NOT NULL REFERENCES labelers(id),
    labeler_name TEXT NOT NULL,
    correct_count INTEGER NOT NULL,
    total_count INTEGER NOT NULL,
    pass_mark_percent TEXT NOT NULL,
    recorded_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    withdrawn_at TEXT,
    withdrawn_by TEXT,
    withdraw_reason TEXT
);
CREATE TABLE IF NOT EXISTS delivery_checklist_items (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    item TEXT NOT NULL,
    owner TEXT NOT NULL,
    due_date TEXT NOT NULL,
    state TEXT NOT NULL,
    done_date TEXT,
    done_by TEXT,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    withdrawn_at TEXT,
    withdrawn_by TEXT,
    withdraw_reason TEXT
);
CREATE TABLE IF NOT EXISTS delivery_checklist_history (
    id INTEGER PRIMARY KEY,
    item_id INTEGER NOT NULL REFERENCES delivery_checklist_items(id),
    old_value TEXT NOT NULL,
    new_value TEXT NOT NULL,
    reason TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS client_feedback_items (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    reference TEXT NOT NULL,
    received_date TEXT NOT NULL,
    summary TEXT NOT NULL,
    severity TEXT NOT NULL,
    state TEXT NOT NULL,
    addressed_date TEXT,
    addressed_by TEXT,
    response TEXT,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    withdrawn_at TEXT,
    withdrawn_by TEXT,
    withdraw_reason TEXT
);
CREATE TABLE IF NOT EXISTS client_feedback_history (
    id INTEGER PRIMARY KEY,
    item_id INTEGER NOT NULL REFERENCES client_feedback_items(id),
    old_value TEXT NOT NULL,
    new_value TEXT NOT NULL,
    reason TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rework_queue_items (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    item_id INTEGER NOT NULL REFERENCES items(id),
    assignee TEXT NOT NULL,
    assigned_date TEXT NOT NULL,
    note TEXT NOT NULL,
    state TEXT NOT NULL,
    done_date TEXT,
    done_by TEXT,
    done_note TEXT,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    withdrawn_at TEXT,
    withdrawn_by TEXT,
    withdraw_reason TEXT
);
CREATE TABLE IF NOT EXISTS rework_queue_history (
    id INTEGER PRIMARY KEY,
    entry_id INTEGER NOT NULL REFERENCES rework_queue_items(id),
    old_value TEXT NOT NULL,
    new_value TEXT NOT NULL,
    reason TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS calibration_entries (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    session_ref TEXT NOT NULL,
    session_date TEXT NOT NULL,
    facilitator TEXT NOT NULL,
    item_id INTEGER NOT NULL REFERENCES items(id),
    outcome TEXT NOT NULL,
    agreed_label TEXT,
    note TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    withdrawn_at TEXT,
    withdrawn_by TEXT,
    withdraw_reason TEXT
);
CREATE TABLE IF NOT EXISTS calibration_history (
    id INTEGER PRIMARY KEY,
    entry_id INTEGER NOT NULL REFERENCES calibration_entries(id),
    old_value TEXT NOT NULL,
    new_value TEXT NOT NULL,
    reason TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS shift_handovers (
    id INTEGER PRIMARY KEY,
    shift_label TEXT NOT NULL,
    from_name TEXT NOT NULL,
    to_name TEXT NOT NULL,
    note TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    acknowledged_by TEXT,
    acknowledged_at TEXT,
    withdrawn_at TEXT,
    withdrawn_by TEXT,
    withdraw_reason TEXT
);
CREATE TABLE IF NOT EXISTS handover_items (
    id INTEGER PRIMARY KEY,
    handover_id INTEGER NOT NULL REFERENCES shift_handovers(id),
    item_text TEXT NOT NULL,
    owner TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    done_by TEXT,
    done_at TEXT,
    reopened_reason TEXT,
    withdrawn_at TEXT,
    withdrawn_by TEXT,
    withdraw_reason TEXT
);
CREATE TABLE IF NOT EXISTS item_notes (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    item_id INTEGER NOT NULL REFERENCES items(id),
    labeler_name TEXT NOT NULL,
    kind TEXT NOT NULL,
    note_text TEXT NOT NULL,
    created_at TEXT NOT NULL,
    answer_text TEXT,
    answered_by TEXT,
    answered_at TEXT,
    reopened_reason TEXT,
    withdrawn_at TEXT,
    withdrawn_by TEXT,
    withdraw_reason TEXT
);
CREATE TABLE IF NOT EXISTS payout_batches (
    id INTEGER PRIMARY KEY,
    statement_id INTEGER NOT NULL REFERENCES wage_statements(id),
    reference TEXT NOT NULL,
    method TEXT NOT NULL,
    currency TEXT NOT NULL,
    decimal_places INTEGER NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    cancelled_at TEXT,
    cancelled_by TEXT,
    cancel_reason TEXT
);
CREATE TABLE IF NOT EXISTS payout_lines (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES payout_batches(id),
    entry_id INTEGER REFERENCES wage_entries(id),
    labeler_name TEXT NOT NULL,
    amount TEXT NOT NULL,
    status TEXT NOT NULL,
    paid_on TEXT,
    paid_by TEXT,
    payment_reference TEXT,
    pending_reason TEXT,
    returned_on TEXT,
    returned_payment_reference TEXT,
    returned_paid_on TEXT,
    return_reason TEXT,
    first_returned_on TEXT,
    first_returned_payment_reference TEXT,
    first_returned_paid_on TEXT,
    first_return_reason TEXT,
    deduction_statement_id INTEGER,
    deduction_labeler_id INTEGER,
    deduction_date TEXT
);
CREATE TABLE IF NOT EXISTS guideline_versions (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    version TEXT NOT NULL,
    effective_date TEXT NOT NULL,
    summary TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    withdrawn_at TEXT,
    withdrawn_by TEXT,
    withdraw_reason TEXT
);
CREATE TABLE IF NOT EXISTS guideline_version_acks (
    id INTEGER PRIMARY KEY,
    version_id INTEGER NOT NULL REFERENCES guideline_versions(id),
    labeler_name TEXT NOT NULL,
    state TEXT NOT NULL,
    ack_date TEXT,
    note TEXT,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    withdrawn_at TEXT,
    withdrawn_by TEXT,
    withdraw_reason TEXT
);
CREATE TABLE IF NOT EXISTS guideline_version_history (
    id INTEGER PRIMARY KEY,
    version_id INTEGER NOT NULL REFERENCES guideline_versions(id),
    ack_id INTEGER REFERENCES guideline_version_acks(id),
    old_value TEXT NOT NULL,
    new_value TEXT NOT NULL,
    reason TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS review_sla_targets (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    target_days INTEGER NOT NULL,
    basis TEXT NOT NULL,
    decided_by TEXT NOT NULL,
    effective_date TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    withdrawn_at TEXT,
    withdrawn_by TEXT,
    withdraw_reason TEXT
);
CREATE TABLE IF NOT EXISTS review_sla_entries (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    reference TEXT NOT NULL,
    ready_date TEXT NOT NULL,
    state TEXT NOT NULL,
    reviewed_date TEXT,
    reviewer TEXT NOT NULL,
    note TEXT,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    withdrawn_at TEXT,
    withdrawn_by TEXT,
    withdraw_reason TEXT
);
CREATE TABLE IF NOT EXISTS review_sla_history (
    id INTEGER PRIMARY KEY,
    target_id INTEGER REFERENCES review_sla_targets(id),
    entry_id INTEGER REFERENCES review_sla_entries(id),
    old_value TEXT NOT NULL,
    new_value TEXT NOT NULL,
    reason TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quiz_answers (
    id INTEGER PRIMARY KEY,
    attempt_id INTEGER NOT NULL REFERENCES quiz_attempts(id),
    question_id INTEGER NOT NULL REFERENCES quiz_questions(id),
    given_answer TEXT NOT NULL,
    correct INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS quality_gates (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    basis TEXT NOT NULL,
    threshold_percent TEXT NOT NULL,
    set_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    withdrawn_at TEXT,
    withdrawn_by TEXT,
    withdraw_reason TEXT
);
CREATE TABLE IF NOT EXISTS span_review_items (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    item_id INTEGER NOT NULL REFERENCES items(id),
    reviewer TEXT NOT NULL,
    assigned_date TEXT NOT NULL,
    note TEXT NOT NULL,
    state TEXT NOT NULL,
    done_date TEXT,
    done_by TEXT,
    done_note TEXT,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    withdrawn_at TEXT,
    withdrawn_by TEXT,
    withdraw_reason TEXT
);
CREATE TABLE IF NOT EXISTS span_review_history (
    id INTEGER PRIMARY KEY,
    entry_id INTEGER NOT NULL REFERENCES span_review_items(id),
    old_value TEXT NOT NULL,
    new_value TEXT NOT NULL,
    reason TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quality_gate_history (
    id INTEGER PRIMARY KEY,
    entry_id INTEGER NOT NULL REFERENCES quality_gates(id),
    old_value TEXT NOT NULL,
    new_value TEXT NOT NULL,
    reason TEXT NOT NULL,
    actor TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""
