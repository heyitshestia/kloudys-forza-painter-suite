# Build coordination (relay protocol 1)

This coordinates exact-build checks for the enrolled registry and an isolated
community candidate table. A proposed profile ID is never proof of approval.

## Status and cache

`GET /v1/builds/status` is public. For executable identity, supply these seven query parameters exactly
once. Use the same seven-field object in lease and attested submit bodies:

| Field | Exact wire value |
|---|---|
| `game` | `fh6` |
| `storefront` | `steam` or `xbox` (Microsoft/Xbox distribution); no default |
| `game_build` | Four decimal uint16 components, e.g. `3.398.92.0`; no leading zeros except `0` |
| `module_size` | Integer bytes, 1048576 through 1073741824 inclusive; decimal in URL |
| `arch` | `x64` |
| `calibration_schema` | `six_step_template_calibration_v1` |
| `exe_sha256` | Lowercase 64-hex SHA-256 of the entire selected executable file, not a path, header or memory hash |

For Xbox PC package status and **community routes only**, replace both
`module_size` and `exe_sha256` with the single `package_full_name` field:
`Microsoft.ForteBaseGame_<game_build>_x64__8wekyb3d8bbwe`. Only the exact
six-field form with `storefront=xbox` is accepted. Its canonical JSON is
the reservation, lookup and cache identity. It never authorizes an enrolled
publisher, aliases a Steam record or overwrites a legacy executable record.
Module size remains mandatory in the normalized six-step profile; it is
checked by the client against the observed game, not inferred from a version.
The relay does not attest package installation or replace local validation.

Never infer equality of executables, stores or schemas from a version/size
match. Missing build identity means no exact lookup, approval or acquisition.

Every status 200 has `{protocol:1, build, state}` with the full identity:

| State | Extra fields | Client action |
|---|---|---|
| `approved` | `profile_id`, `profile_sha256` | Explicit binding to a currently published revision. In the validated `/v1/RTTI.dat`, require a unique matching ID, matching game/version/size, and the exact revision digest. |
| `community` | `profile_id`, `profile_sha256`, `profile` | One untrusted candidate for this exact key. Require normalized bytes, digest, full six-step evidence and ordinary live validation. Never merge into the registry. |
| `ambiguous` | none | No unique binding; do not select a profile. The database enforces one binding per key. |
| `in_progress` | `expires_at` | Another operation holds this build; wait and recheck. |
| `unknown` | optional `trial` for opted-in clients | No published match or active lease. This is not a grant. |

Only approved status responses have an ETag. To establish **current approval**,
revalidate the exact tuple with `If-None-Match`; a status 304 applies only to
that tuple's saved approved response. A registry 304 is not a status 304.
Do not treat a transport error, unsupported route, malformed response, wrong
tuple or inconsistent registry as approval. The two reads can race a publication;
revalidate them on disagreement and do not resolve it by picking the newest entry.
A status check reserves nothing.

`profile_sha256` is distinct from `exe_sha256`. It hashes the entire normalized
registry profile object **including its profile_id**, as UTF-8 compact JSON
with recursively sorted object keys, original array order, unescaped Unicode
and no trailing newline. For these normalized integer/string fields the Python
encoding is `json.dumps(profile, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")`.
Use the wire profile, without filling, discarding or transforming fields.
Different stores may independently bind the same ID and digest. A unique
version/size in the registry (or matching the digest alone) is never proof.

### Live transfer when the version cannot be established

`GET /v1/builds/latest?storefront=steam` (or `xbox`) is a read-only suggestion,
not an exact status. Deploy the Worker before the desktop client. No migration
is needed beyond 0006. Earlier clients continue to use `/v1/builds/status`.

The client must still recognize the selected FH6 process and its storefront.
No version, executable path, user data or guessed build key is sent. The
response is `{protocol:1,state:"trial",trial:{build,profile,profile_id,profile_sha256}}`
or a bare `unknown` or `ambiguous` state with protocol 1. Rank current bindings
and unexpired community results by numeric build version within that store,
preferring enrolled results at equal versions. This includes Xbox package and
Xbox executable records as suggestions only. Do not mix their exact keys.
Do not use unbound legacy profiles, expired entries or disputed revisions.

