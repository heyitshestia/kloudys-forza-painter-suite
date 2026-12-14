# FH6 Shared Locator Profile Workflow

In **Outputs > Live game**, a live FH6 import or export checks the running
build. On a miss, anyone can select **Calibrate and share**, **Wait**,
**Cancel**, or **Use Game saves**. There is no contributor signup for this
window. Drawing, generating, Garage, startup and offline transfers need no
calibration service.

The standalone publisher below remains a separate, enrolled route for the
trusted registry. The desktop never installs, invokes or takes credentials
from an external helper.

## Purpose

FH6 game updates can move the MSVC RTTI descriptor and vtable used to locate the editable `CLiveryGroup`. KFPS previously kept one calibrated profile directly in `fh6_probe.py`, so every game update required an application commit before users regained the fast locator.

The trusted publisher workflow separates that volatile data from the application release cycle:

1. A trusted helper runs the read-only six-step calibrator.
2. The calibrator accepts a result only when one locator identity persists across all six fixed layer counts.
3. It converts full local evidence into a minimal, module-relative profile.
4. The helper's enrolled calibrator submits that profile to the isolated Cloudflare relay.
5. KFPS checks the build binding and retrieves the exact published profile.
6. A guarded GitHub Action mirrors the relay into the checked-in fallback within five minutes.
7. KFPS verifies the profile against the running game before using it.

No KFPS version bump or release bundle is required for a data-only profile update.

## Trust Model

The standalone calibrator contains no GitHub token, OAuth secret, signing key, administrator
secret, or Cloudflare account credential. The owner creates an expiring
auto-enrollment campaign with a fixed device limit and saves its reusable
`rtti-enrollment.json` in the clean BASE package. A new PC presents that campaign
code once; the relay creates an individual helper identity and returns a unique
credential exactly once. The credential is stored with Windows DPAPI under the
helper's Windows account, outside the portable calibrator folder.

The campaign file is a bounded invitation: anyone who obtains it can consume an
available device slot until it expires, is revoked, or its code is rotated. The
owner sends it only to intended helpers. Every enrolled PC can be renamed,
revoked, or restored independently. Campaign revocation and rotation stop new
registrations but do not silently disable already enrolled PCs. Resetting one
helper invalidates that PC's old credential and issues a targeted one-time file.
Accepted and rejected profile submissions are audited by helper name, while the
public registry contains no helper identity.

Runtime trust has three layers:

- `RTTI.dat` is fetched only over HTTPS from the Cloudflare relay, with raw GitHub as a read-only fallback.
- The parser rejects malformed, oversized, absolute/out-of-module, non-ASCII, or unsupported data.
- `fh6_probe.py` reads the candidate descriptor in the live FH6 module and requires its update code to match before accepting the vtables. Existing group/table/layer validation still runs afterward.

Compromise or corruption therefore falls back rather than bypassing locator validation.

## Privacy Boundary

Full calibration evidence is local-only. It can include:

- process ID;
- executable and package paths;
- randomized module and heap addresses;
- candidate group/table/layer addresses;
- diagnostic samples.

The publisher extracts only:

- main-module size;
- module-relative descriptor offset;
- module-relative vtable offsets;
- bounded RTTI update code;
- base-class count;
- optional game package version;
- calibrator version and aggregate scan evidence.

The output profile contains no username, machine identifier, file path, PID, absolute memory address, artwork, or layer contents.

## GitHub Fallback Synchronization

The calibrator intentionally has no GitHub credential and does not write to the
repository directly. `.github/workflows/sync-fh6-rtti.yml` polls the public relay
every five minutes, validates it with the same parser used by KFPS, preserves
older checked-in fallback profiles, and commits `RTTI.dat` only when normalized
profile content changed. The workflow can also be started manually.

This separation lets selected helpers publish without GitHub access while
keeping raw GitHub and future bundles current. Cloudflare remains the immediate
runtime source, so users do not wait for the GitHub mirror before the new locator
can work.

## Registry Format

`RTTI.dat` is UTF-8 JSON using `kfps_fh6_rtti_registry_v1`:

```json
{
  "format": "kfps_fh6_rtti_registry_v1",
  "updated_utc": "2026-07-15T00:00:00Z",
  "profiles": [
    {
      "game": "fh6",
      "module_size": 187719680,
      "descriptor_offset": 165857600,
      "vtable_offsets": [109116416],
      "update_code": "91173565759607",
      "base_class_count": 4,
      "game_build": "3.382.893.0",
      "created_utc": "2026-07-06T16:17:49Z",
      "calibrator_version": "2.0.0",
      "evidence": {
        "workflow": "six_step_template_calibration",
        "confidence": "high",
        "scan_count": 6,
        "distinct_counts": [3000, 2997, 2994, 2991, 2988, 2985]
      },
      "profile_id": "fh6-..."
    }
  ]
}
```

