-- One bounded, disposable slot per executable, separate from trusted publications.
CREATE TABLE community_calibrations (
    build_key TEXT PRIMARY KEY NOT NULL,
    owner_hash TEXT,
    started_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    profile_json TEXT,
    profile_sha256 TEXT,
    CHECK ((profile_json IS NULL AND profile_sha256 IS NULL AND owner_hash IS NOT NULL)
        OR (profile_json IS NOT NULL AND profile_sha256 IS NOT NULL AND owner_hash IS NULL))
);
CREATE INDEX community_expiry ON community_calibrations(expires_at);
CREATE TRIGGER retire_community_calibration AFTER INSERT ON build_profile_bindings
BEGIN
    DELETE FROM community_calibrations WHERE build_key = NEW.build_key;
END;
