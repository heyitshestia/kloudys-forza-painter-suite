# KFPS FH6 RTTI Relay Worker

This isolated Cloudflare Worker accepts privacy-safe FH6 locator profiles from enrolled calibrator helpers and serves the canonical `RTTI.dat` registry to KFPS clients.

It does not share a database, secret, route, or runtime dependency with supporter activation or the Community Library.

Anyone can contribute to the exact-build community channel from the in-app
wizard. This channel uses separate expiring rows, not helper identities or
registry writes. Apply migrations through 0006, then deploy the Worker before
switching on the new desktop client. Review public route rate limits before deployment. See
[Build coordination](BUILD_PROTOCOL.md) for the trust and rollout boundaries.

## Trusted publisher security model

- The normal helper package contains a random, expiring, reusable auto-enrollment campaign code with a fixed device limit.
- Every new Windows installation silently registers as its own named helper and receives a unique random device credential once.
- The calibrator protects that credential with Windows DPAPI.
- The administrator can revoke or rename each registered PC independently. Revoking or rotating the campaign stops its file from registering additional PCs without disabling devices that are already enrolled.
- A named, expiring, single-use enrollment remains available for targeted recovery and device resets.
- Only complete, high-confidence six-step profiles are accepted.
- The Worker recomputes the profile ID, strips unrecognized fields, rate-limits writes, and records accepted and rejected submissions.
- Revoking a helper blocks future submissions immediately. Resetting enrollment invalidates the old device credential.
- Public clients can read the normalized `RTTI.dat` registry and exact-build
  publication/lease status. See [Build coordination](BUILD_PROTOCOL.md) for
  cache semantics, community contributions and enrolled-helper leases.
- New normalized registry content is placed in a durable D1 outbox and dispatches
  the GitHub fallback-sync workflow. Exact duplicate profiles do not dispatch,
  and a backlog of profile updates is coalesced into one full-registry sync.
- GitHub delivery failures never reject an otherwise valid RTTI profile. They
  remain visible through the authenticated `/v1/admin/github-sync` endpoint and
  are retried on a later publication; GitHub also performs one daily safety sync.

The reusable campaign code is an invitation embedded in the portable helper folder, not an administrator credential. Anyone who obtains that folder can claim one of its remaining device slots until the campaign expires, is revoked, or its code is rotated. Keep the campaign bounded and send the folder only to intended helpers.

## Local checks

For an offline check without npm dependencies, sockets or a Worker runtime,
run `node --experimental-strip-types --experimental-sqlite test/builds.offline.mjs`
from this directory (Node 22.12). It exercises the Worker fetch handler and
migrations with SQLite, denies outbound fetches, and uses the process temp
directory for one database reopen test. This is not a D1 runtime test.

```powershell
npm ci
npm run migrate:local
npm test
npm run typecheck
npm run dev
```

## Production deployment

The D1 database is `kfps-fh6-rtti`. Set a unique `ADMIN_HMAC_SECRET` of at least 32 characters. Apply all remote migrations before deploying the Worker. Only bootstrap the checked-in `RTTI.dat` on an empty installation. Create and rotate bounded auto-enrollment campaigns from the Operations Console rather than placing the administrator secret in a helper package.

Immediate GitHub dispatch for trusted submissions is optional. Only when enabling
it, configure `GITHUB_RTTI_SYNC_TOKEN` with a fine-grained token restricted to
`heyitshestia/kloudys-forza-painter-suite` with only `Contents: read and write`.
Community results never enqueue a GitHub update.

Deployment order:

```powershell
npx wrangler d1 migrations apply kfps-fh6-rtti --remote
npx wrangler deploy
```

The GitHub credential is used only to create the
`fh6-rtti-registry-updated` repository dispatch event. GitHub performs the
validated `RTTI.dat` commit with its own short-lived workflow token.

Do not reuse the supporter activation or Community Library secrets.
