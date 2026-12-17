// Dependency-free offline route tests: Node's SQLite engine, no sockets or service process.
import assert from "node:assert/strict";
import { createHash, randomUUID } from "node:crypto";
import { mkdtempSync, readFileSync, readdirSync, rmdirSync, unlinkSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { register } from "node:module";
import { DatabaseSync } from "node:sqlite";
import { afterEach, beforeEach, test } from "node:test";

// Node 22's type stripping needs the suffix that the production bundler supplies.
register("data:text/javascript," + encodeURIComponent(`
  export function resolve(id, ctx, next) {
    return next(id.startsWith("./") && ctx.parentURL?.endsWith(".ts") ? id + ".ts" : id, ctx);
  }`));
const worker = (await import("../src/index.ts")).default;
const { createAdminSignatureForTesting } = await import("../src/admin_auth.ts");
let outbound = 0;
globalThis.fetch = () => { outbound++; throw Error("outbound fetch forbidden"); };
let sql, db, beforeBatch;

function statement(query, args = []) {
  const parameters = Object.fromEntries(args.map((value, i) => [String(i + 1), value]));
  const rows = () => sql.prepare(query).all(parameters);
  return {
    bind: (...values) => statement(query, values),
    all: () => ({ results: rows() }),
    first: (column) => { const row = rows()[0]; return (column ? row?.[column] : row) ?? null; },
    run: () => ({ results: [], meta: sql.prepare(query).run(parameters) }),
    execute() { return /^\s*SELECT/i.test(query) ? this.all() : this.run(); },
  };
}
const adminSecret = "offline-only-admin-secret-more-than-32-bytes";
beforeEach(() => {
  sql = new DatabaseSync(":memory:");
  sql.exec("PRAGMA foreign_keys=ON");
  const migrations = new URL("../migrations/", import.meta.url);
  for (const name of readdirSync(migrations).sort()) sql.exec(readFileSync(new URL(name, migrations), "utf8"));
  db = { prepare: statement, batch(queries) {
    beforeBatch?.();
    sql.exec("BEGIN IMMEDIATE");
    try { const results = queries.map(q => q.execute()); sql.exec("COMMIT"); return results; }
    catch (error) { sql.exec("ROLLBACK"); throw error; }
  } };
  beforeBatch = null;
});
afterEach(() => { sql.close(); assert.equal(outbound, 0); });
function call(path, body, headers = {}) {
  const request = new Request("https://offline.invalid" + path,
    { headers, method: body === undefined ? "GET" : "POST", body: body === undefined ? undefined : JSON.stringify(body) });
  return worker.fetch(request, { DB: db, ADMIN_HMAC_SECRET: adminSecret,
    COMMUNITY_WRITE_LIMITER: { limit: async () => ({ success: true }) } }, {
    waitUntil() { throw Error("background work forbidden"); },
  });
}
async function admin(path, body) {
  const ts = String(Math.floor(Date.now() / 1000)), id = randomUUID();
  return call(path, body, { "X-KFPS-Admin-Timestamp": ts, "X-KFPS-Admin-Request-Id": id,
    "X-KFPS-Admin-Signature": await createAdminSignatureForTesting("POST", path, ts, id, JSON.stringify(body), adminSecret) });
}
async function helper(name) {
  const created = await (await admin("/v1/admin/helpers/create", { name })).json();
  const device_id = createHash("sha256").update(name).digest("hex");
  const { credential } = await (await call("/v1/enroll", { protocol: 1, enrollment_code: created.enrollment_code, device_id })).json();
  assert.ok(credential);
  return { helper_id: created.helper_id, device_id, headers: { Authorization: "Bearer " + credential } };
}
const legacyIdentity = { game: "fh6", game_build: "3.398.92.0", module_size: 187904000 };
const build = { ...legacyIdentity, storefront: "steam", arch: "x64",
  calibration_schema: "six_step_template_calibration_v1", exe_sha256: "a".repeat(64) };
const xbox = { ...build, storefront: "xbox", exe_sha256: "b".repeat(64) };
const sample = { ...legacyIdentity, descriptor_offset: 12345, vtable_offsets: [67890], update_code: "sample",
  evidence: { workflow: "six_step_template_calibration", confidence: "high", scan_count: 6,
    distinct_counts: [3000, 2997, 2994, 2991, 2988, 2985] } };
const statusPath = "/v1/builds/status?" + new URLSearchParams(build);
const lookup = (identity, headers) => call("/v1/builds/status?" + new URLSearchParams(identity), undefined, headers);
const status = (headers) => call(statusPath, undefined, headers);
const lease = (h, action, more = {}) => call("/v1/builds/" + action, {
  protocol: 1, device_id: h.device_id, build, request_id: randomUUID(), ...more,
}, h.headers);
const submit = (h, profile = sample, lease_id, identity = lease_id ? build : undefined) => call("/v1/submit", {
  protocol: 1, device_id: h.device_id, profile, lease_id, build: identity,
}, h.headers);
const scalar = query => Object.values(sql.prepare(query).get())[0];
const ok = async response => { assert.equal(response.status, 200); return response.json(); };

test("the public write limiter runs before D1 and separates actions without storing addresses", async () => {
  const keys = [];
  const limiter = { limit: async ({ key }) => { keys.push(key); return { success: false }; } };
  for (const action of ["acquire", "acquire", "release"]) {
    const request = new Request("https://offline.invalid/v1/builds/community/" + action, {
      method: "POST", headers: { "CF-Connecting-IP": "192.0.2.1" }, body: "{}",
    });
    const res = await worker.fetch(request, { COMMUNITY_WRITE_LIMITER: limiter });
    assert.equal(res.status, 429);
    assert.equal(res.headers.get("Retry-After"), "60");
  }
  assert.equal(keys[0], keys[1]);
  assert.notEqual(keys[0], keys[2]);
  assert.ok(keys.every(key => !key.includes("192.0.2.1")));
  assert.equal(scalar("SELECT COUNT(*) FROM community_calibrations"), 0);
});

test("the registry accepts the edge's weak validator only for the same content", async () => {
  const path = "/v1/RTTI.dat";
  const tag = (await call(path)).headers.get("ETag");
  assert.equal((await call(path, undefined, { "If-None-Match": "W/" + tag })).status, 304);
  assert.equal((await call(path, undefined, { "If-None-Match": 'W/"other"' })).status, 200);
});

test("exact public key only; metadata misses and errors cannot be cached as approval", async () => {
  const miss = await status();
  assert.equal(miss.headers.get("Cache-Control"), "no-store");
  assert.deepEqual(await ok(miss), { protocol: 1, build, state: "unknown" });
  for (const url of [statusPath + "&game=fh6", statusPath.replace("187904000", "1e8"),
    statusPath.replace("3.398.92.0", ""), statusPath.replace("fh6", "FH6"), statusPath + "&owner=x"]) {
    assert.equal((await call(url)).status, 400, url);
  }
  assert.equal((await call("/v1/builds/acquire", {})).status, 401);
  const h = await helper("invalid");
  for (const bad of [legacyIdentity, { ...build, storefront: "unknown" }, { ...build, exe_sha256: "A".repeat(64) },
    { ...build, arch: "arm64" }, { ...build, calibration_schema: "unknown" }, { ...build, game_build: "3.0398.92.0" },
    { ...build, game_build: "3.65536.92.0" }, { ...build, exe_sha256: "abc" }]) {
    assert.equal((await lookup(bad)).status, 400);
    assert.equal((await lease(h, "acquire", { build: bad })).status, 400);
    assert.equal((await submit(h, sample, randomUUID(), bad)).status, 400);
  }
  assert.equal((await submit(h, sample, undefined, build)).status, 400);
  assert.equal((await call("/v1/submit", { protocol: 1, device_id: h.device_id, profile: sample, lease_id: randomUUID() }, h.headers)).status, 400);
});

test("competing acquires yield one grant; retry cannot preempt, renew, or leak authority", async () => {
  const [a, b] = await Promise.all([helper("a"), helper("b")]);
  const request_id = randomUUID();
  const pair = await Promise.all([lease(a, "acquire", { request_id }), lease(b, "acquire", { request_id })]);
  const outcomes = await Promise.all(pair.map(ok));
  assert.deepEqual(outcomes.map(r => r.state).sort(), ["leased", "waiting"]);
  const win = outcomes.findIndex(r => r.state === "leased"), owner = [a,b][win], other = [b,a][win];
  const grant = outcomes[win];
  assert.deepEqual(outcomes[1-win], { protocol: 1, build, state: "waiting", expires_at: grant.expires_at });
  assert.equal(scalar("SELECT expires_at-started_at FROM build_lease_events"), 300);
  assert.deepEqual(await ok(await lease(owner, "acquire", { request_id })), grant);
  assert.equal((await ok(await lease(owner, "acquire"))).state, "waiting");
  assert.equal((await lease(owner, "acquire", { ttl: 50000 })).status, 400);
  assert.equal((await lease(owner, "acquire", { device_id: other.device_id })).status, 401);
  assert.equal((await lease(other, "release", { lease_id: grant.lease_id })).status, 409);
  assert.equal((await lease(other, "renew", { lease_id: grant.lease_id })).status, 409);
  assert.equal((await lease(owner, "release", { lease_id: grant.lease_id, request_id })).status, 409);
  assert.deepEqual(await ok(await status()), { protocol: 1, build, state: "in_progress", expires_at: grant.expires_at });
  assert.equal(scalar("SELECT count(*) FROM build_lease_events"), 1);
});

test("bounded renewal; expired release/renew/submit cannot alter a successor", async () => {
  const h = await helper("owner"), b = await helper("next");
  const { lease_id } = await ok(await lease(h, "acquire"));
  sql.exec("UPDATE build_lease_events SET started_at=unixepoch()-1700, expires_at=unixepoch()+3");
  const args = { lease_id, request_id: randomUUID() };
  const renewed = await ok(await lease(h, "renew", args));
  assert.equal(scalar("SELECT expires_at-started_at FROM build_lease_events ORDER BY event_id DESC LIMIT 1"), 1800);
  assert.deepEqual(await ok(await lease(h, "renew", args)), renewed);
  assert.equal((await lease(h, "renew", { lease_id })).status, 409);
  sql.exec("UPDATE build_lease_events SET expires_at=unixepoch()");
  assert.equal((await ok(await status())).state, "unknown");
  assert.equal((await lease(h, "renew", args)).status, 409);
  const successor = await ok(await lease(b, "acquire"));
  assert.notEqual(successor.lease_id, lease_id);
  assert.equal((await lease(h, "release", { lease_id })).status, 409);
  assert.equal((await submit(h, sample, lease_id)).status, 409);
  assert.equal((await submit(h)).status, 409);
  assert.equal(scalar("SELECT count(*) FROM profiles"), 0);
});

test("release replay and spent acquire across a new grant do not change it", async () => {
  const h = await helper("helper"), id = { request_id: randomUUID() };
  const { lease_id } = await ok(await lease(h, "acquire", id));
  const args = { lease_id, request_id: randomUUID() };
  const released = await ok(await lease(h, "release", args));
  assert.deepEqual(released, { protocol: 1, build, state: "released" });
  await ok(await lease(h, "acquire"));
  assert.deepEqual(await ok(await lease(h, "release", args)), released);
  assert.equal((await ok(await lease(h, "acquire", id))).state, "waiting");
  assert.equal((await ok(await status())).state, "in_progress");
});

test("operation quota bounds new writes but never blocks retries or release", async () => {
  const h = await helper("quota"), initial = { request_id: randomUUID() };
  const { lease_id } = await ok(await lease(h, "acquire", initial));
  for (let n = 0; n < 19; n++) await ok(await lease(h, "renew", { lease_id }));
  assert.equal((await lease(h, "renew", { lease_id })).status, 429);
  assert.equal((await lease(h, "acquire", initial)).status, 200);
  await ok(await lease(h, "release", { lease_id }));
  assert.equal(scalar("SELECT count(*) FROM build_lease_events"), 21);
});

test("admin bootstrap cannot create a binding; replacing a bound revision invalidates it", async () => {
  const h = await helper("bootstrap"), id = { request_id: randomUUID() };
  const { lease_id } = await ok(await lease(h, "acquire", id));
  await ok(await admin("/v1/admin/registry/bootstrap", { registry: {
    format: "kfps_fh6_rtti_registry_v1", profiles: [sample],
  } }));
  assert.equal((await ok(await status())).state, "in_progress");
  await ok(await submit(h, sample, lease_id));
  const etag = (await status()).headers.get("ETag");
  assert.ok(etag);
  for (const profile of [{ ...sample, calibrator_version: "admin replacement" }, sample]) {
    await ok(await admin("/v1/admin/registry/bootstrap", { registry: {
      format: "kfps_fh6_rtti_registry_v1", profiles: [profile],
    } }));
    assert.equal((await ok(await status({ "If-None-Match": etag }))).state, "unknown");
  }
});

test("trusted submit consumes only its grant; retry, wrong build and rejected evidence", async () => {
  const h = await helper("helper"), b = await helper("other");
  const { lease_id } = await ok(await lease(h, "acquire"));
  assert.equal((await submit(h)).status, 409);
  assert.equal((await submit(b, sample, lease_id)).status, 409);
  assert.equal((await submit(h, { ...sample, game_build: "another" }, lease_id)).status, 400);
  assert.equal((await submit(h, { ...sample, evidence: {} }, lease_id)).status, 400);
  assert.equal((await ok(await status())).state, "in_progress");
  const [first, second] = await Promise.all([submit(h, sample, lease_id), submit(h, sample, lease_id)]);
  const results = await Promise.all([ok(first), ok(second)]);
  assert.deepEqual(results.map(r => r.github_sync).sort(), ["queued", "unchanged"]);
  const { profile_id, updated_utc } = results[0];
  assert.equal(results[1].updated_utc, updated_utc);
  assert.equal((await submit(h, { ...sample, calibrator_version: "other" }, lease_id)).status, 409);
  assert.equal(scalar("SELECT count(*) FROM submissions WHERE accepted=1"), 1);
  assert.equal(scalar("SELECT count(*) FROM github_sync_outbox"), 1);
  const hit = await status(), tag = hit.headers.get("ETag");
  assert.ok(tag);
  assert.match(hit.headers.get("Cache-Control"), /must-revalidate/);
  const entry = (await ok(await call("/v1/RTTI.dat"))).profiles[0];
  const sortedKeys = [...Object.keys(entry), ...Object.keys(entry.evidence)].sort();
  const profile_sha256 = createHash("sha256").update(JSON.stringify(entry, sortedKeys)).digest("hex");
  assert.deepEqual(await ok(hit), { protocol: 1, build, state: "approved", profile_id, profile_sha256 });
  assert.equal(entry.profile_id, profile_id);
  const same = await status({ "If-None-Match": tag });
  assert.equal(same.status, 304);
  assert.equal(await same.text(), "");
  for (const otherKey of [statusPath.replace(build.game_build, "3.398.92.1"),
    statusPath.replace(String(build.module_size), String(build.module_size + 1))]) {
    const miss = await call(otherKey, undefined, { "If-None-Match": tag });
    assert.equal(miss.headers.get("ETag"), null);
    assert.equal((await ok(miss)).state, "unknown");
  }
  assert.deepEqual(await ok(await lease(h, "acquire")), { protocol: 1, build, state: "already_published", profile_id, profile_sha256 });
  assert.equal((await lease(h, "renew", { lease_id })).status, 409);
  // An unrelated legacy entry with the same displayed version/size is not a binding.
  await ok(await submit(h, { ...sample, update_code: "different" }));
  assert.equal((await status({ "If-None-Match": tag })).status, 304);
  assert.equal(scalar("SELECT count(*) FROM build_profile_bindings"), 1);
});

test("Steam/Xbox: identical displayed version and size confer neither a grant nor approval across identities", async () => {
  const [steamHelper, xboxHelper] = await Promise.all([helper("steam"), helper("xbox")]);
  const req = { request_id: randomUUID() };
  const steamGrant = await ok(await lease(steamHelper, "acquire", req));
  assert.equal((await lease(steamHelper, "acquire", { ...req, build: xbox })).status, 409);
  const xboxGrant = await ok(await lease(xboxHelper, "acquire", { build: xbox }));
  assert.equal(steamGrant.state, "leased");
  assert.equal(xboxGrant.state, "leased");
  assert.notEqual(steamGrant.lease_id, xboxGrant.lease_id);
  assert.equal((await lease(steamHelper, "release", { build: xbox, lease_id: steamGrant.lease_id })).status, 409);
  assert.equal((await submit(steamHelper, sample, steamGrant.lease_id, xbox)).status, 409);
  const steamProfile = await ok(await submit(steamHelper, sample, steamGrant.lease_id));
  const tag = (await status()).headers.get("ETag");
  for (const other of [{ ...build, storefront: "xbox" }, { ...build, exe_sha256: xbox.exe_sha256 }, xbox]) {
    const miss = await lookup(other, { "If-None-Match": tag });
    assert.equal(miss.headers.get("ETag"), null);
    assert.equal((await ok(miss)).state, other === xbox ? "in_progress" : "unknown");
    assert.equal((await submit(steamHelper, sample, steamGrant.lease_id, other)).status, 409);
  }
  const xboxProfile = await ok(await submit(xboxHelper, { ...sample, update_code: "independent" }, xboxGrant.lease_id, xbox));
  assert.notEqual(xboxProfile.profile_id, steamProfile.profile_id);
  assert.equal((await ok(await lookup(xbox, { "If-None-Match": tag }))).profile_id, xboxProfile.profile_id);
  assert.equal((await ok(await status())).profile_id, steamProfile.profile_id);
});

test("same legacy profile ID can bind two identities only through independent attestations of the exact revision", async () => {
  const h = await helper("two-copies");
  const steamGrant = await ok(await lease(h, "acquire"));
  await ok(await submit(h, sample, steamGrant.lease_id));
  const steam = await ok(await status());
  assert.equal((await ok(await lookup(xbox))).state, "unknown");
  const xboxGrant = await ok(await lease(h, "acquire", { build: xbox }));
  assert.equal((await submit(h, { ...sample, calibrator_version: "other revision" }, xboxGrant.lease_id, xbox)).status, 409);
  assert.deepEqual(await ok(await status()), steam);
  await ok(await submit(h, sample, xboxGrant.lease_id, xbox));
  assert.deepEqual(await ok(await lookup(xbox)), { ...steam, build: xbox });
  assert.equal(scalar("SELECT count(DISTINCT submission_id) FROM build_profile_bindings"), 2);
  assert.equal(scalar("SELECT count(*) FROM profiles"), 1);
});

test("binding failure rolls back the accepted submission, outbox, lease completion and profile", async () => {
  const h = await helper("binding-failure");
  const grant = await ok(await lease(h, "acquire"));
  sql.exec("CREATE TRIGGER fail_binding BEFORE INSERT ON build_profile_bindings BEGIN SELECT RAISE(ABORT,'offline fault'); END");
  assert.equal((await submit(h, sample, grant.lease_id)).status, 500);
  for (const name of ["profiles", "submissions", "github_sync_outbox", "registry_state", "build_profile_bindings"]) {
    assert.equal(scalar("SELECT count(*) FROM " + name), 0);
  }
  assert.equal((await ok(await status())).state, "in_progress");
  sql.exec("DROP TRIGGER fail_binding");
  await ok(await submit(h, sample, grant.lease_id));
  assert.equal((await ok(await status())).state, "approved");
});

test("revocation before the transaction denies a write; reenrollment does not inherit authority", async () => {
  const h = await helper("revoked");
  const { lease_id } = await ok(await lease(h, "acquire"));
  beforeBatch = () => { beforeBatch = null; sql.exec("UPDATE helpers SET status='revoked'"); };
  assert.equal((await submit(h, sample, lease_id)).status, 403);
  assert.equal((await lease(h, "release", { lease_id })).status, 403);
  const reset = await ok(await admin("/v1/admin/helpers/mutate", { helper_id: h.helper_id, action: "reset_enrollment" }));
  const replacement = await ok(await call("/v1/enroll", { protocol: 1, enrollment_code: reset.enrollment_code, device_id: h.device_id }));
  assert.equal((await lease(h, "renew", { lease_id })).status, 401);
  const fresh = { ...h, headers: { Authorization: "Bearer " + replacement.credential } };
  assert.equal((await lease(fresh, "release", { lease_id })).status, 409);
  assert.equal((await submit(fresh, sample, lease_id)).status, 409);
  assert.equal(scalar("SELECT count(*) FROM profiles"), 0);
});

test("an outbox failure rolls back publication and completion; the original lease can retry", async () => {
  const h = await helper("retry");
  const { lease_id } = await ok(await lease(h, "acquire"));
  sql.exec("CREATE TRIGGER break_outbox BEFORE INSERT ON github_sync_outbox BEGIN SELECT RAISE(ABORT,'offline fault'); END");
  assert.equal((await submit(h, sample, lease_id)).status, 500);
  for (const name of ["profiles", "submissions", "github_sync_outbox", "registry_state", "build_profile_bindings"]) {
    assert.equal(scalar("SELECT count(*) FROM " + name), 0);
  }
  assert.equal(scalar("SELECT submit_count FROM helpers"), 0);
  assert.equal((await ok(await status())).state, "in_progress");
  sql.exec("DROP TRIGGER break_outbox");
  assert.equal((await submit(h, sample, lease_id)).status, 200);
});

test("rolling submission cap still applies under contention; exact receipt can retry at cap", async () => {
  const h = await helper("limits");
  const { lease_id } = await ok(await lease(h, "acquire"));
  await ok(await submit(h, sample, lease_id));
  const attempts = await Promise.all(Array.from({ length: 20 }, () => submit(h)));
  assert.equal(attempts.filter(r => r.status === 200).length, 19);
  assert.equal(attempts.filter(r => r.status === 429).length, 1);
  await ok(await submit(h, sample, lease_id));
  assert.equal(scalar("SELECT count(*) FROM submissions"), 20);
});

test("lookup uses the current public 64, not evicted or versionless historical entries", async () => {
  const h = await helper("legacy");
  await ok(await submit(h));
  await ok(await submit(h, { ...sample, game_build: "", update_code: "legacy" }));
  assert.equal((await ok(await status())).state, "unknown");
  const { lease_id } = await ok(await lease(h, "acquire"));
  await ok(await submit(h, sample, lease_id));
  assert.equal((await ok(await status())).state, "approved");
  const profiles = Array.from({ length: 64 }, (_, n) => ({ ...sample, game_build: "another", update_code: "other" + n }));
  const payload = { registry: { format: "kfps_fh6_rtti_registry_v1", profiles } };
  assert.equal((await call("/v1/admin/registry/bootstrap", payload)).status, 401);
  // Set fixture rows in the past so eviction does not depend on clock resolution.
  sql.exec("UPDATE profiles SET updated_at='2000-01-01'");
  await ok(await admin("/v1/admin/registry/bootstrap", payload));
  assert.equal((await ok(await status())).state, "unknown");
  await ok(await submit(h));
  assert.equal((await ok(await status())).state, "unknown");
  await ok(await lease(h, "acquire"));
});

test("no successful leased submission without a binding visible at commit", async () => {
  const h = await helper("visibility");
  const profiles = Array.from({ length: 64 }, (_, n) => ({ ...sample, update_code: "before" + n }));
  await ok(await admin("/v1/admin/registry/bootstrap", { registry: { format: "kfps_fh6_rtti_registry_v1", profiles } }));
  const { lease_id } = await ok(await lease(h, "acquire"));
  sql.exec("UPDATE profiles SET updated_at='2999-01-01'");
  assert.equal((await submit(h, sample, lease_id)).status, 409);
  assert.equal(scalar("SELECT count(*) FROM submissions"), 0);
  assert.equal(scalar("SELECT count(*) FROM build_profile_bindings"), 0);
  assert.equal((await ok(await status())).state, "in_progress");
  sql.exec("UPDATE profiles SET updated_at='2000-01-01'");
  await ok(await submit(h, sample, lease_id));
  assert.equal((await ok(await status())).state, "approved");
});

test("v3 migration preserves prior publication; reopening the database preserves grant and receipt", async () => {
  const dir = mkdtempSync(join(tmpdir(), "worker-reopen-")), filename = join(dir, "test.sqlite");
  const migrations = new URL("../migrations/", import.meta.url);
  sql.close();
  sql = new DatabaseSync(filename);
  try {
    for (const name of readdirSync(migrations).sort().filter(name => /^000[1-3]_/.test(name))) {
      sql.exec(readFileSync(new URL(name, migrations), "utf8"));
    }
    const h = await helper("migrate");
    const { normalizeProfile } = await import("../src/registry.ts");
    const previous = await normalizeProfile(sample, true);
    sql.prepare("INSERT INTO profiles(profile_id,profile_json,created_at,updated_at) VALUES (?,?,'prior','prior')")
      .run(previous.profile_id, JSON.stringify(previous));
    const priorRegistry = await (await call("/v1/RTTI.dat")).text();
    for (const name of readdirSync(migrations).sort().filter(name => name >= "0004_")) {
      sql.exec(readFileSync(new URL(name, migrations), "utf8"));
    }
    assert.equal(await (await call("/v1/RTTI.dat")).text(), priorRegistry);
    assert.equal((await ok(await status())).state, "unknown");
    const args = { request_id: randomUUID() };
    const grant = await ok(await lease(h, "acquire", args));
    sql.close(); sql = new DatabaseSync(filename);
    assert.deepEqual(await ok(await lease(h, "acquire", args)), grant);
    await ok(await submit(h, sample, grant.lease_id));
    sql.close(); sql = new DatabaseSync(filename);
    const retry = await ok(await submit(h, sample, grant.lease_id));
    assert.equal((await ok(await status())).state, "approved");
    assert.equal(retry.github_sync, "unchanged");
    assert.equal(scalar("SELECT count(*) FROM submissions"), 1);
  } finally {
    sql.close();
    sql = new DatabaseSync(":memory:");
    unlinkSync(filename);
    rmdirSync(dir);
  }
});

const community = (action, token, profile, identity = build) =>
  call("/v1/builds/community/" + action, { protocol: 1, build: identity, token, profile });
const token1 = "1".repeat(64), token2 = "2".repeat(64);
const { normalizeProfile } = await import("../src/registry.ts");

const latestPath = "/v1/builds/latest?storefront=steam";
const latest = async () => ok(await call(latestPath));

test("latest is a read-only Steam trial, not an exact status or a public reservation", async () => {
  for (const suffix of ["", "?storefront=other", "?storefront=steam&storefront=steam", "?storefront=steam&extra=1"]) {
    assert.equal((await call("/v1/builds/latest" + suffix)).status, 400);
  }
  assert.equal((await call(latestPath, {})).status, 404);
  assert.deepEqual(await latest(), { protocol: 1, state: "unknown" });
  const h = await helper("registered");
  await ok(await submit(h)); // Unbound legacy profiles have no storefront.
  assert.equal((await latest()).state, "unknown");
  const { lease_id } = await ok(await lease(h, "acquire"));
  assert.equal((await latest()).state, "unknown");
  await ok(await submit(h, sample, lease_id));
  const response = await call(latestPath);
  assert.equal(response.headers.get("Cache-Control"), "no-store");
  const result = await ok(response);
  const { profile_id, profile_sha256 } = await ok(await status());
  const profile = (await ok(await call("/v1/RTTI.dat"))).profiles.find(p => p.profile_id === profile_id);
  assert.deepEqual(result, { protocol: 1, state: "trial", trial: { build, profile_id, profile_sha256, profile } });
  assert.equal(scalar("SELECT COUNT(*) FROM community_calibrations"), 0);
  assert.equal(scalar("SELECT COUNT(*) FROM build_lease_events"), 2);
});

test("latest ranks numeric Steam versions, rejects ties, ignores Xbox, busy and expired entries", async () => {
  const share = async (identity, update_code) => {
    await ok(await community("acquire", token1, undefined, identity));
    const profile = await normalizeProfile({ ...sample, game_build: identity.game_build, update_code }, true);
    await ok(await community("submit", token1, profile, identity));
  };
  await share({ ...xbox, game_build: "9.0.0.0" }, "Xbox");
  assert.equal((await latest()).state, "unknown");
  const latestXbox = async () => ok(await call("/v1/builds/latest?storefront=xbox"));
  assert.equal((await latestXbox()).trial.profile.update_code, "Xbox");
  const pkg = { game: "fh6", game_build: "10.0.0.0", storefront: "xbox", arch: "x64",
    calibration_schema: build.calibration_schema, package_full_name: "Microsoft.ForteBaseGame_10.0.0.0_x64__8wekyb3d8bbwe" };
  await share(pkg, "package");
  assert.deepEqual((await latestXbox()).trial.build, pkg);
  assert.equal((await latest()).state, "unknown");
  const recent = { ...build, game_build: "3.10.0.0" };
  await share(recent, "new");
  await share({ ...build, game_build: "3.9.0.0" }, "old");
  await ok(await community("acquire", token2, undefined, build));
  const result = await latest();
  assert.deepEqual(result.trial.build, recent);
  assert.equal(result.trial.profile.update_code, "new");
  assert.equal((await ok(await lookup(recent, { "X-KFPS-Local-Trial": "1" }))).state, "community");
  await share({ ...recent, exe_sha256: "c".repeat(64) }, "disputed");
  assert.deepEqual(await latest(), { protocol: 1, state: "ambiguous" });
  sql.exec("UPDATE community_calibrations SET expires_at=0 WHERE json_extract(build_key, '$.game_build')='3.10.0.0'");
  assert.equal((await latest()).trial.profile.update_code, "old");
  sql.exec("UPDATE community_calibrations SET expires_at=0");
  assert.equal((await latest()).state, "unknown");
});

test("public race, replay and non-owner cancellation never expose credentials or grant two runs", async () => {
  const grant = await ok(await community("acquire", token1));
  assert.equal(grant.state, "leased");
  assert.deepEqual(await ok(await community("acquire", token1)), grant);
  assert.equal((await ok(await community("acquire", token2))).state, "waiting");
  assert.equal((await community("renew", token2)).status, 409);
  assert.equal((await community("submit", token2, await normalizeProfile(sample, true))).status, 409);
  await ok(await community("release", token2));
  const held = await ok(await status());
  assert.equal(held.state, "in_progress");
  assert.ok(!JSON.stringify(held).includes(token1));
  assert.equal((await ok(await lease(await helper("waiter"), "acquire"))).state, "waiting");
  assert.equal((await ok(await community("acquire", token2, undefined, xbox))).state, "leased");
  await ok(await community("renew", token1));
  sql.exec("UPDATE community_calibrations SET expires_at=0");
  assert.equal((await community("renew", token1)).status, 409);
  assert.equal((await ok(await community("acquire", token2))).state, "leased");
  await ok(await community("release", token1));
  await ok(await community("renew", token2));
  await ok(await community("release", token2));
  assert.equal((await ok(await status())).state, "unknown");
});

test("reject malformed or incomplete public input; store only one exact normalized candidate", async () => {
  const p = await normalizeProfile(sample, true);
  assert.equal((await community("acquire", "bad")).status, 400);
  await ok(await community("acquire", token1));
  for (const bad of [{...p, game_build:"2.0.0.0"}, {...p, evidence:{}}, {...p, profile_id:"bad"},
    {...p, extra:"private"}, {...p, module_size: 1024}]) {
    assert.equal((await community("submit", token1, bad)).status, 400);
  }
  const simultaneous = await Promise.all([0,1,2].map(() => community("submit", token1, p)));
  assert.deepEqual((await Promise.all(simultaneous.map(ok))).map(r => r.state).sort(), ["duplicate","duplicate","shared"]);
  const second = {...p, created_utc:"later", calibrator_version:"new"};
  assert.equal((await ok(await community("submit", token2, second))).state, "duplicate");
  const different = await normalizeProfile({...sample,update_code:"different"},true);
  assert.equal((await community("submit",token2,different)).status,409);
  assert.equal((await ok(await community("acquire",token2))).state,"already_published");
  assert.equal((await ok(await lookup(xbox))).state,"unknown");
  const result = await ok(await status());
  assert.equal(result.state, "community");
  assert.deepEqual(result.profile,p);
  for (const table of ["profiles","submissions","github_sync_outbox","helpers","build_profile_bindings"]) {
    assert.equal(scalar("SELECT count(*) FROM "+table),0);
  }
  assert.equal(scalar("SELECT count(*) FROM community_calibrations"),1);
  assert.equal(scalar("SELECT owner_hash FROM community_calibrations"),null);
});

test("trusted contribution takes precedence and removes superseded community data", async () => {
  const h = await helper("upgrade");
  const p = await normalizeProfile(sample, true);
  await ok(await community("acquire", token1));
  await ok(await community("submit", token1, p));
  const grant = await ok(await lease(h,"acquire"));
  await ok(await submit(h,sample,grant.lease_id));
  assert.equal((await ok(await status())).state,"approved");
  assert.equal(scalar("SELECT count(*) FROM community_calibrations"),0);
  assert.equal((await ok(await community("acquire",token2))).state,"already_published");
  assert.equal((await ok(await community("submit",token2,p))).state,"duplicate");
  sql.exec("DELETE FROM build_profile_bindings");
  assert.equal((await ok(await status())).state,"unknown");
});

test("Xbox package identity is independent of Steam, legacy Xbox, and other package versions", async () => {
  const pkg = { game: "fh6", storefront: "xbox", game_build: build.game_build, arch: "x64",
    calibration_schema: build.calibration_schema, package_full_name: "Microsoft.ForteBaseGame_3.398.92.0_x64__8wekyb3d8bbwe" };
  const newer = { ...pkg, game_build: "3.398.93.0", package_full_name: pkg.package_full_name.replace(".92.", ".93.") };
  const p = await normalizeProfile(sample, true);
  assert.equal((await ok(await lookup(pkg))).state, "unknown");
  assert.equal((await ok(await community("acquire", token1, undefined, pkg))).state, "leased");
  assert.equal((await ok(await community("acquire", token2, undefined, pkg))).state, "waiting");
  assert.equal((await ok(await lookup(pkg))).state, "in_progress");
  assert.equal((await community("submit", token1, { ...p, game_build: newer.game_build }, pkg)).status, 400);
  assert.equal((await ok(await community("renew", token1, undefined, pkg))).state, "leased");
  assert.equal((await ok(await community("submit", token1, p, pkg))).state, "shared");
  assert.equal((await ok(await community("submit", token2, p, pkg))).state, "duplicate");
  const shared = await ok(await lookup(pkg));
  assert.equal(shared.state, "community");
  assert.deepEqual(shared.build, pkg);
  assert.deepEqual(shared.profile, p);
  for (const other of [build, xbox, newer]) assert.equal((await ok(await lookup(other))).state, "unknown");
  const invalid = [{ storefront: "steam" }, { game_build: "3.398.93.0" }, { arch: "arm64" },
    { package_full_name: pkg.package_full_name.replace("ForteBaseGame", "Other") },
    { package_full_name: pkg.package_full_name.slice(0, -1) }, { module_size: build.module_size },
    { exe_sha256: build.exe_sha256 }, { calibration_schema: "new" }, { game_build: "3.398.092.0" }];
  for (const delta of invalid) {
    const bad = { ...pkg, ...delta };
    assert.equal((await lookup(bad)).status, 400);
    assert.equal((await community("acquire", token2, undefined, bad)).status, 400);
  }
  assert.equal((await call("/v1/builds/status?" + new URLSearchParams(pkg) + "&game=fh6")).status, 400);
  assert.equal((await lease(await helper("package"), "acquire", { build: pkg })).status, 400);
});
