CREATE TABLE families (
    chat_id INTEGER PRIMARY KEY,
    state TEXT NOT NULL,
    home_area TEXT,
    child_ages TEXT,
    llm_key_ciphertext BLOB,
    llm_key_iv BLOB,
    registered_at TEXT NOT NULL,
    completed_at TEXT,
    data_consent_version TEXT,
    data_consented_at TEXT,
    groq_consent_version TEXT,
    groq_consented_at TEXT,
    rate_window_started_at TEXT,
    rate_count INTEGER
);

CREATE TABLE bot_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    last_update_id INTEGER
);

CREATE TABLE weekly_deliveries (
    chat_id INTEGER NOT NULL REFERENCES families (chat_id) ON DELETE CASCADE,
    friday TEXT NOT NULL,
    PRIMARY KEY (chat_id, friday)
);

CREATE TABLE delivered_activities (
    chat_id INTEGER NOT NULL,
    friday TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    PRIMARY KEY (chat_id, friday, fingerprint),
    FOREIGN KEY (chat_id, friday) REFERENCES weekly_deliveries (chat_id, friday)
        ON DELETE CASCADE
);

CREATE TABLE blocked_family_data (
    id INTEGER PRIMARY KEY,
    chat_id INTEGER NOT NULL,
    blocked_at TEXT NOT NULL,
    reason TEXT NOT NULL CHECK (reason IN ('erasure', 'rectification')),
    payload TEXT NOT NULL
);
