CREATE TABLE activity_catalog (
    source_key TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    title TEXT NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT,
    start_time TEXT,
    venue TEXT NOT NULL,
    area TEXT NOT NULL,
    source TEXT NOT NULL,
    source_url TEXT NOT NULL,
    min_age_years INTEGER,
    max_age_years INTEGER,
    price_eur TEXT,
    is_free INTEGER,
    last_day TEXT NOT NULL,
    PRIMARY KEY (source_key, fingerprint)
);

CREATE INDEX activity_catalog_last_day ON activity_catalog (last_day)
