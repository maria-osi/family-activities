ALTER TABLE families ADD COLUMN processing_restricted INTEGER NOT NULL DEFAULT 0
    CHECK (processing_restricted IN (0, 1));
