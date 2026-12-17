import { canonicalJson, json, sha256Hex } from "./protocol";
import { MAX_PROFILES } from "./registry";

interface Build {
  game: "fh6";
  storefront: "steam" | "xbox";
  game_build: string;
  module_size: number;
  arch: "x64";
  calibration_schema: "six_step_template_calibration_v1";
  exe_sha256: string;
}

export interface Caller {
  helper_id: string;
  device_id: string;
  credential_hash: string;
}

export type LeaseAction = "acquire" | "renew" | "release";
export const isUuid = (v: unknown): v is string =>
  typeof v === "string" && /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(v) && v.length === 36;

export const TTL = 300;
export const MAX_LIFETIME = 1800;
export const RETRY_WINDOW = 86400;
const LEASE_WRITES_PER_MINUTE = 20;

function validVersion(value: unknown): value is string {
  return typeof value === "string" && value.length <= 23 && value.split(".").length === 4
    && value.split(".").every(p => /^(0|[1-9][0-9]{0,4})$/.test(p) && Number(p) <= 65535);
}

export function parseBuild(input: unknown): Build | null {
  if (!input || typeof input !== "object" || Array.isArray(input)) return null;
  const { game, storefront, game_build, module_size, arch, calibration_schema, exe_sha256 } = input as Record<string, unknown>;
  if (Object.keys(input).length !== 7 || game !== "fh6" || (storefront !== "steam" && storefront !== "xbox")
      || arch !== "x64" || calibration_schema !== "six_step_template_calibration_v1"
      || typeof exe_sha256 !== "string" || exe_sha256.length !== 64 || /[^0-9a-f]/.test(exe_sha256)
      || !validVersion(game_build)
      || typeof module_size !== "number" || !Number.isInteger(module_size)
      || module_size < 1048576 || module_size > 1073741824) return null;
  return { game, storefront, game_build, module_size, arch, calibration_schema, exe_sha256 };
}

// Xbox package identities are only for community results. They cannot
// acquire trusted publication leases or be passed off as executable hashes.
interface XboxPackage extends Omit<Build, "exe_sha256" | "module_size"> {
  storefront: "xbox";
  package_full_name: string;
}

export function parseCommunityBuild(input: unknown): Build | XboxPackage | null {
  if (!input || typeof input !== "object" || Array.isArray(input)) return null;
  if (!Object.hasOwn(input, "package_full_name")) return parseBuild(input);
  const { game, storefront, game_build, arch, calibration_schema, package_full_name } = input as Record<string, unknown>;
  if (Object.keys(input).length !== 6 || game !== "fh6" || storefront !== "xbox" || arch !== "x64"
      || calibration_schema !== "six_step_template_calibration_v1" || !validVersion(game_build)
      || package_full_name !== `Microsoft.ForteBaseGame_${game_build}_x64__8wekyb3d8bbwe`) return null;
  return { game, storefront, game_build, arch, calibration_schema, package_full_name };
}

// Keep lookup and acquire on the exact bounded registry served by /v1/RTTI.dat.
export const REGISTRY_ROWS = `SELECT profile_id,profile_json FROM profiles ORDER BY updated_at DESC, profile_id ASC LIMIT ${MAX_PROFILES}`;
export const PUBLISHED_BUILD = `SELECT b.profile_id,b.profile_sha256 FROM build_profile_bindings b
  JOIN (${REGISTRY_ROWS}) r ON r.profile_id = b.profile_id WHERE b.build_key = ?1`;
export const EVICT_BINDINGS = `DELETE FROM build_profile_bindings WHERE profile_id NOT IN (SELECT profile_id FROM (${REGISTRY_ROWS}))`;
const latest = `SELECT * FROM build_lease_events WHERE build_key = ?1
  ORDER BY event_id DESC LIMIT 1`;
export const LIVE_LEASE = `SELECT * FROM (${latest}) WHERE expires_at > unixepoch()`;

export const COMMUNITY_ROW = `SELECT * FROM community_calibrations WHERE build_key = ?1 AND expires_at > unixepoch()`;
const COMMUNITY_BUSY = `SELECT expires_at FROM (${COMMUNITY_ROW}) WHERE profile_json IS NULL`;

export async function previousCalibration(db: D1Database, target: Build | XboxPackage) {
  return selectCalibration(db, target);
}

// Missing executable metadata cannot authorize a calibration or a lease.
// Return only a trial suggestion, never a build status or an approval.
export async function latestTrial(db: D1Database, request: Request): Promise<Response> {
  const query = new URL(request.url).searchParams;
  const storefront = query.get("storefront");
  if (query.size !== 1 || (storefront !== "steam" && storefront !== "xbox")) {
    return json({ error: "invalid storefront" }, 400);
  }
  const trial = await selectCalibration(db, {
    game: "fh6", storefront, arch: "x64", calibration_schema: "six_step_template_calibration_v1",
  });
  if (!trial || trial === "ambiguous") return json({ protocol: 1, state: trial || "unknown" });
  return json({ protocol: 1, state: "trial", trial });
}

