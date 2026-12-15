CREATE TABLE planned_activities (
    chat_id INTEGER NOT NULL REFERENCES families (chat_id) ON DELETE CASCADE,
    fingerprint TEXT NOT NULL,
    title TEXT NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT,
    start_time TEXT,
    venue TEXT NOT NULL,
    source_url TEXT NOT NULL,
    PRIMARY KEY (chat_id, fingerprint)
);
