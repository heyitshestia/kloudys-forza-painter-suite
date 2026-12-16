import { COMMUNITY_ROW, LIVE_LEASE, MAX_LIFETIME, parseCommunityBuild, previousCalibration, PUBLISHED_BUILD, TTL } from "./builds";
import { canonicalJson, json, sha256Hex } from "./protocol";
import { normalizeProfile, type NormalizedProfile } from "./registry";

const hash = (value: string) => sha256Hex(new TextEncoder().encode(value));
const MAX_SLOTS = 512;
const MAX_ACTIVE = 32;
const MAX_AGE = 180 * 86400;
const conflict = () => json({ error: "calibration changed; check the current result" }, 409);

// Anonymous results are candidates for the exact build only. They are never
// written to the trusted registry, legacy clients, audit identities or outbox.
export async function communityOperation(db: D1Database, action: string, body: Record<string, unknown>) {
  const build = parseCommunityBuild(body.build);
  const rejected = action === "acquire" && Object.hasOwn(body, "stale_profile_sha256");
  if (!build || body.protocol !== 1 || typeof body.token !== "string"
      || body.token.length !== 64 || /[^0-9a-f]/.test(body.token)
      || (rejected && (typeof body.stale_profile_sha256 !== "string" || !/^[0-9a-f]{64}$/.test(body.stale_profile_sha256)))
      || Object.keys(body).length !== (action === "submit" || rejected ? 4 : 3)) {
    return json({ error: "invalid contribution" }, 400);
  }
  const key = canonicalJson(build);
  const owner = await hash(body.token);
  const reply = (state: string) => json({ protocol: 1, build, state });
  const current = db.prepare(COMMUNITY_ROW).bind(key);
  const published = db.prepare(PUBLISHED_BUILD).bind(key);

  if (action === "acquire") {
    if (rejected) {
      const prior = await previousCalibration(db, build);
      if (!prior || prior === "ambiguous" || prior.profile_sha256 !== body.stale_profile_sha256) return conflict();
    }
    const [, , approved, reserved, shared] = await db.batch<Record<string, unknown>>([
      db.prepare("DELETE FROM community_calibrations WHERE expires_at <= unixepoch()"),
      db.prepare(`INSERT INTO community_calibrations(build_key,owner_hash,started_at,expires_at,stale_profile_sha256)
        SELECT ?1,?2,unixepoch(),unixepoch()+${TTL},?3
        WHERE NOT EXISTS (${PUBLISHED_BUILD}) AND NOT EXISTS (${LIVE_LEASE})
          AND (SELECT COUNT(*) FROM community_calibrations) < ${MAX_SLOTS}
          AND (SELECT COUNT(*) FROM community_calibrations WHERE owner_hash IS NOT NULL) < ${MAX_ACTIVE}
        ON CONFLICT(build_key) DO NOTHING`).bind(key, owner, rejected ? body.stale_profile_sha256 : null),
      published, db.prepare(`SELECT expires_at FROM (${LIVE_LEASE})`).bind(key), current,
    ]);
    const row = shared.results[0];
    if (approved.results.length || row?.profile_json) return reply("already_published");
    if (reserved.results.length || (row && row.owner_hash !== owner)) return reply("waiting");
    if (!row) return json({ error: "calibration capacity reached" }, 429);
    return reply("leased");
  }

  const owned = "build_key=?1 AND owner_hash=?2 AND expires_at>unixepoch()";
  if (action === "release") {
    await db.prepare(`DELETE FROM community_calibrations WHERE ${owned}`).bind(key, owner).run();
    return reply("released");
  }
  if (action === "renew") {
    const result = await db.prepare(`UPDATE community_calibrations
      SET expires_at=min(unixepoch()+${TTL}, started_at+${MAX_LIFETIME}) WHERE ${owned}`).bind(key, owner).run();
    return result.meta.changes ? reply("leased") : conflict();
  }

  let profile: NormalizedProfile;
  try {
    profile = await normalizeProfile(body.profile, true);
    if (profile.game_build !== build.game_build || ("module_size" in build && profile.module_size !== build.module_size)
        || profile.game !== build.game || canonicalJson(body.profile) !== canonicalJson(profile)) throw Error();
  } catch {
    return json({ error: "invalid six-step result" }, 400);
  }
  const raw = canonicalJson(profile);
  const [write, shared, trusted] = await db.batch<Record<string, unknown>>([
    db.prepare(`UPDATE community_calibrations SET profile_json=?3, profile_sha256=?4,
      owner_hash=NULL, expires_at=unixepoch()+${MAX_AGE} WHERE ${owned}
      AND NOT EXISTS (${PUBLISHED_BUILD}) AND NOT EXISTS (${LIVE_LEASE})`)
      .bind(key, owner, raw, await hash(raw)),
    current,
    db.prepare(`SELECT profile_json FROM profiles JOIN (${PUBLISHED_BUILD}) USING (profile_id)`).bind(key),
  ]);
  if (write.meta.changes) return reply("shared");
  const existing = trusted.results[0]?.profile_json ?? shared.results[0]?.profile_json;
  if (existing) {
    // The recomputed ID excludes scan time, helper version and evidence metadata.
    const previous = JSON.parse(String(existing));
    if (previous.profile_id === profile.profile_id && previous.base_class_count === profile.base_class_count) {
      return reply("duplicate");
    }
  }
  return conflict();
}
