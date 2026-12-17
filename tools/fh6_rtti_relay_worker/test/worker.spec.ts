import { env, SELF } from "cloudflare:test";
import { beforeEach, describe, expect, it } from "vitest";
import { normalizeProfile } from "../src/registry";
import { createAdminSignatureForTesting } from "../src/admin_auth";
import { dispatchPendingGithubSync } from "../src/github_sync";

const ADMIN_SECRET = "test-rtti-admin-secret-that-is-longer-than-thirty-two-characters";

function validProfile(): Record<string, unknown> {
  return {
    game: "fh6",
    module_size: 187904000,
    descriptor_offset: 173585832,
    vtable_offsets: [116506584],
    update_code: "82282983460368",
    base_class_count: 4,
    game_build: "3.398.92.0",
    created_utc: "2026-07-15T12:33:37Z",
    calibrator_version: "3.0.0",
    evidence: {
      workflow: "six_step_template_calibration",
      confidence: "high",
      scan_count: 6,
      distinct_counts: [3000, 2997, 2994, 2991, 2988, 2985],
    },
  };
}

async function adminFetch(path: string, method = "GET", body = ""): Promise<Response> {
  const timestamp = String(Math.floor(Date.now() / 1000));
  const requestId = crypto.randomUUID();
  const signature = await createAdminSignatureForTesting(method, path, timestamp, requestId, body, ADMIN_SECRET);
  return SELF.fetch(`https://rtti.test${path}`, {
    method,
    headers: {
      "Content-Type": "application/json",
      "X-KFPS-Admin-Timestamp": timestamp,
      "X-KFPS-Admin-Request-Id": requestId,
      "X-KFPS-Admin-Signature": signature,
    },
    body: method === "GET" ? undefined : body,
  });
}

async function createAndEnroll(name = "Trusted Helper") {
  const createdResponse = await adminFetch("/v1/admin/helpers/create", "POST", JSON.stringify({ name }));
  expect(createdResponse.status).toBe(201);
  const created = await createdResponse.json() as { helper_id: string; enrollment_code: string };
  const deviceId = "a".repeat(64);
  const enrolledResponse = await SELF.fetch("https://rtti.test/v1/enroll", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ protocol: 1, enrollment_code: created.enrollment_code, device_id: deviceId }),
  });
  expect(enrolledResponse.status).toBe(200);
  const enrolled = await enrolledResponse.json() as { credential: string };
  return { ...created, deviceId, credential: enrolled.credential };
}

beforeEach(async () => {
  await env.DB.batch([
    env.DB.prepare("DELETE FROM community_calibrations"),
    env.DB.prepare("DELETE FROM build_profile_bindings"),
    env.DB.prepare("DELETE FROM build_lease_events"),
    env.DB.prepare("DELETE FROM github_sync_outbox"),
    env.DB.prepare("DELETE FROM submissions"),
    env.DB.prepare("DELETE FROM profiles"),
    env.DB.prepare("DELETE FROM helpers"),
    env.DB.prepare("DELETE FROM auto_enrollment_campaigns"),
    env.DB.prepare("DELETE FROM registry_state"),
    env.DB.prepare("DELETE FROM admin_events"),
  ]);
});