Validate the source tuple, digest and six-step evidence. Mark it source-only
for one job, recheck the selected process and input, and let the normal live
validator try that candidate first. An actual miss can use the existing local
recovery pass. A locally derived result must independently pass exact
revalidation before use; a refusal is terminal. Do not create a build approval,
stale marker, lease, upload or outage receipt for an unknown build. A service
error, bad reply or ambiguous source is not a local compatibility miss.

### Checking a previous calibration locally (migration 0006)

For live transfers only, clients may send `X-KFPS-Local-Trial: 1` on status.
Exact records and active reservations take precedence. Only an otherwise
unknown build can receive `trial: {build, profile, profile_id, profile_sha256}`.
Older clients still receive the original status without this field.

Select the newest strictly older published revision for the same game,
storefront, identity kind (package or executable), architecture and schema.
Compare version components numerically. At equal versions prefer enrolled
bindings to unexpired community results. Conflicting revisions at equal
priority return `ambiguous`, not a guess. No candidate at all leaves the
first-time calibration invitation available.

Verify the source identity, digest and full six-step evidence before testing
the candidate read-only against the unchanged running game. A match is for
this transfer only. Keep the original revision separate; do not publish,
renew, create an offline receipt, or skip ordinary transfer validation.
Two conclusive mismatches on the same build mark the source digest locally
for this target and offer calibration. Incomplete or denied reads, changed
requests, connection errors and cancellations are not mismatches.

Recheck on acceptance. Only then may a community `acquire` include the
optional `stale_profile_sha256` of the failed revision. The relay checks it
against the offered source and records it on the **new** build's owned slot.
It stays with a submitted result; releasing or expiring the slot removes its
effect. This is advisory, never a global revocation or proof of failure on
another PC. A declined invitation sends no write. Neither the local note nor
the shared flag can substitute for a fresh local check.

### Last-known use during an outage

The client may use a **last-known accepted profile** only if the public
`GET /v1/builds/status` encounters a DNS or connectivity failure or timeout
before a response arrives, or returns HTTP 502, 503 or 504. This is not
current approval: the client cannot detect a withdrawal while disconnected.
Disabled updates and registry download failures do not qualify.

- Use only an integrity-protected local acceptance record from a successful
  online check: the complete seven-field key, profile ID, revision digest,
  validated profile, and time of confirmation. Verify the record digest against
  its same-Windows-account DPAPI seal; no enrollment secret is involved. Recheck
  the selected build, stored profile ID and revision digest. Registry bytes, a
  matching version/size, or an earlier submission receipt are insufficient.
- The maximum age is **900 seconds** from the last verified `approved` status
  200 or matching status 304, in either case with exact profile validation.
  Offline use, failed requests, retries and restarts never refresh that time.
  Reject missing, expired, future-dated or unverifiable records.
- TLS or certificate failures, HTTP 4xx (including 429), other HTTP errors,
  malformed or truncated replies, identity/revision mismatches and negative
  status states do not qualify. A definitive non-transient error invalidates
  the affected prior acceptance; a later outage cannot revive it.
- Identify offline use as **last-known**. On reconnect, revalidate against the
  status endpoint. Last-known data never acquires, renews or releases a lease
  and never authorizes a submission or publication.

## Helper operations

POST JSON to `/v1/builds/acquire`, `/v1/builds/renew` or `/v1/builds/release`.
Use the existing enrolled helper's `Authorization: Bearer <credential>`.
Body: `{protocol:1, device_id, build, request_id}`. Use a random UUID per
operation, reusing it for retries only. Renew and release also require
`lease_id` from acquire. Do not send owner, clock, TTL, priority or profile data.

Acquire/renew: 200 `{protocol:1,build,state:"leased",lease_id,expires_at}`.
Acquire instead returns 200 with `state:"already_published", profile_id, profile_sha256`
when the exact key is bound, or `state:"waiting", expires_at` when occupied;
both include `protocol` and `build`, and neither contains a lease token.
Use the same cache/registry checks for already-published metadata. Waiting
does not reserve a place: recheck after expiry, or earlier for publication.
Release: 200 `{protocol:1,build,state:"released"}`. Times are Unix seconds from
the database clock. TTL is 300 seconds; renewal cannot go beyond 1800 seconds
from the original grant. Expiry is exclusive. No forced takeover, even by
another invocation using the same credential. A late operation never revives a
lease. Recheck status after conflicts. IDs for operations that changed lease
state are remembered for 24 hours; a retry cannot extend a deadline or affect a successor. A
superseded grant/renewal may return 409 rather than replay obsolete authority.
At most 20 successful new acquire/renew operations per helper per rolling
minute; replays do not count and release is never throttled.