// Only exact, still-published bindings qualify. An identified target may
// only try an older revision; an unidentified build gets the newest for its store.
async function selectCalibration(db: D1Database, target: Build | XboxPackage |
    Pick<Build, "game" | "storefront" | "arch" | "calibration_schema">) {
  const rows = await db.prepare(`
    SELECT build_key, profile_sha256, 1 AS trusted FROM build_profile_bindings
      JOIN (${REGISTRY_ROWS}) USING (profile_id)
    UNION ALL
    SELECT build_key, profile_sha256, 0 FROM community_calibrations
      WHERE profile_json IS NOT NULL AND expires_at > unixepoch()
  `).all<{build_key: string; profile_sha256: string; trusted: number}>();
  const rank = (v: string) => v.split(".").map(n => n.padStart(5, "0")).join("");
  const found = rows.results.flatMap(row => {
    const source = parseCommunityBuild(JSON.parse(row.build_key));
    if (!source || source.storefront !== target.storefront || source.arch !== target.arch ||
        source.game !== target.game || source.calibration_schema !== target.calibration_schema ||
        ("game_build" in target && (("package_full_name" in source) !== ("package_full_name" in target) ||
          rank(source.game_build) >= rank(target.game_build)))) return [];
    return [{ ...row, source, version: rank(source.game_build) }];
  });
  found.sort((a, b) => b.version.localeCompare(a.version) || b.trusted - a.trusted);
  const first = found[0];
  if (!first) return null;
  if (found.some(x => x.version === first.version && x.trusted === first.trusted &&
      x.profile_sha256 !== first.profile_sha256)) return "ambiguous";
  const sql = first.trusted
    ? `SELECT profile_json FROM profiles JOIN (${PUBLISHED_BUILD}) USING (profile_id) WHERE profile_sha256=?2`
    : `SELECT profile_json FROM (${COMMUNITY_ROW}) WHERE profile_sha256=?2`;
  const raw = await db.prepare(sql).bind(first.build_key, first.profile_sha256).first<string>("profile_json");
  if (!raw) throw new Error("Prior calibration changed");
  const profile = JSON.parse(raw);
  return { build: first.source, profile_sha256: first.profile_sha256, profile_id: profile.profile_id, profile };
}

export async function buildStatus(db: D1Database, request: Request): Promise<Response> {
  const query = new URL(request.url).searchParams;
  const input: Record<string, unknown> = Object.fromEntries(query);
  const size = query.get("module_size");
  if (size !== null) input.module_size = /^[1-9][0-9]{0,9}$/.test(size) ? Number(size) : null;
  const build = parseCommunityBuild(input);
  if (!build || query.size !== Object.keys(build).length) return json({ error: "invalid build identity" }, 400);
  const key = canonicalJson(build);
  const [profiles, leases, community] = await db.batch<Record<string, unknown>>([
    db.prepare(PUBLISHED_BUILD).bind(key),
    db.prepare(`SELECT expires_at FROM (${LIVE_LEASE})`).bind(key),
    db.prepare(COMMUNITY_ROW).bind(key),
  ]);
  if (profiles.results.length === 1) {
    const body = { protocol: 1, build, state: "approved", ...profiles.results[0] };
    const etag = `"${await sha256Hex(new TextEncoder().encode(JSON.stringify(body)))}"`;
    const headers = { ETag: etag, "Cache-Control": "public, no-cache, must-revalidate" };
    if (request.headers.get("If-None-Match") === etag) return new Response(null, { status: 304, headers });
    return json(body, 200, headers);
  }
  if (profiles.results.length > 1) return json({ protocol: 1, build, state: "ambiguous" });
  if (leases.results.length) return json({ protocol: 1, build, state: "in_progress", expires_at: leases.results[0].expires_at });
  const shared = community.results[0];
  if (shared?.profile_json) {
    const profile = JSON.parse(String(shared.profile_json));
    return json({ protocol: 1, build, state: "community", profile,
      profile_id: profile.profile_id, profile_sha256: shared.profile_sha256 });
  }
  if (shared) return json({ protocol: 1, build, state: "in_progress", expires_at: shared.expires_at });
  if (request.headers.get("X-KFPS-Local-Trial") === "1") {
    const trial = await previousCalibration(db, build);
    if (trial === "ambiguous") return json({ protocol: 1, build, state: "ambiguous" });
    if (trial) return json({ protocol: 1, build, state: "unknown", trial });
  }
  return json({ protocol: 1, build, state: "unknown" });
}