`profile_id` is recomputed from the identity fields and never trusted from downloaded input. New profiles are inserted first; previous game-build profiles remain available. Exact duplicates are replaced, and the registry is capped at 64 profiles and 128 KiB.

## Publication Gate

The calibrator publishes only when:

- the workflow is exactly `six_step_template_calibration`;
- scans completed at `3000, 2997, 2994, 2991, 2988, 2985` layers;
- one locator identity is stable across all counts;
- confidence is `high` or `very_high`;
- descriptor and vtable offsets are inside the recorded module;
- the sanitized profile passes the same parser used by KFPS.

The Worker validates and recomputes the profile identity, then uses D1 upserts
so concurrent submissions cannot overwrite unrelated profiles. It stores only
the normalized privacy-safe profile, never the original calibration evidence.

## Runtime Refresh

The desktop Outputs page now gates **FH6 online import/export**, before the
existing bridge starts. It identifies the selected running game, not a
Garage model installation. Steam requires a matching Steam install registration,
game version, x64 executable image size and full-file SHA-256. Steam hash reuse
requires unchanged file identity, size, last-write time and Windows change time.
Only cache a fingerprint once the change time is at least two seconds old.
Pending imports also check the JSON contents, not just file timestamps.

For Xbox PC, the running game's executable must be directly under the registered
Microsoft.ForteBaseGame package root. The client checks the Windows registration,
four-part package version and x64 identity without opening the protected
executable file. This is a separate community key, not an executable hash or a
trusted grant. The helper rechecks the registration at each step and requires
the submitted image size to match the observed module. The live transfer still
validates the profile against the game. Missing or conflicting registrations
block calibration; do not change game permissions.

Both keys include the store and six-step schema. No executable bytes, process ID,
local path, save or Studio source are sent. Startup and offline save operations
do not query build status. A new game version requires its own current record,
even when the previous calibration value happens to be identical.

The public [build status contract](../tools/fh6_rtti_relay_worker/BUILD_PROTOCOL.md)
distinguishes a trusted approval from a community candidate. Both require the exact applicable build key, the recomputed profile ID
and a second SHA-256 for the entire normalized profile revision. A different
store may legitimately have the same version/size or even identical profile
bytes: neither proves an approval for the selected executable.

`runtime/fh6-rtti/accepted/` stores the validated profile, exact status and
ETag by full key. A restart can reuse these bytes after fresh status validation.
A matching relay status 304 is accepted only with the validator for the same
saved status representation. On DNS/connectivity loss, a pre-response timeout
or HTTP 502/503/504 from the status endpoint only, the client can use the last
accepted exact record for up to 900 seconds after its last verified online
200/304. Its contents and verification time must match a same-account Windows
DPAPI seal. This is last-known approval, not proof against an intervening
revocation. Rollback to before the verification time, expiry, an invalid seal
or an exact-key mismatch prevents offline use; offline use never refreshes
the clock. No helper credential is involved. TLS, policy/permission errors,
malformed responses and wrong revisions never trigger the exception. Negative
status invalidates the accepted record. Otherwise the UI offers Retry/Cancel.

## In-app wizard

**Calibrate and share** rechecks the build and local access, then requests one temporary
reservation. Only the winner starts the guided checks. Nothing is reserved
while the user reads or declines the invitation. Contributors use a separate
non-modal window, not a console or a second installation.

If Windows denies access to the running game, **Run calibrator as administrator**
is a separate choice. Windows may show a User Account Control (UAC) prompt for
the bundled Python runtime. Declining stops the attempt. The separate window
cannot launch live transfers or write a local results file. It checks the
original game and build again. After successful sharing, close that window;
the normal workspace checks the relay again before offering **Resume transfer**.
If access is still denied, use **Game saves**. Administrator access does not
guarantee that the game allows calibration or subsequent live transfers.

1. In FH6, open a disposable, ungrouped plain-circle template with 3000 layers.
   Do not use the design you want to keep. Select **Scan 3000 layers**.
   The first accepted scan locates the template. The next five checks verify
   the current count on that same template without searching again. This
   match is kept only for this attempt, not saved or uploaded.
2. When a step is accepted, remove three circles from the test template.
   Check the displayed count before clicking the next Scan button. The six
   counts are 3000, 2997, 2994, 2991, 2988 and 2985.
