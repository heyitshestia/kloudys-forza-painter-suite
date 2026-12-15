import { env, SELF } from "cloudflare:test";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ensureFeaturedScores, featuredSelection } from "../src/featured";
import { AVAILABLE_SQL } from "../src/availability";
import { createSession, sha256Hex } from "../src/security";

const DAY = 86_400_000;
const today = Math.floor(Date.now() / DAY);
const stamp = (age: number) => new Date((today - age) * DAY).toISOString();
const galleryPath = "scope=featured&view=gallery&sort=new&limit=48&page=1";

type Page = {
  items: Array<{ id: string; featured: boolean; downloads: number; featured_reason?: string }>;
  page: number; page_count: number; total: number;
};

async function catalog(query = galleryPath, token = "") {
  const res = await SELF.fetch("https://community.test/v1/artworks?" + query, {
    headers: token ? { Authorization: "Bearer " + token } : {},
  });
  expect(res.status).toBe(200);
  expect(res.headers.get("Cache-Control")).toContain("no-store");
  return res.json<Page>();
}

async function ids(query = galleryPath, token = "") {
  return (await catalog(query, token)).items.map(item => item.id);
}

function artwork(id: string, age: number, owner = "artist") {
  return env.DB.prepare(
    `INSERT INTO artworks (id, creator_id, title, category, tags_json, games_json, license, shape_count,
       status, content_hash, preview_hash, created_at, updated_at, published_at)
     VALUES (?1, ?2, ?1, 'Other', '[]', '["FH6"]', 'test', 20, 'published', ?1, ?1, ?3, ?3, ?3)`,
  ).bind(id, owner, stamp(age));
}

async function downloads(id: string, count: number, age = 1, sameUser = "") {
  const rows = await Promise.all(Array.from({ length: count }, async (_, i) => {
    const hash = await sha256Hex("user:" + (sameUser || "visitor-" + i));
    const daysAgo = sameUser ? age + i : age;
    return env.DB.prepare("INSERT INTO download_events VALUES (?1, ?2, ?3, ?4)")
      .bind(id, hash, today - daysAgo, stamp(daysAgo));
  }));
  await env.DB.batch(rows);
}

async function pin(id: string, enabled: boolean) {
  const res = await SELF.fetch("https://community.test/v1/admin/moderate", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Community-Admin-Token": env.ADMIN_TOKEN },
    body: JSON.stringify({ artwork_id: id, action: enabled ? "feature" : "unfeature" }),
  });
  expect(res.status).toBe(200);
  return res.json<{ featured_count: number }>();
}

beforeEach(async () => {
  await env.DB.batch([
    env.DB.prepare("DELETE FROM moderation_events"),
    env.DB.prepare("DELETE FROM artworks"),
    env.DB.prepare("DELETE FROM users"),
    env.DB.prepare("DELETE FROM service_settings WHERE key='featured_day'"),
  ]);
  await env.DB.batch(["artist", "other", "viewer"].map(id => env.DB.prepare(
    `INSERT INTO users (id, provider, provider_id, provider_login, username, username_norm, created_at, updated_at)
     VALUES (?1, 'local-test', ?1, ?1, ?1, ?1, ?2, ?2)`,
  ).bind(id, stamp(90))));
});

