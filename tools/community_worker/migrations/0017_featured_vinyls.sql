-- Leave the previous curated list intact for older Workers during rollout.
ALTER TABLE artworks ADD COLUMN featured_pin INTEGER NOT NULL DEFAULT 0 CHECK (featured_pin IN (0, 1));
CREATE INDEX artworks_featured_pin_idx ON artworks(status, featured_pin, created_at DESC, id DESC);

-- Derived only from retained download events. No viewer information is stored.
CREATE TABLE featured_scores (
  day_bucket INTEGER NOT NULL,
  artwork_id TEXT NOT NULL REFERENCES artworks(id) ON DELETE CASCADE,
  downloads INTEGER NOT NULL,
  accounts INTEGER NOT NULL,
  uploaded_at TEXT NOT NULL,
  PRIMARY KEY(day_bucket, artwork_id)
);
CREATE INDEX featured_score_order_idx
  ON featured_scores(day_bucket, downloads DESC, accounts DESC, uploaded_at DESC, artwork_id DESC);