// Recheck the same enrolled device inside each transaction, including replays.
export const CALLER_STATUS = "SELECT status FROM helpers WHERE credential_hash = ?2 AND device_id = ?3";
export function callerStatus(db: D1Database, caller: Caller): D1PreparedStatement {
  return db.prepare("SELECT status FROM helpers WHERE credential_hash = ?1 AND device_id = ?2")
    .bind(caller.credential_hash, caller.device_id);
}
export function authFailure(rows: D1Result<Record<string, unknown>>): Response | null {
  if (!rows.results.length) return json({ error: "invalid helper credential" }, 401);
  return rows.results[0].status === "active" ? null : json({ error: "helper access is revoked" }, 403);
}

export async function leaseOperation(
  db: D1Database, caller: Caller, action: LeaseAction, body: Record<string, unknown>,
): Promise<Response> {
  const build = parseBuild(body.build);
  if (!build || body.protocol !== 1 || !isUuid(body.request_id)
      || (action === "acquire" ? body.lease_id !== undefined : !isUuid(body.lease_id))
      || Object.keys(body).length !== (action === "acquire" ? 4 : 5)) return json({ error: "invalid lease request" }, 400);
  const requestId = body.request_id.toLowerCase();
  const leaseId = action === "acquire" ? crypto.randomUUID() : (body.lease_id as string);
  const key = canonicalJson(build);

  const eligible = action === "acquire" ? `NOT EXISTS (SELECT 1 FROM live) AND NOT EXISTS (${COMMUNITY_BUSY})`
    : `EXISTS (SELECT 1 FROM live WHERE credential_hash = ?2 AND lease_id = ?4
         ${action === "renew" ? `AND expires_at < started_at + ${MAX_LIFETIME}` : ""})`;
  const start = action === "acquire" ? "unixepoch()" : "(SELECT started_at FROM live)";
  const expiry = action === "release" ? "0" : `min(unixepoch() + ${TTL}, ${start} + ${MAX_LIFETIME})`;
  const recentWrites = (helper: string) => `SELECT COUNT(*) AS count FROM build_lease_events
    WHERE helper_id = ${helper} AND recorded_at > unixepoch() - 60 AND action IN ('acquire', 'renew')`;
  const [auth, , , receipt, active, writes, published] = await db.batch<Record<string, unknown>>([
    callerStatus(db, caller),
    db.prepare(`DELETE FROM build_lease_events WHERE event_id IN
      (SELECT event_id FROM build_lease_events WHERE recorded_at <= unixepoch() - ${RETRY_WINDOW}
       ORDER BY recorded_at, event_id LIMIT 128)`),
    db.prepare(`WITH live AS (${LIVE_LEASE})
      INSERT INTO build_lease_events(build_key,credential_hash,helper_id,lease_id,request_id,action,started_at,expires_at)
      SELECT ?1,?2,?5,?4,?6,?7,${start},${expiry}
      WHERE (${CALLER_STATUS}) = 'active' AND ${eligible}
        ${action === "release" ? "" : `AND NOT EXISTS (${PUBLISHED_BUILD})
          AND (${recentWrites("?5")}) < ${LEASE_WRITES_PER_MINUTE}`}
      ON CONFLICT(credential_hash,request_id) DO NOTHING`)
      .bind(key, caller.credential_hash, caller.device_id, leaseId, caller.helper_id, requestId, action),
    db.prepare(`SELECT *, expires_at > unixepoch() AS unexpired FROM build_lease_events WHERE credential_hash = ?1 AND request_id = ?2
      AND recorded_at > unixepoch() - ${RETRY_WINDOW}`).bind(caller.credential_hash, requestId),
    db.prepare(`SELECT lease_id,expires_at FROM (${LIVE_LEASE}) UNION ALL SELECT NULL,expires_at FROM (${COMMUNITY_BUSY})`).bind(key),
    db.prepare(recentWrites("?1")).bind(caller.helper_id),
    db.prepare(PUBLISHED_BUILD).bind(key),
  ]);
  const denied = authFailure(auth);
  if (denied) return denied;
  const saved = receipt.results[0];
  if (saved && (saved.action !== action || saved.build_key !== key || (action !== "acquire" && saved.lease_id !== leaseId))) {
    return json({ error: "request id was already used" }, 409);
  }
  if (action === "acquire" && published.results.length === 1) {
    return json({ protocol: 1, build, state: "already_published", ...published.results[0] });
  }
  if (action === "acquire" && !published.results.length && active.results.length && saved?.lease_id !== active.results[0].lease_id) {
    return json({ protocol: 1, build, state: "waiting", expires_at: active.results[0].expires_at });
  }
  if (!saved && action !== "release" && Number(writes.results[0]?.count) >= LEASE_WRITES_PER_MINUTE) {
    return json({ error: "please wait before requesting another lease operation" }, 429);
  }
  if (!saved || (action !== "release" && (published.results.length || !saved.unexpired || active.results[0]?.lease_id !== saved.lease_id))) {
    return json({ error: "build lease conflict" }, 409);
  }
  if (action === "release") return json({ protocol: 1, build, state: "released" });
  return json({ protocol: 1, build, state: "leased", lease_id: saved.lease_id, expires_at: saved.expires_at });
}
