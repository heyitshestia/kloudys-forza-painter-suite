import {
  enforceRateLimit,
  HttpError,
  jsonResponse,
  optionalUser,
  plainText,
  readJsonObject,
  requireUser,
} from "./security";
import type { ArtworkClassification, Env, SessionUser, ValidatedUpload } from "./types";
import { CATEGORIES, GAMES, validateClassification, validateTags, validateUpload } from "./validation";
import { compareKfpsVersions, effectiveMinimumUploadVersion, getVersionPolicy, maybeSyncVersionPolicy } from "./version_policy";
import { hasActiveSupporter, requireActiveSupporter } from "./supporter";
import { assertAvailable, AVAILABLE_SQL } from "./availability";
import { artworkAccess, getAccessPolicy, getViewerAccess, requireAccessContract, requireRestrictedAccess, validateAudience } from './access_policy';
import { contributionStatuses, revisionContributionStatements, settleStatement } from './contributions';
import { vinylFingerprint } from './vinyl_fingerprint';
import { discoverySelection, downloadSubject, ensureFeaturedScores, FEATURED_ARTWORK_LIMIT, featuredSelection } from "./featured";

export { FEATURED_ARTWORK_LIMIT };

const MAX_UPLOAD_BODY = 34 * 1024 * 1024;
export const NEW_ARTWORK_UPLOAD_LIMIT = 50;
export const NEW_ARTWORK_UPLOAD_WINDOW_SECONDS = 30 * 60;
const SORTS = new Set(["featured", "trending", "new", "downloads", "favorites", "name", "votes"]);
const SCOPES = new Set(["featured", "browse", "supporters", "verified", "mine", "favorites", "following", "timed"]);
const SCHEMA_LABELS: Record<string, string> = {
  "legacy-kfps": "Legacy KFPS-compatible JSON",
  "kfps-community": "KFPS Community JSON",
  "kfps-primitives": "KFPS primitive geometry",
  "forza-typecode-export": "Forza live type-code export",
  "forza-save-library": "KFPS Forza save-library export",
  "forza-file-export": "KFPS decoded Forza file export",
  "kfps-cgroup-flat": "KFPS flat C_group JSON",
  "fd6-converted": "Forza Designer 6 conversion",
  "fh6-typecode": "FH6 type-code geometry",
  "forza-typecode": "Forza type-code geometry",
  "unrecognized": "Unrecognized compatible JSON",
};

function parseList(value: unknown): string[] {
  if (typeof value !== "string") return [];
  try {
    const parsed = JSON.parse(value);
    return Array.isArray(parsed) ? parsed.map(String) : [];
  } catch {
    return [];
  }
}

function integerValue(value: unknown): number {
  const number = Number(value || 0);
  return Number.isFinite(number) ? Math.trunc(number) : 0;
}

function shouldPublishValidatedUpload(env: Env, user: SessionUser): boolean {
  if (env.AUTO_PUBLISH_VALIDATED_UPLOADS === "1") return true;
  return env.ALLOW_TEST_AUTH === "1"
    && env.AUTO_APPROVE_TEST_UPLOADS === "1"
    && user.provider === "local-test";
}

function fullTextQuery(value: string): string {
  const tokens = value.match(/[\p{L}\p{N}_-]+/gu)?.slice(0, 8) || [];
  return tokens.map((token) => `"${token.replace(/"/g, '""')}"*`).join(" AND ");
}

function artworkJson(row: Record<string, unknown>, user: SessionUser | null = null): Record<string, unknown> {
  const id = String(row.id);
  const sourceSchema = String(row.source_schema || "legacy-kfps");
  const schemaKnown = Boolean(row.schema_known);
  return {
    id,
    kind: String(row.kind || 'vinyl'),
    car: String(row.car || ''),
    starts_at: row.starts_at || null,
    ends_at: row.ends_at || null,
    vote_score: integerValue(row.vote_score),
    vote: integerValue(row.user_vote),
    photo_urls: Array.from({ length: integerValue(row.photo_count) }, (_, index) => `/v1/artworks/${encodeURIComponent(id)}/photos/${index}`),
    cover_is_first_photo: Boolean(row.first_photo_hash) && row.first_photo_hash === row.preview_hash,
    title: String(row.title || "Untitled"),
    description: String(row.description || ""),
    category: String(row.category || "Other"),
    classification: String(row.classification || "toolmade"),
    supporter_only: Boolean(row.supporter_only),
    tags: parseList(row.tags_json),
    games: parseList(row.games_json),
    license: String(row.license || "kfps-community-share-v1"),
    schema_version: integerValue(row.schema_version),
    shape_count: integerValue(row.shape_count),
    group_count: integerValue(row.group_count),
    uses_masks: Boolean(row.uses_masks),
    source_schema: sourceSchema,
    schema_label: SCHEMA_LABELS[sourceSchema] || "KFPS-compatible JSON",
    schema_known: schemaKnown,
    schema_warning: schemaKnown
      ? ""
      : "This upload uses an unrecognized source schema. It passed structural checks, but import compatibility may vary.",
    status: String(row.status || "published"),
    rejection_reason: user && user.id === String(row.creator_id) ? String(row.rejection_reason || "") : "",
    featured: Boolean(row.featured),
    ...(row.featured_reason ? { featured_reason: row.featured_reason } : {}),
    current_revision: integerValue(row.current_revision),
    content_sha256: String(row.content_hash || ""),
    preview_sha256: String(row.preview_hash || ""),
    thumbnail_sha256: String(row.thumbnail_hash || row.preview_hash || ""),
    downloads: integerValue(row.download_count),
    favorites: integerValue(row.favorite_count),
    favorited: Boolean(row.is_favorite),
    created_at: String(row.created_at || ""),
    updated_at: String(row.updated_at || ""),
    published_at: String(row.published_at || ""),
    preview_url: `/v1/artworks/${encodeURIComponent(id)}/preview`,
    thumbnail_url: `/v1/artworks/${encodeURIComponent(id)}/thumbnail`,
    download_url: `/v1/artworks/${encodeURIComponent(id)}/download`,
    creator: {
      username: String(row.username || "Unknown"),
      avatar_url: String(row.avatar_url || ""),
      bio: String(row.creator_bio || ""),
      follower_count: integerValue(row.creator_followers),
      followed: Boolean(row.is_followed),
    },
  };
}

const ARTWORK_COLUMNS = `
  a.id, a.creator_id, a.title, a.description, a.category, a.classification, a.supporter_only, a.tags_json, a.games_json,
  a.license, a.schema_version, a.shape_count, a.group_count, a.uses_masks, a.source_schema, a.schema_known,
  a.status, a.rejection_reason,
  a.featured_pin AS featured, a.current_revision, a.content_hash, a.preview_hash, a.thumbnail_hash,
  a.download_count, a.favorite_count, a.created_at,
  a.updated_at, a.published_at, a.kind, a.car, a.starts_at, a.ends_at, a.purged_at, a.vote_score, a.photo_count,
  (SELECT ap.sha256 FROM artwork_photos ap WHERE ap.artwork_id = a.id AND ap.position = 0) AS first_photo_hash,
  u.username, u.avatar_url, u.bio AS creator_bio,
  (SELECT COUNT(*) FROM follows ff WHERE ff.creator_id = u.id) AS creator_followers`;

async function serializeArtworks(rows:Record<string,unknown>[], request:Request, env:Env, user:SessionUser|null) {
  const context=await getViewerAccess(env,request,user);
  const owned=rows.filter(row=>row.creator_id===user?.id && row.kind==='vinyl').map(row=>String(row.id));
  const contributions=await contributionStatuses(env,owned);
  return rows.map(row=>{
    const result=artworkJson(row,user);
    const access=artworkAccess(row,context);
    result.access=access;
    if (contributions.has(String(row.id))) result.contribution=contributions.get(String(row.id));
    if (access.restriction_reason==='unavailable') {
      result.preview_url='';result.thumbnail_url='';result.download_url='';result.photo_urls=[];
    }
    return result;
  });
}

