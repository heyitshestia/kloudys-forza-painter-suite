-- Append only during the retry window. Latest event per exact FH6 build wins.
CREATE TABLE build_lease_events (
    event_id INTEGER PRIMARY KEY,
    build_key TEXT NOT NULL,
    helper_id TEXT NOT NULL REFERENCES helpers(helper_id),
    credential_hash TEXT NOT NULL,
    request_id TEXT,
    action TEXT NOT NULL CHECK (action IN ('acquire', 'renew', 'release', 'submit')),
    lease_id TEXT NOT NULL,
    started_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    recorded_at INTEGER NOT NULL DEFAULT (unixepoch()),
    profile_fingerprint TEXT,
    published_at TEXT,
    UNIQUE (credential_hash, request_id)
);

CREATE INDEX build_lease_latest ON build_lease_events(build_key, event_id DESC);
CREATE INDEX build_lease_legacy_conflict ON build_lease_events(
    json_extract(build_key, '$.game_build'), json_extract(build_key, '$.module_size'), expires_at
);
CREATE INDEX build_lease_gc ON build_lease_events(recorded_at);
CREATE INDEX build_lease_writes ON build_lease_events(helper_id, recorded_at);
CREATE UNIQUE INDEX build_lease_completion ON build_lease_events(lease_id) WHERE action = 'submit';

-- Intentionally empty on upgrade. Only an accepted, lease-fenced submission
-- creates a binding; neither an existing row nor an administrator import does.
CREATE TABLE build_profile_bindings (
    build_key TEXT PRIMARY KEY NOT NULL,
    profile_id TEXT NOT NULL REFERENCES profiles(profile_id) ON DELETE CASCADE,
    profile_sha256 TEXT NOT NULL,
    submission_id TEXT UNIQUE NOT NULL REFERENCES submissions(submission_id)
);
CREATE INDEX build_binding_profile ON build_profile_bindings(profile_id);

CREATE TRIGGER invalidate_build_revision AFTER UPDATE OF profile_json ON profiles
WHEN NEW.profile_json <> OLD.profile_json
BEGIN
    DELETE FROM build_profile_bindings WHERE profile_id = OLD.profile_id;
END;