400 = malformed input, 401 = invalid credential/device, 403 = revoked,
409 = conflict (including publication, holder/token, expiry or request-ID
reuse), 429 = throttled. Other errors are inconclusive; retry a lost response
with the **same** request ID, not a new acquire.

## Publication handoff

Send `{protocol:1,device_id,profile,lease_id,build}` with the existing helper
bearer to `POST /v1/submit`. Both build and lease are mandatory for a binding.
The helper attests storefront, architecture, schema and executable digest.
The relay does not receive executable bytes or independently measure them.
It validates the schema's existing complete six-step evidence and normalized
game/version/size, and checks that this active credential holds this exact key.
Publication, accepted submission ID, build-to-revision binding, lease
completion and normal sync outbox commit together. Retrying the identical
normalized profile, key, credential and token within 24 hours acknowledges the
original submission without republishing. A receipt is not a current approval.

Pre-migration profiles, signed admin registry imports and legacy helper submits
create **no binding**. A legacy submit omits both build and lease. It cannot
override a bound revision or submit during a possibly matching active lease
(same displayed version/size). Two properly keyed submits do not contend on
these weak fields. The legacy registry only carries one revision per profile ID:
if another key needs a different revision of an already bound ID, return 409
rather than changing the first key's approval. Authorized admin replacement
or registry eviction invalidates affected bindings. Reimporting old bytes
does not restore them; a new attested publication is required.
A leased submit returns 409 without consuming its grant if the proposed row
would not be visible in the bounded public registry at commit.

## Public desktop contributions (migration 0005)

The desktop asks for consent **before** reserving. A new random 256-bit
hex token belongs to this attempt only; D1 stores a SHA-256 digest while the
reservation is active. It is not a permanent helper credential. The public
requests never use helper codes, device IDs, enrollment files or bearer tokens.
POST to `/v1/builds/community/<action>` with `{protocol:1, build, token}`:

- `acquire`: one atomic insert per build unless it already has a trusted result,
  community result or live reservation. Returns `leased`, `waiting` or
  `already_published`. Retrying while holding the slot does not extend it.
- `renew`: the same owner may renew a live slot for 300 seconds, bounded by
  1800 seconds from acquisition. A dead, expired or replaced slot cannot renew.
- `release`: idempotent best-effort cancellation. Cannot delete a result or
  another user's slot. Returns `released`.
- `submit`: include `profile`. The server recomputes its canonical identity,
  requires exact version, size, complete evidence and normalized fields, then
  atomically replaces the live owner's slot with a candidate. Returns `shared`.
  Replays and parallel identical results return `duplicate` without changing
  stored bytes, expiry or publication state. Matching ignores scan time and
  ancillary metadata, not build, locator identity or base class count.
  A different result or expired grant returns 409. No overwrite.

Each public write action has a separate edge limit of 12 requests per 60 seconds
per hashed connecting address per Cloudflare location. These are approximate
limits, not authentication. A throttled action returns 429 with Retry-After.
Acquisition cannot exhaust the release or renewal budget. No connecting address
is written to D1. The status route does not consume write capacity.

Every success echoes the protocol, full build and state. No owner token
is returned. Unknown data is rejected (400); capacity is bounded to 32 live
slots and 512 total rows (429). Community results expire after 180 days.
Trusted publication supersedes and removes the community row. No public
contribution writes to helpers, trusted profiles, submissions or the GitHub
outbox. A community result becomes outage-cache eligible only after a normal
local transfer completes successfully.

Apply migrations through 0006 before deploying this Worker, and deploy the Worker before
the desktop. The old service lacks the versioned status route. Check the
public ingress rate limits first: the capacity bounds are not proof of
authenticity or per-user throttling. The service validates structure and cannot
attest a contributor's game state. Test with disposable local data, never by
sending fixtures to production.