function uploadCreditStatements(env:Env,user:SessionUser,upload:ValidatedUpload,id:string,revision:number,previewKey:string) {
  if (!upload.creditFingerprint) throw new Error('Validated fingerprint missing');
  return revisionContributionStatements(env,{artworkId:id,creatorId:user.id,revision,contentHash:upload.contentHash,
    authorship:upload.creditAuthorship||'unknown',fingerprint:upload.creditFingerprint,expectedPreviewKey:previewKey});
}

export async function visibleArtwork(
  env: Env,
  id: string,
  user: SessionUser | null,
  allowPublishedSupporterThumbnail = false,
  request?: Request,
  metadataOnly = false,
): Promise<Record<string, unknown>> {
  const row = await env.DB.prepare(
    `SELECT ${ARTWORK_COLUMNS},
       (SELECT value FROM artwork_votes av WHERE av.artwork_id = a.id AND av.user_id = ?2) AS user_vote,
       EXISTS(SELECT 1 FROM favorites f WHERE f.artwork_id = a.id AND f.user_id = ?2) AS is_favorite,
       EXISTS(SELECT 1 FROM follows fw WHERE fw.creator_id = u.id AND fw.follower_id = ?2) AS is_followed
     FROM artworks a JOIN users u ON u.id = a.creator_id
     WHERE a.id = ?1 AND (a.status = 'published' OR a.creator_id = ?2) LIMIT 1`,
  ).bind(id, user?.id || "").first<Record<string, unknown>>();
  if (!row) throw new HttpError(404, "artwork_not_found");
  const verifiedMode=getAccessPolicy(env).mode==='verified_v1';
  if (verifiedMode && row.status==='removed') throw new HttpError(404,'artwork_not_found');
  assertAvailable(row, user, true);
  const publicThumbnail = allowPublishedSupporterThumbnail && String(row.status) === "published";
  if (verifiedMode && Boolean(row.supporter_only) && !publicThumbnail && !metadataOnly) {
    if (!request) throw new Error('Request context required');
    requireRestrictedAccess(await getViewerAccess(env,request,user));
  } else if (!verifiedMode && Boolean(row.supporter_only) && !hasActiveSupporter(user) && !publicThumbnail) {
    throw new HttpError(404, "artwork_not_found");
  }
  return row;
}