describe("FH6 RTTI relay", () => {
  const latest = async (storefront: "steam" | "xbox") => {
    const response = await SELF.fetch("https://rtti.test/v1/builds/latest?storefront=" + storefront);
    expect(response.status).toBe(200);
    expect(response.headers.get("Cache-Control")).toBe("no-store");
    return response.json();
  };

  it("offers a prior calibration for a local check only, with build-specific advisory reporting", async () => {
    const make = (game_build: string) => ({
      game: "fh6", storefront: "xbox", game_build, arch: "x64",
      calibration_schema: "six_step_template_calibration_v1",
      package_full_name: `Microsoft.ForteBaseGame_${game_build}_x64__8wekyb3d8bbwe`,
    });
    const status = async (build: Record<string, string>, trial = true) => {
      const res = await SELF.fetch("https://rtti.test/v1/builds/status?" + new URLSearchParams(build),
        { headers: trial ? {"X-KFPS-Local-Trial": "1"} : {} });
      expect(res.status).toBe(200);
      return await res.json() as {state: string; trial?: {build: unknown; profile_sha256: string}};
    };
    const post = async (action: string, version: string, extra = {}) => {
      const res = await SELF.fetch("https://rtti.test/v1/builds/community/" + action, {
        method:"POST", body:JSON.stringify({protocol:1, build:make(version), token:"c".repeat(64), ...extra}),
      });
      return res.status === 200 ? (await res.json() as {state: string}).state : res.status;
    };
    for (const version of ["3.10.0.0", "3.9.0.0", "3.12.0.0"]) {
      const profile = await normalizeProfile({...validProfile(), game_build:version}, true);
      expect(await post("acquire",version)).toBe("leased");
      expect(await post("submit",version,{profile})).toBe("shared");
    }
    const target = make("3.11.0.0");
    expect(await latest("xbox")).toMatchObject({protocol:1, state:"trial", trial:{build:make("3.12.0.0")}});
    expect(await latest("steam")).toEqual({protocol:1, state:"unknown"});
    expect((await status(target,false)).trial).toBeUndefined();
    expect((await status(make("3.8.0.0"))).trial).toBeUndefined();
    const { package_full_name, ...base } = target;
    const executable = {...base, module_size:"187904000", exe_sha256:"f".repeat(64)};
    expect((await status(executable)).trial).toBeUndefined();
    expect((await status({...executable,storefront:"steam"})).trial).toBeUndefined();
    const reply = await status(target);
    expect(reply.state).toBe("unknown");
    expect(reply.trial?.build).toEqual(make("3.10.0.0"));
    expect(await post("acquire",target.game_build,{stale_profile_sha256:"0".repeat(64)})).toBe(409);
    const stale_profile_sha256 = reply.trial!.profile_sha256;
    expect(await post("acquire",target.game_build,{stale_profile_sha256})).toBe("leased");
    expect((await status(target)).state).toBe("in_progress");
    expect(await env.DB.prepare("SELECT stale_profile_sha256 FROM community_calibrations WHERE owner_hash IS NOT NULL")
      .first("stale_profile_sha256")).toBe(stale_profile_sha256);
    expect((await status(make("3.10.0.0"))).state).toBe("community");
    expect(await post("release",target.game_build)).toBe("released");
    expect((await status(target)).trial?.build).toEqual(make("3.10.0.0"));
    expect(await post("acquire",target.game_build,{stale_profile_sha256})).toBe("leased");
    const replacement = await normalizeProfile({...validProfile(), game_build:target.game_build, update_code:"123456"}, true);
    expect(await post("submit",target.game_build,{profile:replacement})).toBe("shared");
    const current = await status(target);
    expect(current.state).toBe("community");
    expect(current.trial).toBeUndefined();
    expect(await env.DB.prepare("SELECT count(*) AS n FROM community_calibrations WHERE stale_profile_sha256=? AND profile_json IS NOT NULL")
      .bind(stale_profile_sha256).first("n")).toBe(1);
    expect((await status(make("3.10.0.0"))).state).toBe("community");
    await env.DB.prepare("UPDATE community_calibrations SET expires_at=1").run();
    expect((await status(target)).trial).toBeUndefined();
  });

  it("does not guess between conflicting prior records or override an exact match", async () => {
    const make = (hash: string, version: string) => ({
      game: "fh6", storefront: "steam", game_build: version, arch: "x64",
      calibration_schema: "six_step_template_calibration_v1",
      exe_sha256: hash.repeat(64), module_size: 187904000,
    });
    const status = async (build: ReturnType<typeof make>) => {
      const query = new URLSearchParams({...build, module_size: String(build.module_size)});
      const reply = await SELF.fetch("https://rtti.test/v1/builds/status?" + query,
        { headers: {"X-KFPS-Local-Trial": "1"} });
      expect(reply.status).toBe(200);
      return reply.json();
    };
    for (const [hash, update_code] of [["a", "123456"], ["b", "654321"]]) {
      const profile = await normalizeProfile({...validProfile(), update_code}, true);
      const build = make(hash, profile.game_build);
      for (const action of ["acquire", "submit"]) {
        const reply = await SELF.fetch("https://rtti.test/v1/builds/community/" + action, {
          method: "POST", body: JSON.stringify({protocol:1, build, token:hash.repeat(64),
            ...(action === "submit" ? {profile} : {})}),
        });
        expect(reply.status).toBe(200);
      }
    }
    const target = make("c", "3.399.0.0");
    expect(await status(target)).toEqual({protocol:1, build:target, state:"ambiguous"});
    expect(await latest("steam")).toEqual({protocol:1, state:"ambiguous"});
    expect(await status(make("a", "3.398.92.0"))).toMatchObject({state:"community"});
  });

  it("deduplicates public six-step uploads atomically without enrolling or publishing globally", async () => {
    const profile = await normalizeProfile(validProfile(), true);
    const build = { game: "fh6", game_build: profile.game_build, module_size: profile.module_size,
      storefront: "xbox", arch: "x64", calibration_schema: "six_step_template_calibration_v1", exe_sha256: "e".repeat(64) };
    const post = async (action: string, token: string, fields = {}) => {
      const result = await SELF.fetch("https://rtti.test/v1/builds/community/"+action, {
        method:"POST", body:JSON.stringify({protocol:1, build, token, ...fields}),
      });
      expect(result.status).toBe(200);
      return (await result.json() as {state:string}).state;
    };
    const tokens = ["a".repeat(64), "b".repeat(64)];
    const grants = await Promise.all(tokens.map(t=>post("acquire",t)));
    const owner = tokens[grants.indexOf("leased")];
    expect([...grants].sort()).toEqual(["leased","waiting"]);
    const replies = await Promise.all([0,1].map(()=>post("submit",owner,{profile})));
    expect(replies.sort()).toEqual(["duplicate","shared"]);
    expect(await post("submit",tokens[grants.indexOf("waiting")],{profile})).toBe("duplicate");
    expect(await env.DB.prepare("SELECT count(*) AS n FROM community_calibrations").first("n")).toBe(1);
    expect(await env.DB.prepare("SELECT count(*) AS n FROM profiles").first("n")).toBe(0);
  });

  it("serializes exact-build lease acquisition and hands approval back to the public registry", async () => {
    const helper = await createAndEnroll();
    const profile = validProfile();
    const build = { game: "fh6", game_build: String(profile.game_build), module_size: Number(profile.module_size),
      storefront: "steam", arch: "x64", calibration_schema: "six_step_template_calibration_v1", exe_sha256: "a".repeat(64) };
    const headers = { Authorization: `Bearer ${helper.credential}`, "Content-Type": "application/json" };
    const post = (path: string, fields: Record<string, unknown>) => SELF.fetch(`https://rtti.test/v1/${path}`, {
      method: "POST", headers, body: JSON.stringify({ protocol: 1, device_id: helper.deviceId, ...fields }),
    });
    const grants = await Promise.all([0, 1].map(() => post("builds/acquire", { build, request_id: crypto.randomUUID() })));
    expect(grants.map(r => r.status)).toEqual([200, 200]);
    const outcomes = await Promise.all(grants.map(r => r.json() as Promise<{ state: string; lease_id?: string }>));
    expect(outcomes.map(r => r.state).sort()).toEqual(["leased", "waiting"]);
    const lease_id = outcomes.find(r => r.state === "leased")!.lease_id;
    expect((await post("submit", { profile })).status).toBe(409);
    const published = await post("submit", { profile, lease_id, build });
    expect(published.status).toBe(200);
    expect((await post("submit", { profile, lease_id, build })).status).toBe(200);
    const query = new URLSearchParams({ ...build, module_size: String(build.module_size) });
    const approved = await SELF.fetch("https://rtti.test/v1/builds/status?" + query);
    expect(await approved.json()).toEqual({ protocol: 1, build, state: "approved", profile_id: "fh6-4cc182a67116f120ea47",
      profile_sha256: expect.stringMatching(/^[0-9a-f]{64}$/) });
    const next = new URLSearchParams(query);
    next.set("game_build", "3.399.0.0");
    next.set("exe_sha256", "d".repeat(64));
    const offer = await SELF.fetch("https://rtti.test/v1/builds/status?" + next, {headers: {"X-KFPS-Local-Trial":"1"}});
    expect(await offer.json()).toMatchObject({state:"unknown",trial:{build,profile}});
    expect(await latest("steam")).toMatchObject({protocol:1, state:"trial", trial:{build,profile}});
    expect(await latest("xbox")).toEqual({protocol:1, state:"unknown"});
    next.set("storefront","xbox");
    expect(await (await SELF.fetch("https://rtti.test/v1/builds/status?" + next,
      {headers: {"X-KFPS-Local-Trial":"1"}})).json()).not.toHaveProperty("trial");
    query.set("storefront", "xbox");
    const unknown = await SELF.fetch("https://rtti.test/v1/builds/status?" + query);
    expect(await unknown.json()).toMatchObject({ state: "unknown" });
    expect(await env.DB.prepare("SELECT COUNT(*) AS n FROM submissions").first("n")).toBe(1);
  });

  it("exposes health and an empty privacy-safe registry", async () => {
    expect(await (await SELF.fetch("https://rtti.test/v1/health")).json()).toEqual({
      service: "kfps-fh6-rtti-registry", protocol: 1, status: "ok",
    });
    const response = await SELF.fetch("https://rtti.test/v1/RTTI.dat");
    expect(response.status).toBe(200);
    expect(await response.json()).toEqual({ format: "kfps_fh6_rtti_registry_v1", updated_utc: "", profiles: [] });
  });

  it("enrolls a helper once and publishes a complete calibrated profile", async () => {
    const helper = await createAndEnroll();
    const reused = await SELF.fetch("https://rtti.test/v1/enroll", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ protocol: 1, enrollment_code: helper.enrollment_code, device_id: helper.deviceId }),
    });
    expect(reused.status).toBe(403);

    const profile = { ...validProfile(), pid: 12345, path: "C:\\private\\forzahorizon6.exe" };
    const submitted = await SELF.fetch("https://rtti.test/v1/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${helper.credential}` },
      body: JSON.stringify({ protocol: 1, device_id: helper.deviceId, profile }),
    });
    expect(submitted.status).toBe(200);
    expect(await submitted.json()).toEqual(expect.objectContaining({ accepted: true, profile_id: "fh6-4cc182a67116f120ea47" }));

    const registry = await (await SELF.fetch("https://rtti.test/v1/RTTI.dat")).json() as { profiles: Array<Record<string, unknown>> };
    expect(registry.profiles).toHaveLength(1);
    expect(registry.profiles[0]).not.toHaveProperty("pid");
    expect(registry.profiles[0]).not.toHaveProperty("path");
  });

  it("queues one GitHub sync for new registry content and suppresses exact duplicates", async () => {
    const helper = await createAndEnroll();
    const publish = () => SELF.fetch("https://rtti.test/v1/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${helper.credential}` },
      body: JSON.stringify({ protocol: 1, device_id: helper.deviceId, profile: validProfile() }),
    });

    expect(await (await publish()).json()).toEqual(expect.objectContaining({ github_sync: "queued" }));
    expect(await (await publish()).json()).toEqual(expect.objectContaining({ github_sync: "unchanged" }));
    const queued = await env.DB.prepare("SELECT COUNT(*) AS count FROM github_sync_outbox").first<{ count: number }>();
    expect(queued?.count).toBe(1);
    const diagnostics = await adminFetch("/v1/admin/github-sync");
    expect(await diagnostics.json()).toEqual({
      configured: false,
      events: [expect.objectContaining({ profile_id: "fh6-4cc182a67116f120ea47", status: "pending" })],
    });

    let requestUrl = "";
    let requestInit: RequestInit | undefined;
    const result = await dispatchPendingGithubSync({
      DB: env.DB,
      GITHUB_RTTI_SYNC_TOKEN: "github-test-token",
    }, async (input, init) => {
      requestUrl = String(input);
      requestInit = init;
      return new Response(null, { status: 204 });
    });

    expect(result).toEqual({ configured: true, delivered: 1, failed: 0, pending: 0 });
    expect(requestUrl).toBe("https://api.github.com/repos/heyitshestia/kloudys-forza-painter-suite/dispatches");
    expect(requestInit?.headers).toEqual(expect.objectContaining({ Authorization: "Bearer github-test-token" }));
    expect(JSON.parse(String(requestInit?.body))).toEqual(expect.objectContaining({
      event_type: "fh6-rtti-registry-updated",
      client_payload: expect.objectContaining({ profile_id: "fh6-4cc182a67116f120ea47" }),
    }));
    const delivered = await env.DB.prepare(
      "SELECT status, attempt_count, last_error FROM github_sync_outbox",
    ).first<{ status: string; attempt_count: number; last_error: string }>();
    expect(delivered).toEqual({ status: "delivered", attempt_count: 1, last_error: "" });
  });

  it("coalesces multiple pending registry changes into one GitHub dispatch", async () => {
    const helper = await createAndEnroll();
    const publish = (profile: Record<string, unknown>) => SELF.fetch("https://rtti.test/v1/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${helper.credential}` },
      body: JSON.stringify({ protocol: 1, device_id: helper.deviceId, profile }),
    });
    expect((await publish(validProfile())).status).toBe(200);
    expect((await publish({ ...validProfile(), game_build: "3.399.1.0" })).status).toBe(200);

    let dispatches = 0;
    const result = await dispatchPendingGithubSync({
      DB: env.DB,
      GITHUB_RTTI_SYNC_TOKEN: "github-test-token",
    }, async () => {
      dispatches += 1;
      return new Response(null, { status: 204 });
    });
    expect(dispatches).toBe(1);
    expect(result).toEqual({ configured: true, delivered: 2, failed: 0, pending: 0 });
  });

  it("keeps failed GitHub notifications for a bounded retry without rejecting the profile", async () => {
    const helper = await createAndEnroll();
    const submitted = await SELF.fetch("https://rtti.test/v1/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${helper.credential}` },
      body: JSON.stringify({ protocol: 1, device_id: helper.deviceId, profile: validProfile() }),
    });
    expect(submitted.status).toBe(200);

    expect(await dispatchPendingGithubSync({ DB: env.DB }))
      .toEqual({ configured: false, delivered: 0, failed: 0, pending: 1 });
    const syncEnv = { DB: env.DB, GITHUB_RTTI_SYNC_TOKEN: "github-test-token" };
    expect(await dispatchPendingGithubSync(syncEnv, async () => new Response(null, { status: 503 })))
      .toEqual({ configured: true, delivered: 0, failed: 1, pending: 1 });
    expect(await dispatchPendingGithubSync(syncEnv, async () => new Response(null, { status: 204 })))
      .toEqual({ configured: true, delivered: 1, failed: 0, pending: 0 });
    const retried = await env.DB.prepare(
      "SELECT status, attempt_count, last_error FROM github_sync_outbox",
    ).first<{ status: string; attempt_count: number; last_error: string }>();
    expect(retried).toEqual({ status: "delivered", attempt_count: 2, last_error: "" });
  });

  it("allows only one winner when the same one-time enrollment is raced", async () => {
    const createdResponse = await adminFetch("/v1/admin/helpers/create", "POST", JSON.stringify({ name: "Race Helper" }));
    const created = await createdResponse.json() as { enrollment_code: string };
    const payload = JSON.stringify({ protocol: 1, enrollment_code: created.enrollment_code, device_id: "f".repeat(64) });
    const responses = await Promise.all([
      SELF.fetch("https://rtti.test/v1/enroll", { method: "POST", headers: { "Content-Type": "application/json" }, body: payload }),
      SELF.fetch("https://rtti.test/v1/enroll", { method: "POST", headers: { "Content-Type": "application/json" }, body: payload }),
    ]);
    const statuses = responses.map((response) => response.status).sort();
    expect(statuses[0]).toBe(200);
    expect([403, 409]).toContain(statuses[1]);
  });

  it("auto-enrolls new devices from a bounded reusable campaign without administrator approval", async () => {
    const createBody = JSON.stringify({ name: "Trusted automatic helpers", expires_days: 30, max_devices: 2 });
    const createdResponse = await adminFetch("/v1/admin/campaigns/create", "POST", createBody);
    expect(createdResponse.status).toBe(201);
    const campaign = await createdResponse.json() as { campaign_id: string; auto_enrollment_code: string };

    const enrollDevice = (fill: string) => SELF.fetch("https://rtti.test/v1/enroll", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ protocol: 1, auto_enrollment_code: campaign.auto_enrollment_code, device_id: fill.repeat(64) }),
    });
    const first = await enrollDevice("1");
    const second = await enrollDevice("2");
    const full = await enrollDevice("3");
    expect(first.status).toBe(200);
    expect(second.status).toBe(200);
    expect(full.status).toBe(403);

    const firstBody = await first.json() as { helper_id: string; credential: string; auto_enrolled: boolean };
    expect(firstBody.auto_enrolled).toBe(true);
    const submitted = await SELF.fetch("https://rtti.test/v1/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${firstBody.credential}` },
      body: JSON.stringify({ protocol: 1, device_id: "1".repeat(64), profile: validProfile() }),
    });
    expect(submitted.status).toBe(200);

    const campaigns = await adminFetch("/v1/admin/campaigns");
    expect(await campaigns.json()).toEqual({ campaigns: [expect.objectContaining({
      campaign_id: campaign.campaign_id, enrolled_count: 2, max_devices: 2, status: "active",
    })] });
    const helpers = await adminFetch("/v1/admin/helpers");
    expect(await helpers.json()).toEqual({ helpers: expect.arrayContaining([
      expect.objectContaining({ helper_id: firstBody.helper_id, campaign_name: "Trusted automatic helpers" }),
    ]) });
  });

  it("serializes campaign capacity races and lets the owner close or rotate registration", async () => {
    const createBody = JSON.stringify({ name: "Single seat campaign", expires_days: 30, max_devices: 1 });
    const created = await (await adminFetch("/v1/admin/campaigns/create", "POST", createBody)).json() as {
      campaign_id: string; auto_enrollment_code: string;
    };
    const enroll = (code: string, fill: string) => SELF.fetch("https://rtti.test/v1/enroll", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ protocol: 1, auto_enrollment_code: code, device_id: fill.repeat(64) }),
    });
    const raced = await Promise.all([
      enroll(created.auto_enrollment_code, "4"),
      enroll(created.auto_enrollment_code, "5"),
    ]);
    expect(raced.map((response) => response.status).sort()).toEqual([200, 403]);

    const revokeBody = JSON.stringify({ campaign_id: created.campaign_id, action: "revoke" });
    expect((await adminFetch("/v1/admin/campaigns/mutate", "POST", revokeBody)).status).toBe(200);
    expect((await enroll(created.auto_enrollment_code, "6")).status).toBe(403);

    const rotateBody = JSON.stringify({ campaign_id: created.campaign_id, action: "rotate" });
    const rotated = await (await adminFetch("/v1/admin/campaigns/mutate", "POST", rotateBody)).json() as {
      auto_enrollment_code: string;
    };
    expect(rotated.auto_enrollment_code).not.toBe(created.auto_enrollment_code);
    expect((await enroll(created.auto_enrollment_code, "7")).status).toBe(403);
    // Rotation changes the invite, but the original one-device capacity remains full.
    expect((await enroll(rotated.auto_enrollment_code, "7")).status).toBe(403);
  });

  it("limits an enrolled helper to twenty submissions per rolling thirty minutes", async () => {
    const helper = await createAndEnroll("Rate Helper");
    const publish = () => SELF.fetch("https://rtti.test/v1/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${helper.credential}` },
      body: JSON.stringify({ protocol: 1, device_id: helper.deviceId, profile: validProfile() }),
    });
    for (let index = 0; index < 20; index += 1) expect((await publish()).status).toBe(200);
    expect((await publish()).status).toBe(429);
  });

  it("rejects incomplete evidence and audits it without changing the registry", async () => {
    const helper = await createAndEnroll();
    const profile = validProfile();
    (profile.evidence as Record<string, unknown>).distinct_counts = [3000, 2997];
    const response = await SELF.fetch("https://rtti.test/v1/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${helper.credential}` },
      body: JSON.stringify({ protocol: 1, device_id: helper.deviceId, profile }),
    });
    expect(response.status).toBe(400);
    const registry = await (await SELF.fetch("https://rtti.test/v1/RTTI.dat")).json() as { profiles: unknown[] };
    expect(registry.profiles).toHaveLength(0);
    const rows = await env.DB.prepare("SELECT accepted FROM submissions").all<{ accepted: number }>();
    expect(rows.results).toEqual([{ accepted: 0 }]);
  });

  it("revokes helper publication immediately and can issue a new one-time enrollment", async () => {
    const helper = await createAndEnroll();
    expect((await adminFetch("/v1/admin/helpers/mutate", "POST", JSON.stringify({
      helper_id: helper.helper_id, action: "revoke",
    }))).status).toBe(200);
    const denied = await SELF.fetch("https://rtti.test/v1/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${helper.credential}` },
      body: JSON.stringify({ protocol: 1, device_id: helper.deviceId, profile: validProfile() }),
    });
    expect(denied.status).toBe(403);

    const reset = await adminFetch("/v1/admin/helpers/mutate", "POST", JSON.stringify({
      helper_id: helper.helper_id, action: "reset_enrollment",
    }));
    expect(reset.status).toBe(200);
    expect(await reset.json()).toEqual(expect.objectContaining({ enrollment_code: expect.any(String), status: "active" }));
  });

  it("bootstraps existing profiles only through authenticated admin access", async () => {
    const unauthorized = await SELF.fetch("https://rtti.test/v1/admin/registry/bootstrap", {
      method: "POST", body: JSON.stringify({ registry: {} }),
    });
    expect(unauthorized.status).toBe(401);
    const registry = { format: "kfps_fh6_rtti_registry_v1", updated_utc: "2026-07-15T00:00:00Z", profiles: [validProfile()] };
    const response = await adminFetch("/v1/admin/registry/bootstrap", "POST", JSON.stringify({ registry }));
    expect(response.status).toBe(200);
    expect(await response.json()).toEqual(expect.objectContaining({ imported: 1 }));
  });
});