describe("Featured vinyls", () => {
  it("reports actual selection reasons without labelling regular Browse results", async () => {
    await env.DB.batch([artwork("pin", 90), artwork("winner", 40), artwork("fresh", 0)]);
    await downloads("winner", 4);
    await pin("pin", true);
    expect((await catalog()).items.map(a => [a.id, a.featured_reason])).toEqual([
      ["pin", "pinned"], ["winner", "popular"], ["fresh", "recent"],
    ]);
    expect((await catalog("view=gallery&scope=browse&sort=new")).items.every(a => !a.featured_reason)).toBe(true);
  });

  it("ranks completed fortnights, filters before grouping, and paginates distinct creators", async () => {
    await env.DB.batch([artwork("first", 40), artwork("second", 41), artwork("earlier", 44),
      artwork("growing", 20, "other"), artwork("flat", 31, "viewer"), artwork("hidden", 30)]);
    await env.DB.prepare("UPDATE artworks SET status='removed' WHERE id='hidden'").run();
    await env.DB.prepare("UPDATE artworks SET category='Logos' WHERE id='second'").run();
    await downloads("first", 5, 14);
    await downloads("second", 2);
    await downloads("earlier", 6, 15);
    await downloads("growing", 3);
    await downloads("flat", 2);
    await downloads("flat", 2, 28);
    await downloads("hidden", 12);
    await downloads("flat", 7, 0);
    await downloads("flat", 1, 2, "viewer");
    const browse = "scope=browse&view=gallery&sort=";
    expect(await ids(browse+"hot")).toEqual(["first","growing","flat","second"]);
    expect(await ids(browse+"rising")).toEqual(["growing","first"]);
    expect(await ids(browse+"rising&category=Logos")).toEqual(["second"]);
    expect(await ids(browse+"rising&game=FH5")).toEqual([]);
    expect(await catalog(browse+"rising&limit=1&page=2")).toMatchObject({
      items: [{id:"first"}], total: 2, page_count: 2,
    });
  });

  it("excludes unavailable uploads from creator counts, total downloads and the top title", async () => {
    await env.DB.batch([artwork("best", 3), artwork("other", 2), artwork("deleted", 1)]);
    await env.DB.prepare("UPDATE artworks SET download_count=5 WHERE id='best'").run();
    await env.DB.prepare("UPDATE artworks SET kind='livery', download_count=2 WHERE id='other'").run();
    await env.DB.prepare("UPDATE artworks SET status='removed', download_count=999 WHERE id='deleted'").run();
    const res = await SELF.fetch("https://community.test/v1/creators/Artist");
    expect(await res.json()).toMatchObject({creator:{
      vinyl_count:1, artwork_count:2, downloads:7, top_title:"best", top_downloads:5,
    }});
  });

  it.each([800, 6000])("bounds daily gallery reads with %i artwork candidates", async count => {
    await env.DB.prepare(
      `WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i<?1)
       INSERT INTO artworks(id,creator_id,title,category,tags_json,games_json,license,shape_count,status,
         content_hash,preview_hash,created_at,updated_at,published_at)
       SELECT printf('vinyl-%05d', i),'artist','test','Other','[]','[]','test',1,'published',
         'content-'||i,'preview-'||i,?2,?2,?2 FROM n`,
    ).bind(count, stamp(5)).run();
    await env.DB.prepare(
      `INSERT INTO download_events SELECT id, 'visitor', ?1, ?2 FROM artworks`,
    ).bind(today - 1, stamp(1)).run();
    await downloads("vinyl-00003", 2);
    await downloads("vinyl-00002", 1);
    const day = await ensureFeaturedScores(env);
    const where = `WHERE ${AVAILABLE_SQL} AND a.status = 'published'`;
    const selected = await env.DB.prepare(
      `${featuredSelection(where, "?1")} SELECT id FROM picks`,
    ).bind(day).all();
    expect(await ids()).toEqual([3, 2, count, count-1, count-2, count-3, count-4, count-5]
      .map(i => "vinyl-" + String(i).padStart(5, "0")));
    expect(selected.results).toHaveLength(8);
    console.info(`Featured selection: ${count} candidates, ${selected.meta.rows_read} D1 rows read`);
    expect(selected.meta.rows_read).toBeLessThan(150);
  });

  it("uses six 30-day leaders and two recent picks, not the old eight flags or lifetime totals", async () => {
    const popular = Array.from({ length: 8 }, (_, i) => "old-" + i);
    await env.DB.batch(popular.map((id, i) => artwork(id, 50 + i)));
    await env.DB.prepare("UPDATE artworks SET featured = 1").run();
    await env.DB.batch([artwork("yesterday", 1), artwork("today", 0), artwork("lifetime", 80)]);
    await env.DB.prepare("UPDATE artworks SET download_count = 900 WHERE id = 'lifetime'").run();
    for (const [i, id] of popular.entries()) await downloads(id, 8 - i);
    await downloads("lifetime", 12, 31);

    const expected = [...popular.slice(0, 6), "today", "yesterday"];
    const page = await catalog(galleryPath + "&game=FH6&kind=vinyl");
    expect(page).toMatchObject({ total: 8, page: 1, page_count: 1 });
    expect(page.items.map(row => row.id)).toEqual(expected);
    expect(page.items.every(row => row.featured)).toBe(true);
    expect(await ids("scope=featured&limit=1&page=2")).toEqual(expected);
    expect((await catalog("view=gallery&scope=browse")).total).toBe(11);
    expect(await ids(galleryPath + "&game=FH5")).toEqual([]);
    expect(await pin("lifetime", true)).toMatchObject({ featured_count: 1 });
    expect(await ids()).toEqual(["lifetime", ...popular.slice(0, 5), "today", "yesterday"]);
    expect(await pin("lifetime", false)).toMatchObject({ featured_count: 0 });
    expect(await ids()).toEqual(expected);
  });

  it("excludes creator downloads, then breaks equal counts by accounts, upload date and ID", async () => {
    await env.DB.batch([artwork("self", 40), artwork("single", 35), artwork("multi", 50, "other"),
      artwork("a", 39), artwork("b", 39), artwork("older", 41)]);
    await downloads("self", 12, 1, "artist");
    await downloads("single", 3, 1, "repeat");
    await downloads("multi", 3, 30);
    await downloads("multi", 3, 1, "other");
    for (const id of ["a", "b", "older"]) await downloads(id, 2);
    expect(await ids()).toEqual(["multi", "single", "b", "a", "older", "self"]);
    const scores = await env.DB.prepare("SELECT artwork_id,downloads,accounts FROM featured_scores").all();
    expect(scores.results).toHaveLength(5);
    expect(scores.results).toContainEqual({ artwork_id: "multi", downloads: 3, accounts: 3 });
    expect(scores.results).toContainEqual({ artwork_id: "single", downloads: 3, accounts: 1 });
  });

  it("rolls the whole UTC window once, even on concurrent cold reads", async () => {
    await env.DB.batch([artwork("outgoing", 50), artwork("incoming", 48)]);
    await downloads("outgoing", 3, 30);
    await downloads("incoming", 5, 0);
    expect(await Promise.all([ids(), ids()])).toEqual([["outgoing", "incoming"], ["outgoing", "incoming"]]);
    await downloads("incoming", 4, 1);
    expect(await ids()).toEqual(["outgoing", "incoming"]);
    const clock = vi.spyOn(Date, "now").mockReturnValue((today + 1) * DAY);
    try {
      expect(await ensureFeaturedScores(env)).toBe(today + 1);
      expect((await env.DB.prepare("SELECT artwork_id,downloads,accounts FROM featured_scores WHERE day_bucket=?1")
        .bind(today + 1).all()).results).toEqual([{ artwork_id: "incoming", downloads: 9, accounts: 5 }]);
      clock.mockReturnValue((today + 2) * DAY);
      await ensureFeaturedScores(env);
      expect(await env.DB.prepare("SELECT MIN(day_bucket) FROM featured_scores").first("MIN(day_bucket)")).toBe(today + 1);
    } finally {
      clock.mockRestore();
    }
  });

  it("keeps viewer-specific and release checks live and backfills ignored and removed results", async () => {
    await env.DB.batch([artwork("ignored", 15), artwork("gone", 14), artwork("future", 8),
      artwork("expired", 7), artwork("purged", 6), artwork("car", 5),
      ...Array.from({ length: 9 }, (_, i) => artwork("new-" + i, 10 + i, "other"))]);
    await env.DB.batch([
      env.DB.prepare("UPDATE artworks SET kind='livery' WHERE id='car'"),
      env.DB.prepare("UPDATE artworks SET starts_at=?1 WHERE id='future'").bind(stamp(-1)),
      env.DB.prepare("UPDATE artworks SET ends_at=?1 WHERE id='expired'").bind(stamp(1)),
      env.DB.prepare("UPDATE artworks SET purged_at=?1 WHERE id='purged'").bind(stamp(1)),
      env.DB.prepare("INSERT INTO ignored_users VALUES ('viewer','artist',?1)").bind(stamp(1)),
    ]);
    await downloads("ignored", 6);
    await downloads("gone", 4);
    await downloads("new-0", 3);
    await downloads("car", 9);
    const token = await createSession(env, "viewer");
    const recent = Array.from({ length: 8 }, (_, i) => "new-" + i);
    expect(await ids()).toEqual(["ignored", "gone", ...recent.slice(0, 6)]);
    expect(await ids(galleryPath, token)).toEqual(recent);
    await env.DB.prepare("UPDATE artworks SET status='removed' WHERE id='gone'").run();
    expect(await ids()).toEqual(["ignored", ...recent.slice(0, 7)]);
    expect(await ids(galleryPath + "&creator=other")).toEqual(recent);
    expect(await ids(galleryPath + "&kind=livery")).toEqual([]);
    await pin("car", true);
    expect(await ids(galleryPath + "&kind=livery")).toEqual(["car"]);
    expect(await ids("scope=featured")).not.toContain("car");
  });

  it("handles no events, limited inventory, duplicate candidates, and a fully pinned gallery", async () => {
    expect(await ids()).toEqual([]);
    await artwork("newest", 0).run();
    expect(await ids()).toEqual(["newest"]);
    const manual = Array.from({ length: 8 }, (_, i) => "manual-" + i);
    await env.DB.batch(manual.map((id, i) => artwork(id, 8 + i)));
    for (const id of manual) await pin(id, true);
    expect(await ids()).toEqual(manual);
    await pin("manual-1", false);
    expect(await ids()).toEqual([...manual.filter(id => id !== "manual-1"), "newest"]);
  });
});