export async function handleListArtworks(request: Request, env: Env): Promise<Response> {
  const url = new URL(request.url);
  const user = await optionalUser(request, env);
  const verifiedMode=getAccessPolicy(env).mode==='verified_v1';
  const gallery = url.searchParams.get('view') === 'gallery';
  let search = (url.searchParams.get("search") || "").trim().slice(0, 100);
  const category = url.searchParams.get("category") || "All";
  const game = url.searchParams.get("game") || "All";
  const creator = (url.searchParams.get("creator") || "").trim().toLocaleLowerCase("en-US");
  const classificationValue = url.searchParams.get("classification");
  const classification = classificationValue == null || classificationValue === ""
    ? ""
    : validateClassification(classificationValue);
  const requestedSort = SORTS.has(url.searchParams.get("sort") || "") ? String(url.searchParams.get("sort")) : "featured";
  const scope = SCOPES.has(url.searchParams.get("scope") || "") ? String(url.searchParams.get("scope")) : "browse";
  const claimsView=url.searchParams.get('contribution_view')==='claims';
  if (claimsView && (!gallery || scope!=='mine')) throw new HttpError(400,'invalid_contribution_view');
  if (scope==='verified' || claimsView) {
    if (!verifiedMode) throw new HttpError(409,'verified_policy_disabled');
    requireAccessContract(request);
  }
  const discovery = gallery && scope === "browse" && ["hot", "rising"].includes(url.searchParams.get("sort") || "");
  const sort = scope === "featured" ? "featured" : discovery ? url.searchParams.get("sort")! : requestedSort;
  const page = scope === "featured"
    ? 1
    : Math.max(1, Math.min(10000, Number.parseInt(url.searchParams.get("page") || "1", 10) || 1));
  const requestedLimit = Math.max(1, Math.min(60, Number.parseInt(url.searchParams.get("limit") || "24", 10) || 24));
  const limit = scope === "featured" ? FEATURED_ARTWORK_LIMIT : requestedLimit;
  if (((scope === "supporters" && !verifiedMode) || scope === "mine" || scope === "favorites" || scope === "following") && !user) {
    throw new HttpError(401, "authentication_required");
  }
  const supporterActive = hasActiveSupporter(user);
  if (scope === "supporters" && !verifiedMode) requireActiveSupporter(user);

  const conditions: string[] = [];
  if (claimsView) conditions.push("a.kind='vinyl'");
  if (scope==='verified' || verifiedMode && scope==='supporters') conditions.push('a.supporter_only=1');
  if (!gallery) conditions.push("a.kind = 'vinyl'");
  if (gallery && url.searchParams.get('kind') && url.searchParams.get('kind') !== 'All') {
    if (!['vinyl', 'livery'].includes(url.searchParams.get('kind')!)) throw new HttpError(400, 'invalid_kind');
    conditions.push(url.searchParams.get('kind') === 'livery' ? "a.kind = 'livery'" : "a.kind = 'vinyl'");
  }
  if (scope !== 'mine') conditions.push(AVAILABLE_SQL);
  else if (!claimsView) conditions.push("a.purged_at IS NULL AND (a.ends_at IS NULL OR a.ends_at > strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))");
  if (scope === 'timed') conditions.push('a.ends_at IS NOT NULL');
  if (gallery && url.searchParams.get('supporters') === '1') conditions.push('a.supporter_only = 1');
  const parameters: unknown[] = [];
  const bind = (value: unknown): string => {
    parameters.push(value);
    return `?${parameters.length}`;
  };

  if (scope === "mine") {
    conditions.push(`a.creator_id = ${bind(user?.id || "")}`);
    if (!claimsView) conditions.push("a.status <> 'removed'");
  } else {
    conditions.push("a.status = 'published'");
  }
  if (user) {
    conditions.push(`NOT EXISTS(
      SELECT 1 FROM ignored_users iu
       WHERE iu.viewer_id = ${bind(user.id)} AND iu.ignored_id = a.creator_id
    )`);
  }
  if (!gallery && (scope === "browse" || scope === "supporters" || scope === "following")) {
    conditions.push("a.featured_pin = 0");
  }
  if (scope === "favorites") {
    conditions.push(`EXISTS(SELECT 1 FROM favorites sf WHERE sf.artwork_id = a.id AND sf.user_id = ${bind(user?.id || "")})`);
  }
  if (scope === "following") {
    conditions.push(`EXISTS(SELECT 1 FROM follows sw WHERE sw.creator_id = a.creator_id AND sw.follower_id = ${bind(user?.id || "")})`);
  }
  if (scope === "featured" || gallery || verifiedMode && (scope==='supporters' || scope==='verified')) {
    // Gallery metadata and published compact thumbnails are visible to everyone. Full
    // supporter previews and JSON downloads remain protected by asset routes.
  } else if (scope === "supporters") {
    conditions.push("a.supporter_only = 1");
  } else if (scope === "browse" || !supporterActive) {
    conditions.push("a.supporter_only = 0");
  }
  if (gallery && search) {
    // Keep ordinary text in FTS; exact tags and handles are AND filters.
    search = search.replace(/(?:^|\s)(?:@([\p{L}\p{N}_]{1,24})|#(?:"([^"]{1,24})"|([\p{L}\p{N}_.-]{1,24})))(?=\s|$)/gu,
      (_match, handle, phrase, tag) => {
        if (handle) conditions.push(`u.username_norm = ${bind(handle.toLocaleLowerCase("en-US"))}`);
        else conditions.push(`EXISTS(SELECT 1 FROM json_each(a.tags_json) WHERE value = ${bind(phrase || tag)} COLLATE NOCASE)`);
        return " ";
      }).trim();
  }
  if (search && (gallery || scope !== "featured")) {
    search = search.toLocaleLowerCase("en-US");
    const fts = scope === "mine" ? "" : fullTextQuery(search);
    if (fts) {
      conditions.push(`a.id IN (SELECT artwork_id FROM artwork_search WHERE artwork_search MATCH ${bind(fts)})`);
    } else {
      const pattern = `%${search.replace(/[\\%_]/g, "\\$&")}%`;
      const token = bind(pattern);
      conditions.push(`(lower(a.title) LIKE ${token} ESCAPE '\\' OR lower(a.description) LIKE ${token} ESCAPE '\\' OR lower(a.tags_json) LIKE ${token} ESCAPE '\\' OR lower(u.username) LIKE ${token} ESCAPE '\\')`);
    }
  }
  if (category !== "All" && (gallery || scope !== "featured")) {
    if (!(CATEGORIES as readonly string[]).includes(category)) throw new HttpError(400, "invalid_category");
    conditions.push(`a.category = ${bind(category)}`);
  }
  if (game !== "All" && (gallery || scope !== "featured")) {
    if (!(GAMES as readonly string[]).includes(game)) throw new HttpError(400, "invalid_game");
    conditions.push(`EXISTS(SELECT 1 FROM json_each(a.games_json) WHERE value = ${bind(game)})`);
  }
  if (classification && (gallery || scope !== "featured")) conditions.push(`a.classification = ${bind(classification)}`);
  if (creator && (gallery || scope !== "featured")) conditions.push(`u.username_norm = ${bind(creator)}`);

  const orderBy: Record<string, string> = {
    votes: "a.vote_score DESC, a.published_at DESC, a.id DESC",
    featured: "a.featured_pin DESC, a.published_at DESC, a.id DESC",
    trending: "((a.download_count + a.favorite_count * 4.0 + a.featured_pin * 20.0) / MAX(2.0, julianday('now') - julianday(a.published_at) + 2.0)) DESC, a.published_at DESC",
    new: "a.published_at DESC, a.id DESC",
    downloads: "a.download_count DESC, a.favorite_count DESC, a.published_at DESC, a.id DESC",
    favorites: "a.favorite_count DESC, a.download_count DESC, a.published_at DESC",
    name: "lower(a.title) ASC, a.id ASC",
  };
  const where = conditions.length ? `WHERE ${conditions.join(" AND ")}` : "";
  const featured = scope === "featured";
  const day = featured || discovery ? bind(await ensureFeaturedScores(env)) : "";
  const selection = featured ? featuredSelection(where, day)
    : discovery ? discoverySelection(where, day, sort === "rising") : "";
  const countParameters = parameters.slice();
  const join = featured ? "JOIN picks ON picks.id = a.id"
    : discovery ? "JOIN discovery ON discovery.id = a.id" : where;
  const ordering = featured ? "picks.priority, picks.downloads DESC, picks.accounts DESC, a.created_at DESC, a.id DESC"
    : discovery ? "discovery.score DESC, discovery.secondary DESC, a.created_at DESC, a.id DESC" : orderBy[sort];
  const userToken = bind(user?.id || "");
  const limitToken = bind(limit);
  const offsetToken = bind((page - 1) * limit);
  const query = `
    ${selection}
    SELECT ${ARTWORK_COLUMNS},
      ${featured ? "CASE picks.priority WHEN 0 THEN 'pinned' WHEN 1 THEN 'popular' ELSE 'recent' END AS featured_reason," : ""}
      (SELECT value FROM artwork_votes av WHERE av.artwork_id = a.id AND av.user_id = ${userToken}) AS user_vote,
      EXISTS(SELECT 1 FROM favorites f WHERE f.artwork_id = a.id AND f.user_id = ${userToken}) AS is_favorite,
      EXISTS(SELECT 1 FROM follows fw WHERE fw.creator_id = u.id AND fw.follower_id = ${userToken}) AS is_followed
    FROM artworks a JOIN users u ON u.id = a.creator_id
    ${join}
    ORDER BY ${ordering}
    LIMIT ${limitToken} OFFSET ${offsetToken}`;
  const result = await env.DB.prepare(query).bind(...parameters).all<Record<string, unknown>>();

  let total = result.results.length;
  if (featured) {
    // Older clients filter this scope by the flag. Never persist automatic picks as pins.
    for (const row of result.results) row.featured = 1;
  } else {
    const count = await env.DB.prepare(discovery
      ? `${selection} SELECT COUNT(*) AS total FROM discovery`
      : `SELECT COUNT(*) AS total FROM artworks a JOIN users u ON u.id = a.creator_id ${where}`
    ).bind(...countParameters).first<{ total: number }>();
    total = integerValue(count?.total);
  }
  return jsonResponse({
    items: await serializeArtworks(result.results || [],request,env,user),
    page,
    page_size: limit,
    total,
    page_count: Math.max(1, Math.ceil(total / limit)),
    sort,
    scope,
    classification: scope === "featured" ? "all" : classification || "all",
  }, 200, { "Cache-Control": "private, no-store" });
}

export async function handleArtworkDetail(request: Request, env: Env, id: string): Promise<Response> {
  const user = await optionalUser(request, env);
  const row = await visibleArtwork(env, id, user,false,request,true);
  const revisions = await env.DB.prepare(
    `SELECT revision, shape_count, change_note, created_at, status
       FROM artwork_revisions
      WHERE artwork_id = ?1
        AND (status = 'published' OR ?2 = (SELECT creator_id FROM artworks WHERE id = ?1))
      ORDER BY revision DESC`,
  ).bind(id, user?.id || "").all<Record<string, unknown>>().catch(() => ({ results: [] as Record<string, unknown>[] }));
  return jsonResponse({ artwork:(await serializeArtworks([row],request,env,user))[0], revisions: revisions.results || [] });
}

export async function handleUpdateArtworkMetadata(request: Request, env: Env, id: string): Promise<Response> {
  const user = await requireUser(request, env);
  await enforceRateLimit(env, user.id, "artwork_metadata", 30, 3600);
  const current = await env.DB.prepare(
    `SELECT a.creator_id, a.current_revision, a.description, a.category, a.tags_json, a.updated_at,
            a.ends_at, a.purged_at
       FROM artworks a JOIN artwork_revisions r ON r.artwork_id = a.id AND r.revision = a.current_revision
      WHERE a.id = ?1 AND a.status <> 'removed'`,
  ).bind(id).first<Record<string, unknown>>();
  if (!current) throw new HttpError(404, "artwork_not_found");
  if (current.creator_id !== user.id) throw new HttpError(403, "not_artwork_owner");
  assertAvailable(current, user, true);

  const value = await readJsonObject(request, 8192);
  const fields = ["tags", "description", "category"];
  if (!fields.some(key => key in value) ||
      Object.keys(value).some(key => !fields.includes(key) && key !== "if_updated_at")) {
    throw new HttpError(400, "invalid_metadata", "Only tags, category and description can be changed here.");
  }
  const tags = "tags" in value ? validateTags(value.tags) : parseList(current.tags_json);
  const description = "description" in value ? plainText(value.description, "description", 800) : String(current.description);
  const category = "category" in value ? plainText(value.category, "category", 40, true) : String(current.category);
  if ("category" in value && !(CATEGORIES as readonly string[]).includes(category)) throw new HttpError(400, "invalid_category");
  const conflict = () => new HttpError(409, "artwork_changed", "This upload has changed. Refresh and reopen its details.");
  if ("if_updated_at" in value && value.if_updated_at !== current.updated_at) throw conflict();

  // Only a successful compare-and-set creates the event authorizing this batch.
  const event = crypto.randomUUID();
  const accepted = "EXISTS (SELECT 1 FROM moderation_events WHERE id = ?2 AND artwork_id = ?1)";
  // Even two edits in the same millisecond must get different concurrency tokens.
  const now = new Date(Math.max(Date.now(), (Date.parse(String(current.updated_at)) || 0) + 1)).toISOString();
  const [audit] = await env.DB.batch([
    env.DB.prepare(
      `INSERT INTO moderation_events(id, artwork_id, actor, action, note, created_at)
       SELECT ?2, id, ?3, 'owner_metadata_updated', ?4, ?5 FROM artworks
        WHERE id = ?1 AND creator_id = ?6 AND current_revision = ?7 AND updated_at = ?8
          AND status <> 'removed' AND purged_at IS NULL AND (ends_at IS NULL OR ends_at > ?5)`,
    ).bind(id, event, user.username, JSON.stringify({ tags, category, fields: fields.filter(key => key in value) }),
           now, user.id, current.current_revision, current.updated_at),
    env.DB.prepare(
      `UPDATE artworks SET tags_json = ?3, description = ?4, category = ?5, updated_at = ?6
        WHERE id = ?1 AND ${accepted}`,
    ).bind(id, event, JSON.stringify(tags), description, category, now),
    env.DB.prepare(
      `UPDATE artwork_revisions SET manifest_json = json_set(manifest_json,
          '$.tags', json(?3), '$.description', ?4, '$.category', ?5)
        WHERE artwork_id = ?1 AND revision = ?6 AND ${accepted}`,
    ).bind(id, event, JSON.stringify(tags), description, category, current.current_revision),
    env.DB.prepare(`DELETE FROM artwork_search WHERE artwork_id = ?1 AND ${accepted}`).bind(id, event),
    env.DB.prepare(
      `INSERT INTO artwork_search(artwork_id, title, description, creator, tags)
       SELECT a.id, a.title, a.description, u.username, ?3
         FROM artworks a JOIN users u ON u.id = a.creator_id
        WHERE a.id = ?1 AND a.status = 'published' AND ${accepted}`,
    ).bind(id, event, tags.join(" ")),
  ]);
  if (!audit?.meta.changes) throw conflict();

  const row = await visibleArtwork(env, id, user,false,request,true);
  return jsonResponse({ artwork:(await serializeArtworks([row],request,env,user))[0] });
}

async function duplicateCheck(
  env: Env,
  upload: ValidatedUpload,
  excludeArtwork = "",
  ignoreArtwork = "",
): Promise<void> {
  const row = await env.DB.prepare(
    `SELECT a.id, r.content_hash, r.preview_hash
       FROM artwork_revisions r JOIN artworks a ON a.id = r.artwork_id
      WHERE (r.content_hash = ?1 OR r.preview_hash = ?2)
        AND (?3 = '' OR a.id <> ?3)
      ORDER BY r.created_at DESC LIMIT 1`,
  ).bind(upload.contentHash, upload.previewHash, ignoreArtwork).first<Record<string, unknown>>();
  if (!row) return;
  if (excludeArtwork && row.id === excludeArtwork) {
    throw new HttpError(409, "duplicate_revision", "This revision is identical to the current artwork.");
  }
  const code = row.content_hash === upload.contentHash ? "duplicate_artwork" : "duplicate_preview";
  throw new HttpError(409, code, code === "duplicate_artwork"
    ? "This exact design is already in the community library."
    : "This preview is already attached to another community upload.");
}

interface OwnerRemovedArtwork {
  id: string;
  current_revision: number;
  classification: ArtworkClassification;
  supporter_only: number;
  preview_key: string;
  thumbnail_key: string;
  moderation_event_id: string;
}

async function ownerRemovedArtwork(
  env: Env,
  creatorId: string,
  contentHash: string,
): Promise<OwnerRemovedArtwork | null> {
  // Audit insertion order reflects committed changes; request timestamps can arrive late.
  return env.DB.prepare(
    `SELECT a.id, a.current_revision, a.classification, a.supporter_only, r.preview_key, r.thumbnail_key,
            (SELECT me.id FROM moderation_events me WHERE me.artwork_id = a.id
              ORDER BY me.rowid DESC LIMIT 1) AS moderation_event_id
       FROM artworks a
       JOIN artwork_revisions r
         ON r.artwork_id = a.id AND r.revision = a.current_revision
      WHERE a.creator_id = ?1
        AND a.status = 'removed'
        AND a.kind = 'vinyl' AND a.purged_at IS NULL
        AND (a.ends_at IS NULL OR julianday(a.ends_at) > julianday('now'))
        AND a.content_hash = ?2
        AND r.content_hash = ?2
        AND (SELECT me.action FROM moderation_events me
              WHERE me.artwork_id = a.id AND me.action IN ('owner_removed', 'remove')
              ORDER BY me.rowid DESC LIMIT 1) = 'owner_removed'
      ORDER BY a.updated_at DESC LIMIT 1`,
  ).bind(creatorId, contentHash).first<OwnerRemovedArtwork>();
}

function revisionManifest(
  upload: ValidatedUpload,
  classification: ArtworkClassification = upload.classification,
  supporterOnly: boolean = upload.supporterOnly,
): string {
  return JSON.stringify({
    client_version: upload.clientVersion,
    title: upload.title,
    description: upload.description,
    category: upload.category,
    classification,
    supporter_only: supporterOnly,
    tags: upload.tags,
    games: upload.games,
    source_schema: upload.sourceSchema,
    schema_label: upload.schemaLabel,
    schema_known: upload.schemaKnown,
    license: upload.license,
    shape_count: upload.shapeCount,
    group_count: upload.groupCount,
    uses_masks: upload.usesMasks,
  });
}

function parseManifest(value: unknown): Record<string, unknown> {
  try {
    const parsed = JSON.parse(String(value || "{}"));
    return parsed && typeof parsed === "object" && !Array.isArray(parsed)
      ? parsed as Record<string, unknown>
      : {};
  } catch {
    return {};
  }
}

async function writeRevisionAssets(
  env: Env,
  id: string,
  revision: number,
  upload: ValidatedUpload,
): Promise<{ designKey: string; previewKey: string; thumbnailKey: string }> {
  const assetVersion = crypto.randomUUID();
  const designKey = `artworks/${id}/r${revision}/${assetVersion}/design.json`;
  const previewKey = `artworks/${id}/r${revision}/${assetVersion}/preview.png`;
  const thumbnailKey = `artworks/${id}/r${revision}/${assetVersion}/thumbnail.png`;
  await env.ASSETS.put(designKey, upload.designBytes, {
    httpMetadata: { contentType: "application/json; charset=utf-8", cacheControl: "private, no-store" },
    customMetadata: { sha256: upload.contentHash, artworkId: id, revision: String(revision) },
  });
  try {
    await env.ASSETS.put(previewKey, upload.previewBytes, {
      httpMetadata: { contentType: "image/png", cacheControl: "public, max-age=86400" },
      customMetadata: { sha256: upload.previewHash, artworkId: id, revision: String(revision) },
    });
    await env.ASSETS.put(thumbnailKey, upload.thumbnailBytes, {
      httpMetadata: { contentType: "image/png", cacheControl: "public, max-age=86400" },
      customMetadata: { sha256: upload.thumbnailHash, artworkId: id, revision: String(revision) },
    });
  } catch (error) {
    await Promise.all([env.ASSETS.delete(designKey), env.ASSETS.delete(previewKey), env.ASSETS.delete(thumbnailKey)]);
    throw error;
  }
  return { designKey, previewKey, thumbnailKey };
}

async function writeRestoredPreviewAssets(
  env: Env,
  id: string,
  revision: number,
  upload: ValidatedUpload,
): Promise<{ previewKey: string; thumbnailKey: string }> {
  const assetVersion = crypto.randomUUID();
  const previewKey = `artworks/${id}/r${revision}/${assetVersion}/preview.png`;
  const thumbnailKey = `artworks/${id}/r${revision}/${assetVersion}/thumbnail.png`;
  await env.ASSETS.put(previewKey, upload.previewBytes, {
    httpMetadata: { contentType: "image/png", cacheControl: "public, max-age=86400" },
    customMetadata: { sha256: upload.previewHash, artworkId: id, revision: String(revision) },
  });
  try {
    await env.ASSETS.put(thumbnailKey, upload.thumbnailBytes, {
      httpMetadata: { contentType: "image/png", cacheControl: "public, max-age=86400" },
      customMetadata: { sha256: upload.thumbnailHash, artworkId: id, revision: String(revision) },
    });
  } catch (error) {
    await Promise.all([env.ASSETS.delete(previewKey), env.ASSETS.delete(thumbnailKey)]);
    throw error;
  }
  return { previewKey, thumbnailKey };
}

async function restoreOwnerRemovedArtwork(
  request: Request,
  env: Env,
  user: SessionUser,
  upload: ValidatedUpload,
  removed: OwnerRemovedArtwork,
  autoPublish: boolean,
): Promise<Response> {
  await duplicateCheck(env, upload, "", removed.id);
  const id = removed.id;
  const revision = integerValue(removed.current_revision);
  const now = new Date().toISOString();
  const status = autoPublish ? "published" : "pending";
  const supporterOnly = upload.supporterOnly;
  if (supporterOnly) requireRestrictedAccess(await getViewerAccess(env,request,user));
  const classification = upload.classification;
  const assets = await writeRestoredPreviewAssets(env, id, revision, upload);
  try {
    // Accept a new owner declaration, but do not overwrite changes made during upload.
    const statements = [
      env.DB.prepare(
        `UPDATE artwork_revisions
            SET preview_hash = ?3, thumbnail_hash = ?4,
                preview_key = ?5, thumbnail_key = ?6,
                preview_bytes = ?7, thumbnail_bytes = ?8,
                manifest_json = ?9, uses_masks = ?14, status = ?10, rejection_reason = '',
                change_note = 'Restored by the owner with regenerated preview assets.'
          WHERE artwork_id = ?1 AND revision = ?2
            AND status = 'removed' AND preview_key = ?11 AND content_hash = ?12
            AND EXISTS(
              SELECT 1 FROM artworks a
               WHERE a.id = ?1 AND a.creator_id = ?13 AND a.status = 'removed'
                 AND a.classification = ?15 AND a.current_revision = ?2
                 AND (SELECT me.id FROM moderation_events me
                       WHERE me.artwork_id = a.id
                       ORDER BY me.rowid DESC LIMIT 1) = ?16
            ) RETURNING artwork_id`,
      ).bind(
        id, revision, upload.previewHash, upload.thumbnailHash,
        assets.previewKey, assets.thumbnailKey, upload.previewBytes.length, upload.thumbnailBytes.length,
        revisionManifest(upload, classification, supporterOnly), status, removed.preview_key, upload.contentHash, user.id,
        upload.usesMasks ? 1 : 0, removed.classification, removed.moderation_event_id,
      ),
      env.DB.prepare(
        `UPDATE artworks
            SET status = ?6, rejection_reason = '', featured = 0, featured_pin = 0, current_revision = ?4,
                title = ?7, description = ?8, category = ?9,
                tags_json = ?10, games_json = ?11, source_schema = ?12, schema_known = ?13,
                license = ?14, shape_count = ?15, group_count = ?16, uses_masks = ?21,
                 content_hash = ?3, preview_hash = ?17, thumbnail_hash = ?18,
                updated_at = ?19, classification = ?20, supporter_only = ?22,
                starts_at = ?23, ends_at = ?24,
                published_at = CASE WHEN ?6 = 'published' THEN COALESCE(published_at, ?19) ELSE published_at END
          WHERE id = ?1 AND creator_id = ?2 AND status = 'removed' AND content_hash = ?3
            AND EXISTS(
              SELECT 1 FROM artwork_revisions r
               WHERE r.artwork_id = ?1 AND r.revision = ?4 AND r.preview_key = ?5 AND r.status = ?6
            )
            AND (SELECT me.id FROM moderation_events me
                  WHERE me.artwork_id = ?1
                  ORDER BY me.rowid DESC LIMIT 1) = ?25 RETURNING id`,
      ).bind(
        id, user.id, upload.contentHash, revision, assets.previewKey, status,
        upload.title, upload.description, upload.category, JSON.stringify(upload.tags),
        JSON.stringify(upload.games), upload.sourceSchema, upload.schemaKnown ? 1 : 0,
        upload.license, upload.shapeCount, upload.groupCount,
         upload.previewHash, upload.thumbnailHash, now,
        classification, upload.usesMasks ? 1 : 0, supporterOnly ? 1 : 0,
        upload.startsAt, upload.endsAt, removed.moderation_event_id,
       ),
    ];
    if (autoPublish) {
      statements.push(
        env.DB.prepare(
          `DELETE FROM artwork_search WHERE artwork_id = ?1
            AND EXISTS(SELECT 1 FROM artwork_revisions r
                        WHERE r.artwork_id = ?1 AND r.revision = ?2 AND r.preview_key = ?3)`,
        ).bind(id, revision, assets.previewKey),
        env.DB.prepare(
          `INSERT INTO artwork_search(artwork_id, title, description, creator, tags)
           SELECT ?1, ?2, ?3, u.username, ?4
             FROM artworks a JOIN users u ON u.id = a.creator_id
            WHERE a.id = ?1 AND a.status = 'published'
              AND EXISTS(SELECT 1 FROM artwork_revisions r
                          WHERE r.artwork_id = ?1 AND r.revision = ?5 AND r.preview_key = ?6)`,
        ).bind(id, upload.title, upload.description, upload.tags.join(" "), revision, assets.previewKey),
      );
    }
    statements.push(env.DB.prepare(
      `INSERT INTO moderation_events(id, artwork_id, actor, action, note, created_at)
       SELECT ?1, ?2, ?3, 'owner_restored', ?7, ?4
        WHERE EXISTS(SELECT 1 FROM artwork_revisions r
                      WHERE r.artwork_id = ?2 AND r.revision = ?5 AND r.preview_key = ?6)`,
    ).bind(crypto.randomUUID(), id, user.username, now, revision, assets.previewKey,
      `Revalidated with regenerated preview assets and owner-selected audience. Classification: ${removed.classification} -> ${classification}.`));
    statements.push(...uploadCreditStatements(env,user,upload,id,revision,assets.previewKey));
    const results = await env.DB.batch(statements);
    if (results[0]?.results.length !== 1 || results[1]?.results.length !== 1) {
      throw new HttpError(409, "restore_conflict", "This artwork changed while it was being restored. Refresh the library and try again.");
    }
  } catch (error) {
    await Promise.all([env.ASSETS.delete(assets.previewKey), env.ASSETS.delete(assets.thumbnailKey)]);
    await duplicateCheck(env, upload, "", id);
    throw error;
  }
  await Promise.all([
    env.ASSETS.delete(removed.preview_key).catch(() => undefined),
    env.ASSETS.delete(removed.thumbnail_key).catch(() => undefined),
  ]);
  const row = await visibleArtwork(env, id, user,false,request,true);
  return jsonResponse({ artwork:(await serializeArtworks([row],request,env,user))[0], moderation_required: !autoPublish, restored: true }, 201);
}

export async function handleCreateArtwork(request: Request, env: Env, ctx: ExecutionContext): Promise<Response> {
  const user = await requireUser(request, env);
  await enforceRateLimit(
    env,
    user.id,
    "upload",
    NEW_ARTWORK_UPLOAD_LIMIT,
    NEW_ARTWORK_UPLOAD_WINDOW_SECONDS,
  );
  const versionPolicy = await getVersionPolicy(env);
  const access=validateAudience(await readJsonObject(request,MAX_UPLOAD_BODY),await getViewerAccess(env,request,user),'vinyl');
  const upload = await validateUpload(
    access.value,
    effectiveMinimumUploadVersion(env, versionPolicy),
    env.REQUIRE_MODERN_UPLOAD_CLIENT !== "0",
  );
  upload.creditAuthorship=access.authorship;
  upload.creditFingerprint=await vinylFingerprint(upload.design);
  const schedule = { startsAt: upload.startsAt || null, endsAt: upload.endsAt || null };
  if (upload.clientVersion !== "legacy"
      && compareKfpsVersions(upload.clientVersion, versionPolicy.minimumVersion) > 0) {
    ctx.waitUntil(maybeSyncVersionPolicy(env).catch((error) => {
      console.error("Upload-triggered KFPS VERSION synchronization failed", error);
    }));
  }
  const autoPublish = shouldPublishValidatedUpload(env, user);
  const removed = await ownerRemovedArtwork(env, user.id, upload.contentHash);
  if (removed) return restoreOwnerRemovedArtwork(request,env, user, upload, removed, autoPublish);
  await duplicateCheck(env, upload);
  const id = crypto.randomUUID();
  const revision = 1;
  const now = new Date().toISOString();
  const status = autoPublish ? "published" : "pending";
  const assets = await writeRevisionAssets(env, id, revision, upload);
  try {
    const statements = [
      env.DB.prepare(
        `INSERT INTO artworks(
          id, creator_id, title, description, category, classification, supporter_only, tags_json, games_json,
          source_schema, schema_known, license, shape_count, group_count, status,
          content_hash, preview_hash, thumbnail_hash,
          created_at, updated_at, published_at, uses_masks, starts_at, ends_at
        ) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10, ?11, ?12, ?13, ?14, ?15, ?16, ?17, ?18, ?19, ?19, ?20, ?21, ?22, ?23)`,
      ).bind(
        id, user.id, upload.title, upload.description, upload.category, upload.classification,
        upload.supporterOnly ? 1 : 0, JSON.stringify(upload.tags),
        JSON.stringify(upload.games), upload.sourceSchema, upload.schemaKnown ? 1 : 0,
        upload.license, upload.shapeCount, upload.groupCount, status,
        upload.contentHash, upload.previewHash, upload.thumbnailHash, now, autoPublish ? now : null,
        upload.usesMasks ? 1 : 0,
        schedule.startsAt, schedule.endsAt,
      ),
      env.DB.prepare(
        `INSERT INTO artwork_revisions(
          artwork_id, revision, content_hash, preview_hash, thumbnail_hash,
          design_key, preview_key, thumbnail_key, design_bytes, preview_bytes, thumbnail_bytes,
          shape_count, manifest_json, status, created_at, uses_masks
        ) VALUES (?1, 1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10, ?11, ?12, ?13, ?14, ?15)`,
      ).bind(id, upload.contentHash, upload.previewHash, upload.thumbnailHash,
        assets.designKey, assets.previewKey, assets.thumbnailKey,
        upload.designBytes.length, upload.previewBytes.length, upload.thumbnailBytes.length,
        upload.shapeCount, revisionManifest(upload), status, now, upload.usesMasks ? 1 : 0),
      env.DB.prepare(
        "INSERT INTO moderation_events(id, artwork_id, actor, action, note, created_at) VALUES (?1, ?2, ?3, ?4, ?5, ?6)",
      ).bind(crypto.randomUUID(), id, user.username, autoPublish ? "validated_auto_publish" : "submitted", "", now),
    ];
    if (autoPublish) {
      statements.push(env.DB.prepare(
        "INSERT INTO artwork_search(artwork_id, title, description, creator, tags) VALUES (?1, ?2, ?3, ?4, ?5)",
      ).bind(id, upload.title, upload.description, user.username, upload.tags.join(" ")));
    }
    statements.push(...uploadCreditStatements(env,user,upload,id,revision,assets.previewKey));
    await env.DB.batch(statements);
  } catch (error) {
    await Promise.all([
      env.ASSETS.delete(assets.designKey), env.ASSETS.delete(assets.previewKey), env.ASSETS.delete(assets.thumbnailKey),
    ]);
    await duplicateCheck(env, upload);
    throw error;
  }
  const row = await visibleArtwork(env, id, user,false,request,true);
  return jsonResponse({ artwork:(await serializeArtworks([row],request,env,user))[0], moderation_required: !autoPublish }, 201);
}

export async function handleCreateRevision(
  request: Request,
  env: Env,
  ctx: ExecutionContext,
  id: string,
): Promise<Response> {
  const user = await requireUser(request, env);
  const current = await env.DB.prepare(
    "SELECT creator_id, current_revision, status, classification, supporter_only, kind, starts_at, ends_at, purged_at FROM artworks WHERE id = ?1 AND status <> 'removed' LIMIT 1",
  ).bind(id).first<{
    creator_id: string;
    current_revision: number;
    status: string;
    classification: ArtworkClassification;
    supporter_only: number;
    kind: string;
    starts_at: string | null;
    ends_at: string | null;
    purged_at: string | null;
  }>();
  if (!current) throw new HttpError(404, "artwork_not_found");
  if (current.creator_id !== user.id) throw new HttpError(403, "not_artwork_owner");
  assertAvailable(current, user, true);
  if (current.kind !== 'vinyl' || current.ends_at) throw new HttpError(409, 'revision_not_supported', 'Upload a new livery or timed release instead of replacing its files.');
  await enforceRateLimit(env, user.id, "revision", 8, 3600);
  const value = await readJsonObject(request, MAX_UPLOAD_BODY);
  const access=validateAudience(value,await getViewerAccess(env,request,user),'vinyl');
  const changeNote = plainText(value.change_note, "change_note", 240, true);
  const versionPolicy = await getVersionPolicy(env);
  const upload = await validateUpload(
    access.value,
    effectiveMinimumUploadVersion(env, versionPolicy),
    env.REQUIRE_MODERN_UPLOAD_CLIENT !== "0",
  );
  upload.creditAuthorship=access.authorship;
  upload.creditFingerprint=await vinylFingerprint(upload.design);
  if (upload.clientVersion !== "legacy"
      && compareKfpsVersions(upload.clientVersion, versionPolicy.minimumVersion) > 0) {
    ctx.waitUntil(maybeSyncVersionPolicy(env).catch((error) => {
      console.error("Revision-triggered KFPS VERSION synchronization failed", error);
    }));
  }
  if (upload.classification !== current.classification) {
    throw new HttpError(409, "classification_immutable", "Classification cannot be changed in a revision.");
  }
  const supporterOnly = Boolean(current.supporter_only);
  if (upload.supporterOnly !== supporterOnly) {
    throw new HttpError(409, "supporter_visibility_immutable", "Supporter-only visibility cannot be changed in a revision.");
  }
  const classification = current.classification;
  await duplicateCheck(env, upload, id);
  const latest = await env.DB.prepare(
    "SELECT MAX(revision) AS revision FROM artwork_revisions WHERE artwork_id = ?1",
  ).bind(id).first<{ revision: number }>();
  const revision = integerValue(latest?.revision) + 1;
  const now = new Date().toISOString();
  const autoPublish = shouldPublishValidatedUpload(env, user);
  const status = autoPublish ? "published" : "pending";
  const assets = await writeRevisionAssets(env, id, revision, upload);
  try {
    const statements = [
      env.DB.prepare(
        `UPDATE artwork_revisions
            SET status = 'rejected', rejection_reason = 'Superseded by a newer submitted revision.'
          WHERE artwork_id = ?1 AND status = 'pending'`,
      ).bind(id),
      env.DB.prepare(
        `INSERT INTO artwork_revisions(
          artwork_id, revision, content_hash, preview_hash, thumbnail_hash,
          design_key, preview_key, thumbnail_key, design_bytes, preview_bytes, thumbnail_bytes,
          shape_count, manifest_json, status, change_note, created_at, uses_masks
        ) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10, ?11, ?12, ?13, ?14, ?15, ?16, ?17)`,
      ).bind(id, revision, upload.contentHash, upload.previewHash, upload.thumbnailHash,
        assets.designKey, assets.previewKey, assets.thumbnailKey,
        upload.designBytes.length, upload.previewBytes.length, upload.thumbnailBytes.length,
        upload.shapeCount, revisionManifest(upload, classification, supporterOnly), status, changeNote, now,
        upload.usesMasks ? 1 : 0),
      env.DB.prepare(
        "UPDATE artworks SET updated_at = ?2 WHERE id = ?1",
      ).bind(id, now),
      env.DB.prepare(
        "INSERT INTO moderation_events(id, artwork_id, actor, action, note, created_at) VALUES (?1, ?2, ?3, ?4, ?5, ?6)",
      ).bind(crypto.randomUUID(), id, user.username, autoPublish ? "validated_auto_publish_revision" : "submitted_revision", changeNote, now),
    ];
    if (autoPublish) {
      statements.push(env.DB.prepare(
        `UPDATE artworks SET status = 'published', rejection_reason = '', current_revision = ?2,
          title = ?3, description = ?4, category = ?5, classification = ?6,
          tags_json = ?7, games_json = ?8, source_schema = ?9, schema_known = ?10,
          license = ?11, shape_count = ?12, group_count = ?13, uses_masks = ?18,
          content_hash = ?14, preview_hash = ?15, thumbnail_hash = ?16, updated_at = ?17,
          published_at = COALESCE(published_at, ?17) WHERE id = ?1`,
      ).bind(id, revision, upload.title, upload.description, upload.category, classification, JSON.stringify(upload.tags),
        JSON.stringify(upload.games), upload.sourceSchema, upload.schemaKnown ? 1 : 0,
        upload.license, upload.shapeCount, upload.groupCount,
        upload.contentHash, upload.previewHash, upload.thumbnailHash, now, upload.usesMasks ? 1 : 0));
      statements.push(
        env.DB.prepare("DELETE FROM artwork_search WHERE artwork_id = ?1").bind(id),
        env.DB.prepare(
          "INSERT INTO artwork_search(artwork_id, title, description, creator, tags) VALUES (?1, ?2, ?3, ?4, ?5)",
        ).bind(id, upload.title, upload.description, user.username, upload.tags.join(" ")),
      );
    }
    statements.push(...uploadCreditStatements(env,user,upload,id,revision,assets.previewKey));
    await env.DB.batch(statements);
  } catch (error) {
    await Promise.all([
      env.ASSETS.delete(assets.designKey), env.ASSETS.delete(assets.previewKey), env.ASSETS.delete(assets.thumbnailKey),
    ]);
    await duplicateCheck(env, upload, id);
    if (String(error).includes('classification_conflict')) {
      throw new HttpError(409,'classification_immutable','An administrator changed this classification. Refresh before submitting.');
    }
    const newest = await env.DB.prepare(
      "SELECT MAX(revision) AS revision FROM artwork_revisions WHERE artwork_id = ?1",
    ).bind(id).first<{ revision: number }>();
    if (integerValue(newest?.revision) >= revision) {
      throw new HttpError(409, "revision_conflict", "Another revision was submitted first. Refresh and try again.");
    }
    throw error;
  }
  return jsonResponse({ artwork_id: id, revision, status }, 201);
}

async function recordDownload(env: Env, id: string, user: SessionUser): Promise<void> {
  const subjectHash = await downloadSubject(user.id);
  const dayBucket = Math.floor(Date.now() / 86_400_000);
  const inserted = await env.DB.prepare(
    `INSERT OR IGNORE INTO download_events(artwork_id, subject_hash, day_bucket, created_at)
     VALUES (?1, ?2, ?3, ?4)`,
  ).bind(id, subjectHash, dayBucket, new Date().toISOString()).run();
  if ((inserted.meta.changes || 0) > 0) {
    await env.DB.prepare(
      "UPDATE artworks SET download_count = download_count + 1 WHERE id = ?1 AND status = 'published'",
    ).bind(id).run();
  }
}

export async function handleArtworkAsset(
  request: Request,
  env: Env,
  ctx: ExecutionContext,
  id: string,
  kind: "preview" | "thumbnail" | "download",
): Promise<Response> {
  const user = kind === "download"
    ? await requireUser(request, env)
    : await optionalUser(request, env);
  const row = await visibleArtwork(env, id, user, kind === "thumbnail",request);
  const revision = integerValue(row.current_revision);
  const stored = await env.DB.prepare(
    "SELECT design_key, preview_key, thumbnail_key FROM artwork_revisions WHERE artwork_id = ?1 AND revision = ?2 LIMIT 1",
  ).bind(id, revision).first<{ design_key: string; preview_key: string; thumbnail_key: string }>();
  if (!stored) throw new HttpError(404, "asset_not_found");
  const objectKey = kind === "download"
    ? stored.design_key
    : kind === "thumbnail" && stored.thumbnail_key ? stored.thumbnail_key : stored.preview_key;
  const object = await env.ASSETS.get(objectKey);
  if (!object) throw new HttpError(404, "asset_not_found");
  const headers = new Headers();
  object.writeHttpMetadata(headers);
  headers.set("ETag", object.httpEtag);
  headers.set("X-Content-Type-Options", "nosniff");
  if (kind !== "download") {
    headers.set(
      "Cache-Control",
      !row.ends_at && row.status === "published" && (!Boolean(row.supporter_only) || kind === "thumbnail")
        ? "public, max-age=3600, stale-while-revalidate=86400"
        : "private, no-store",
    );
  } else {
    if (!user) throw new HttpError(401, "authentication_required");
    const safeTitle = String(row.title || "community-artwork").replace(/[^A-Za-z0-9._-]+/g, "_").slice(0, 80) || "community-artwork";
    headers.set("Content-Disposition", `attachment; filename="${safeTitle}${row.kind === 'livery' ? '.kfpslivery' : '.json'}"`);
    headers.set("Cache-Control", "private, no-store");
    if (row.status === "published") {
      ctx.waitUntil(recordDownload(env, id, user));
    }
  }
  return new Response(object.body, { headers });
}

export async function handleFavorite(request: Request, env: Env, id: string): Promise<Response> {
  const user = await requireUser(request, env);
  await enforceRateLimit(env, user.id, "favorite", 120, 3600);
  await visibleArtwork(env, id, user,false,request);
  const value = await readJsonObject(request, 2048);
  if (typeof value.favorite !== "boolean") throw new HttpError(400, "invalid_favorite");
  const now = new Date().toISOString();
  if (value.favorite) {
    await env.DB.prepare(
      "INSERT OR IGNORE INTO favorites(user_id, artwork_id, created_at) VALUES (?1, ?2, ?3)",
    ).bind(user.id, id, now).run();
  } else {
    await env.DB.prepare("DELETE FROM favorites WHERE user_id = ?1 AND artwork_id = ?2").bind(user.id, id).run();
  }
  await env.DB.prepare(
    "UPDATE artworks SET favorite_count = (SELECT COUNT(*) FROM favorites WHERE artwork_id = ?1) WHERE id = ?1",
  ).bind(id).run();
  const count = await env.DB.prepare("SELECT favorite_count FROM artworks WHERE id = ?1").bind(id).first<{ favorite_count: number }>();
  return jsonResponse({ favorited: value.favorite, favorites: integerValue(count?.favorite_count) });
}

export async function handleFollow(request: Request, env: Env, username: string): Promise<Response> {
  const user = await requireUser(request, env);
  await enforceRateLimit(env, user.id, "follow", 120, 3600);
  const creator = await env.DB.prepare(
    "SELECT id FROM users WHERE username_norm = ?1 AND suspended_at IS NULL LIMIT 1",
  ).bind(username.toLocaleLowerCase("en-US")).first<{ id: string }>();
  if (!creator) throw new HttpError(404, "creator_not_found");
  if (creator.id === user.id) throw new HttpError(400, "cannot_follow_self");
  const value = await readJsonObject(request, 2048);
  if (typeof value.follow !== "boolean") throw new HttpError(400, "invalid_follow");
  if (value.follow) {
    await env.DB.prepare(
      "INSERT OR IGNORE INTO follows(follower_id, creator_id, created_at) VALUES (?1, ?2, ?3)",
    ).bind(user.id, creator.id, new Date().toISOString()).run();
  } else {
    await env.DB.prepare("DELETE FROM follows WHERE follower_id = ?1 AND creator_id = ?2").bind(user.id, creator.id).run();
  }
  const count = await env.DB.prepare("SELECT COUNT(*) AS total FROM follows WHERE creator_id = ?1").bind(creator.id).first<{ total: number }>();
  return jsonResponse({ followed: value.follow, followers: integerValue(count?.total) });
}

export async function handleIgnoredCreators(request: Request, env: Env): Promise<Response> {
  const user = await requireUser(request, env);
  const rows = await env.DB.prepare(
    `SELECT u.username, u.avatar_url, iu.created_at
       FROM ignored_users iu JOIN users u ON u.id = iu.ignored_id
      WHERE iu.viewer_id = ?1 AND u.suspended_at IS NULL
      ORDER BY lower(u.username) ASC, u.id ASC`,
  ).bind(user.id).all<Record<string, unknown>>();
  return jsonResponse({
    items: (rows.results || []).map((row) => ({
      username: String(row.username || ""),
      avatar_url: String(row.avatar_url || ""),
      ignored_at: String(row.created_at || ""),
    })),
  }, 200, { "Cache-Control": "private, no-store" });
}

export async function handleIgnore(request: Request, env: Env, username: string): Promise<Response> {
  const user = await requireUser(request, env);
  await enforceRateLimit(env, user.id, "ignore", 120, 3600);
  const creator = await env.DB.prepare(
    "SELECT id, username, avatar_url FROM users WHERE username_norm = ?1 AND suspended_at IS NULL LIMIT 1",
  ).bind(username.toLocaleLowerCase("en-US")).first<Record<string, unknown>>();
  if (!creator) throw new HttpError(404, "creator_not_found");
  if (String(creator.id) === user.id) throw new HttpError(400, "cannot_ignore_self");
  const value = await readJsonObject(request, 2048);
  if (typeof value.ignored !== "boolean") throw new HttpError(400, "invalid_ignore");
  if (value.ignored) {
    await env.DB.prepare(
      "INSERT OR IGNORE INTO ignored_users(viewer_id, ignored_id, created_at) VALUES (?1, ?2, ?3)",
    ).bind(user.id, creator.id, new Date().toISOString()).run();
  } else {
    await env.DB.prepare(
      "DELETE FROM ignored_users WHERE viewer_id = ?1 AND ignored_id = ?2",
    ).bind(user.id, creator.id).run();
  }
  const count = await env.DB.prepare(
    "SELECT COUNT(*) AS total FROM ignored_users WHERE viewer_id = ?1",
  ).bind(user.id).first<{ total: number }>();
  return jsonResponse({
    ignored: value.ignored,
    ignored_count: integerValue(count?.total),
    creator: {
      username: String(creator.username || ""),
      avatar_url: String(creator.avatar_url || ""),
    },
  });
}

export async function handleCreator(request: Request, env: Env, username: string): Promise<Response> {
  const viewer = await optionalUser(request, env);
  // Metadata is discoverable in Verified mode, including for non-key holders.
  const supporterActive = getAccessPolicy(env).mode==='verified_v1' || hasActiveSupporter(viewer) ? 1 : 0;
  const normalized = username.toLocaleLowerCase("en-US");
  const row = await env.DB.prepare(
    `WITH visible AS MATERIALIZED (
      SELECT a.id, a.title, a.kind, a.download_count, a.favorite_count, a.published_at
        FROM users owner JOIN artworks a ON a.creator_id = owner.id
       WHERE owner.username_norm = ?1 AND a.status = 'published' AND ${AVAILABLE_SQL}
         AND (a.supporter_only = 0 OR ?3 = 1)
         AND NOT EXISTS (SELECT 1 FROM ignored_users WHERE viewer_id = ?2 AND ignored_id = a.creator_id)
    )
    SELECT u.id, u.username, u.bio, u.website_url, u.avatar_url, u.created_at,
      (SELECT COUNT(*) FROM visible) AS artwork_count,
      (SELECT COUNT(*) FROM visible WHERE kind='vinyl') AS vinyl_count,
      (SELECT COALESCE(SUM(download_count), 0) FROM visible) AS downloads,
      (SELECT title FROM visible WHERE download_count > 0
         ORDER BY download_count DESC, favorite_count DESC, published_at DESC, id DESC LIMIT 1) AS top_title,
      (SELECT MAX(download_count) FROM visible) AS top_downloads,
      (SELECT COUNT(*) FROM follows WHERE creator_id = u.id) AS followers,
      EXISTS(SELECT 1 FROM follows WHERE creator_id = u.id AND follower_id = ?2) AS followed,
      EXISTS(SELECT 1 FROM ignored_users WHERE ignored_id = u.id AND viewer_id = ?2) AS ignored
     FROM users u WHERE u.username_norm = ?1 AND u.suspended_at IS NULL LIMIT 1`,
  ).bind(normalized, viewer?.id || "", supporterActive).first<Record<string, unknown>>();
  if (!row) throw new HttpError(404, "creator_not_found");
  return jsonResponse({
    creator: {
      username: String(row.username), bio: String(row.bio || ""), website_url: String(row.website_url || ""),
      avatar_url: String(row.avatar_url || ""), joined_at: String(row.created_at || ""),
      artwork_count: integerValue(row.artwork_count), downloads: integerValue(row.downloads),
      vinyl_count: integerValue(row.vinyl_count), top_title: String(row.top_title || ""),
      top_downloads: integerValue(row.top_downloads),
      followers: integerValue(row.followers), followed: Boolean(row.followed), ignored: Boolean(row.ignored),
      is_me: viewer?.id === String(row.id),
    },
  });
}

export async function handleReport(request: Request, env: Env, id: string): Promise<Response> {
  const user = await requireUser(request, env);
  await visibleArtwork(env, id, user,false,request);
  await enforceRateLimit(env, user.id, "report", 10, 86400);
  const value = await readJsonObject(request, 8192);
  const reason = plainText(value.reason, "reason", 40, true);
  if (!["copyright", "misleading", "abuse", "unsafe", "duplicate", "other"].includes(reason)) throw new HttpError(400, "invalid_reason");
  const details = plainText(value.details, "details", 800, false);
  const reportId = crypto.randomUUID();
  try {
    await env.DB.prepare(
      "INSERT INTO reports(id, reporter_id, artwork_id, reason, details, created_at) VALUES (?1, ?2, ?3, ?4, ?5, ?6)",
    ).bind(reportId, user.id, id, reason, details, new Date().toISOString()).run();
  } catch {
    throw new HttpError(409, "already_reported");
  }
  await env.DB.prepare("UPDATE artworks SET report_count = report_count + 1 WHERE id = ?1").bind(id).run();
  return jsonResponse({ report_id: reportId, status: "open" }, 201);
}

export async function handleRemoveArtwork(request: Request, env: Env, id: string): Promise<Response> {
  const user = await requireUser(request, env);
  const now = new Date().toISOString();
  const eventId = crypto.randomUUID();
  // Commit the removal decision and status together, so an admin removal cannot be relabeled.
  const results = await env.DB.batch([
    env.DB.prepare(
      `INSERT INTO moderation_events(id, artwork_id, actor, action, note, created_at)
       SELECT ?1, ?2, ?3, 'owner_removed', '', ?4
        WHERE EXISTS(SELECT 1 FROM artworks WHERE id = ?2 AND creator_id = ?5 AND status <> 'removed')
       RETURNING id`,
    ).bind(eventId, id, user.username, now, user.id),
    env.DB.prepare(
      `UPDATE artworks SET status = 'removed', featured = 0, featured_pin = 0, updated_at = ?3
        WHERE id = ?1 AND creator_id = ?2
          AND EXISTS(SELECT 1 FROM moderation_events WHERE id = ?4)`,
    ).bind(id, user.id, now, eventId),
    env.DB.prepare(
      `UPDATE artwork_revisions SET status = 'removed' WHERE artwork_id = ?1
        AND EXISTS(SELECT 1 FROM moderation_events WHERE id = ?2)`,
    ).bind(id, eventId),
    env.DB.prepare(
      `DELETE FROM artwork_search WHERE artwork_id = ?1
        AND EXISTS(SELECT 1 FROM moderation_events WHERE id = ?2)`,
    ).bind(id, eventId),
  ]);
  if (results[0]?.results.length !== 1) throw new HttpError(404, "artwork_not_found");
  return jsonResponse({ removed: true });
}
