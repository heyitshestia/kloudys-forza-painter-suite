import { sha256Hex } from "./security";
import type { Env } from "./types";

export const FEATURED_ARTWORK_LIMIT = 8;
const RECENT_SLOTS = 2;
const WINDOW_DAYS = 30;

export function downloadSubject(userId: string): Promise<string> {
  return sha256Hex(`user:${userId}`);
}

// Use complete UTC days. Both the scheduled task and the first request after
// midnight can safely build the same snapshot, including an empty one.
export async function ensureFeaturedScores(env: Env): Promise<number> {
  const now = Date.now();
  const day = Math.floor(now / 86_400_000);
  const ready = await env.DB.prepare(
    "SELECT 1 FROM service_settings WHERE key = 'featured_day' AND value = ?1",
  ).bind(String(day)).first();
  if (ready) return day;

  // Match the existing per-account download hashes without storing a second
  // identity mapping or changing the lifetime counters shown on artwork cards.
  const creators = await env.DB.prepare(
    `SELECT DISTINCT a.creator_id FROM download_events d JOIN artworks a ON a.id = d.artwork_id
      WHERE d.day_bucket >= ?1 AND d.day_bucket < ?2`,
  ).bind(day - WINDOW_DAYS, day).all<{ creator_id: string }>();
  const owners = await Promise.all(creators.results.map(async ({ creator_id }) =>
    [creator_id, await downloadSubject(creator_id)] as const));
  await env.DB.batch([
    env.DB.prepare("DELETE FROM featured_scores WHERE day_bucket < ?1 OR day_bucket = ?2").bind(day - 1, day),
    env.DB.prepare(
      `INSERT INTO featured_scores(day_bucket, artwork_id, downloads, accounts, uploaded_at, recent, previous)
       SELECT ?1, d.artwork_id, COUNT(*), COUNT(DISTINCT d.subject_hash), a.created_at,
              SUM(d.day_bucket >= ?1 - 14),
              SUM(d.day_bucket >= ?1 - 28 AND d.day_bucket < ?1 - 14)
         FROM json_each(?2) owner
         JOIN artworks a ON a.creator_id = owner.key
         JOIN download_events d ON d.artwork_id = a.id
        WHERE d.day_bucket >= ?3 AND d.day_bucket < ?1
          AND d.subject_hash <> owner.value
        GROUP BY d.artwork_id`,
    ).bind(day, JSON.stringify(Object.fromEntries(owners)), day - WINDOW_DAYS),
    env.DB.prepare(
      `INSERT INTO service_settings(key, value, updated_at) VALUES ('featured_day', ?1, ?2)
       ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
       WHERE CAST(service_settings.value AS INTEGER) < CAST(excluded.value AS INTEGER)`,
    ).bind(String(day), new Date(now).toISOString()),
  ]);
  return day;
}

// Apply visibility and the active gallery filters before grouping, including
// designs that had downloads only in the previous fortnight.
export function discoverySelection(where: string, dayToken: string, rising: boolean): string {
  const candidates = `FROM featured_scores s CROSS JOIN artworks a ON a.id = s.artwork_id
    JOIN users u ON u.id = a.creator_id
    ${where} AND s.day_bucket = ${dayToken}`;
  if (!rising) return `WITH discovery AS (
    SELECT s.artwork_id AS id, s.recent AS score, s.downloads AS secondary
      ${candidates} AND s.recent > 0
  )`;
  return `WITH candidates AS (
    SELECT a.id, SUM(s.recent - s.previous) OVER by_creator AS score,
           SUM(s.recent) OVER by_creator AS secondary,
           ROW_NUMBER() OVER (PARTITION BY a.creator_id ORDER BY s.recent DESC,
             s.downloads DESC, a.created_at DESC, a.id DESC) AS position
      ${candidates}
    WINDOW by_creator AS (PARTITION BY a.creator_id)
  ), discovery AS (
    SELECT id, score, secondary FROM candidates WHERE position = 1 AND score > 0
  )`;
}

// Each list walks its own ordered index up to the number of open slots.
// CROSS JOIN keeps the score index first instead of scanning the whole gallery.
export function featuredSelection(where: string, dayToken: string): string {
  const newest = `FROM artworks a INDEXED BY artworks_featured_pin_idx
                  JOIN users u ON u.id = a.creator_id ${where}`;
  return `WITH pins AS MATERIALIZED (
    SELECT a.id ${newest} AND a.featured_pin = 1
     ORDER BY a.created_at DESC, a.id DESC LIMIT ${FEATURED_ARTWORK_LIMIT}
  ), popular AS MATERIALIZED (
    SELECT s.artwork_id AS id, s.downloads, s.accounts
      FROM featured_scores s INDEXED BY featured_score_order_idx
      CROSS JOIN artworks a ON a.id = s.artwork_id
      JOIN users u ON u.id = a.creator_id
      ${where} AND s.day_bucket = ${dayToken} AND a.featured_pin = 0 AND a.kind = 'vinyl'
     ORDER BY s.downloads DESC, s.accounts DESC, s.uploaded_at DESC, s.artwork_id DESC
     LIMIT (SELECT MAX(0, ${FEATURED_ARTWORK_LIMIT - RECENT_SLOTS} - COUNT(*)) FROM pins)
  ), recent AS (
    SELECT a.id ${newest} AND a.featured_pin = 0 AND a.kind = 'vinyl'
       AND a.id NOT IN (SELECT id FROM popular)
     ORDER BY a.created_at DESC, a.id DESC
     LIMIT (${FEATURED_ARTWORK_LIMIT} - (SELECT COUNT(*) FROM pins) - (SELECT COUNT(*) FROM popular))
  ), picks AS (
    SELECT id, 0 AS priority, 0 AS downloads, 0 AS accounts FROM pins
    UNION ALL SELECT id, 1, downloads, accounts FROM popular
    UNION ALL SELECT id, 2, 0, 0 FROM recent
  )`;
}
