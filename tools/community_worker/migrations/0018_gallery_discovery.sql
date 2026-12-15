-- Refresh the derived daily snapshot on the first request after rollout.
ALTER TABLE featured_scores ADD COLUMN recent INTEGER NOT NULL DEFAULT 0;
ALTER TABLE featured_scores ADD COLUMN previous INTEGER NOT NULL DEFAULT 0;
CREATE INDEX discovery_recent_idx ON featured_scores(day_bucket, recent DESC, downloads DESC, uploaded_at DESC, artwork_id DESC);
DELETE FROM service_settings WHERE key = 'featured_day';
