-- migrate_golfscape_sync.sql
-- Creates the table used by the Golfscape integration to log sync history.
-- Run this once against your database before starting the app.

CREATE TABLE IF NOT EXISTS golfscape_sync_log (
    id         SERIAL PRIMARY KEY,
    sync_date  DATE        NOT NULL,
    status     VARCHAR(20) NOT NULL DEFAULT 'ok',  -- ok | error
    detail     TEXT,
    synced_at  TIMESTAMP   NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_golfscape_sync_date
    ON golfscape_sync_log (sync_date);