3. An unverified or ambiguous step does not advance. Retry that count without
   deleting more layers. If you switched templates, use **Start over** with
   a fresh 3000-layer template. This discards the previous match. **Close**
   during the checks cancels the pending transfer. An upload already sent
   cannot be recalled.
4. Only a complete, high-confidence result is submitted automatically.
   When the normal window saves a copy, **Open results folder** shows it under
   `runtime/fh6-rtti/calibration-results/<run>/RTTI.dat` when writable.
   No raw evidence files, artwork, application account or local paths are sent.
5. On success, close the wizard, return to the original group in FH6, then
   select **Resume transfer**. The app checks the original request again.
   A user who only waited does not have to change templates or restart KFPS.

For troubleshooting, close the helper first, then use **Report a Problem**
with technical details enabled. Private app logs record the operation, store,
game version, lookup result, step and elapsed time (milliseconds since the
previous phase). An elevated helper returns only a bounded outcome and step
on exit; the parent records the total wait time. No raw calibration samples,
addresses, file paths or credentials are part of these events.

Anonymous results are **not trusted publications**. They are scoped to one
build, pass the profile and evidence checks, and must still pass the normal
local game, editor and layer validation. Only a successful transfer can add
one to the short-lived sealed cache. Identical retries do not republish.
Conflicting results cannot overwrite an accepted result. An enrolled publisher
can supersede a community candidate. The service cannot independently attest
a contributor's PC, so malformed data and failed checks must never grant access.

Access denial on an XboxGames or Steam library executable is an installation
access failure, not a registry outage. No hash, storefront identity or
calibration offer is inferred from that location. Use a supported offline
workflow rather than altering game permissions.

**Wait** checks the original pending operation every 30 seconds.
An active reservation enters waiting directly. Approval resumes only that
explicit operation, once, after revalidating the original PID/creation time,
exact build, selected import path and input file identity. Its layer count and
clear-unused option are frozen. **Cancel** or closing the app discards the
pending operation; restart does not replay a transfer.

The approved profile bytes and revision are passed only to that child job.
Its existing registry reader receives exactly one immutable profile, independent
of mutable registry ordering or local recovery variants. Invalid pins fail
closed. Unpinned tools keep their existing registry behavior. When a reservation
ends without publication, the UI returns to the calibration choices.

Unpinned standalone commands retain their existing legacy registry refresh
policy. The desktop no longer refreshes the registry at startup. Network errors
without an eligible exact cache offer Retry or Cancel, never a new calibration.

The low-level locator still validates each candidate and retains its original
fallbacks after an authorized transfer starts. Those paths are not a fallback
for an unsuccessful desktop preflight.

## Trusted Helper Setup

Normal distribution requires no per-PC console action:

1. Keep the prepared `KFPS FH6 RTTI Cloudflare Calibrator BASE` folder clean.
2. In `KFPS Operations Console` -> `FH6 RTTI` -> `Auto Enrollment`, confirm its
   reusable campaign is active and has an available device slot.
3. Copy the complete BASE folder for the helper. Do not include an existing
   `calibration-results` directory.
4. The helper opens the batch file and follows the six fixed layer counts. The
   first run silently registers that PC. No GitHub installation, login, browser
   authorization, token entry, or owner approval is required.
5. Refresh the console and rename the new `Auto helper ...` row if desired.

Use the console to revoke one helper immediately if that PC should stop
publishing. Revoke the campaign to stop all new registrations from existing
copies. `Rotate and Save` invalidates the old campaign file and writes a
replacement into BASE. Already registered PCs remain controlled by their own
rows.

`One-Time Enrollment` is the targeted fallback. Use it when recovering a known
helper after a Windows reset or lost DPAPI state. It expires after seven days,
works once, and invalidates the helper's previous credential when issued through
`Reset Enrollment`.

The maintained source, launcher, build script, and operator guide live in `tools/fh6_rtti_calibrator`. Its `fh6_rtti_registry.py` must remain byte-identical to the repository-root runtime module; the automated tests enforce this contract.

## Validation

The focused suite is:

```powershell
python KFPS.UI\tests\test_rtti_registry.py
python KFPS.UI\tests\test_rtti_relay_client.py
cd tools\fh6_rtti_relay_worker
npm test
npm run typecheck
```

Coverage includes format bounds, profile sanitization, six-scan enforcement,
DPAPI-backed automatic and one-time enrollment, campaign capacity/race handling,
code rotation, helper revocation/reset behavior, cache preservation,
Cloudflare-to-GitHub fallback, guarded relay-to-GitHub mirroring, refresh
throttling, D1 merge behavior, and live type-code verification with mocked
process memory.
