CREATE TABLE IF NOT EXISTS conversations (
    conversation_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    run_id TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_messages_conversation_created
    ON messages(conversation_id, id);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL,
    run_id TEXT,
    event_type TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_events_conversation_created
    ON events(conversation_id, id);

CREATE INDEX IF NOT EXISTS idx_events_run_id
    ON events(run_id);

CREATE TABLE IF NOT EXISTS conversation_documents (
    document_id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    detached_at TEXT,
    FOREIGN KEY(conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_conversation_documents_active
    ON conversation_documents(conversation_id, detached_at, created_at);

CREATE TABLE IF NOT EXISTS run_evaluations (
    run_id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    available INTEGER NOT NULL CHECK (available IN (0, 1)),
    score REAL,
    confidence REAL,
    band TEXT NOT NULL,
    rationale TEXT NOT NULL,
    subscores_json TEXT NOT NULL DEFAULT '{}',
    error_code TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_run_evaluations_conversation
    ON run_evaluations(conversation_id, created_at);

CREATE TABLE IF NOT EXISTS strategy_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    retrieval_depth INTEGER NOT NULL,
    executor_model TEXT NOT NULL,
    critic_model TEXT,
    verification_level TEXT NOT NULL CHECK (verification_level IN ('minimal', 'standard', 'strict')),
    rationale TEXT NOT NULL,
    effective_at TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE,
    UNIQUE(conversation_id, version)
);

CREATE INDEX IF NOT EXISTS idx_strategy_versions_latest
    ON strategy_versions(conversation_id, version DESC);

CREATE TABLE IF NOT EXISTS strategy_updates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL,
    from_version INTEGER NOT NULL,
    to_version INTEGER NOT NULL,
    trigger_window_size INTEGER NOT NULL,
    trigger_ewma REAL NOT NULL,
    latest_quality_rowid INTEGER,
    changed_fields_json TEXT NOT NULL,
    rationale TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_strategy_updates_recent
    ON strategy_updates(conversation_id, id DESC);

CREATE TABLE IF NOT EXISTS feedback_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL,
    run_id TEXT,
    feedback_type TEXT NOT NULL CHECK (
        feedback_type IN (
            'source_unreliable',
            'answer_incorrect',
            'missed_user_constraint',
            'good_result'
        )
    ),
    note TEXT,
    source_url TEXT,
    source_domain TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_feedback_records_conversation_recent
    ON feedback_records(conversation_id, id DESC);

CREATE INDEX IF NOT EXISTS idx_feedback_records_run
    ON feedback_records(run_id);
