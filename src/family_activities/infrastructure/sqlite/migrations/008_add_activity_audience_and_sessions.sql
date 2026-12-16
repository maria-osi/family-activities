ALTER TABLE activity_catalog ADD COLUMN is_for_families INTEGER NOT NULL DEFAULT 0;

ALTER TABLE activity_catalog ADD COLUMN weekdays TEXT NOT NULL DEFAULT '';

ALTER TABLE activity_catalog ADD COLUMN excluded_dates TEXT NOT NULL DEFAULT ''
