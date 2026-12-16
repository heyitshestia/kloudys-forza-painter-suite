-- Advisory only: this build's contributor tested this earlier revision.
-- Never changes the earlier profile, grants approval or blocks other builds.
ALTER TABLE community_calibrations ADD COLUMN stale_profile_sha256 TEXT
  CHECK (stale_profile_sha256 IS NULL OR length(stale_profile_sha256) = 64);
