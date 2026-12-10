# Boundary pen and shipped Genesis | 2026-12-09

[Local tracing tool](tracer.html) | [Benchmark measurements](evidence/2026-12-09-tracer/rows.json) |
[Reproduce the comparison](#portable-replay)

**Decision: opt-in manual tracing only.** A pen point now relocates to a visible
colour boundary. This is not the earlier swatch-limited nib experiment. The
actual production Genesis CLI, not an axis-aligned partition or historical
research build, wins whole-image native RMSE against the snap/width edit on
all 17 exact-budget comparisons. Some manually targeted details improve.
Neither those improvements nor the synthetic guides measure automatic tracing
quality or time saved by a human artist.

## Interactive tool

The HTML opens locally without a service, install or network. Open a local
raster or use the included drawing. Use Freehand with mouse or pressure pen, or
Place points to click anchors, change nib diameter between points, and drag a
draft anchor. Finish/Enter commits; Escape cancels. Middle-drag or Pan moves
the view, the wheel zooms about the pointer, and Fit restores framing.
Undo/redo acts on committed strokes. Download exports KFPS geometry; Save
exports raw/snap positions, widths, tolerances, zoom, override and ink per
centreline. Neither action modifies the source.

- A document-resolution canvas composites the visible reference over its matte
  and visible committed ink in paint order. Only those resulting RGB pixels are
  indexed. Hidden layers, transparent RGB, draft handles and guide overlays do
  not supply snap targets. Reference and Ink can be hidden independently.
- Adjacent pixels with a maximum channel change of at least 24 define a
  horizontal or vertical unit segment. Project the cursor onto the **finite
  segment**, not its midpoint. Search within the configured **CSS pixel**
  radius divided by zoom, clipping candidates to the visible viewport. Use deterministic segment order for ties; retain
  the last segment only within tolerance and within 0.4 CSS px of the closest.
  DPR affects the backing raster, not document coordinates. This is a pixel
  boundary detector, not a semantic contour or a fitted subpixel curve.
- The raw crosshair, tether, snapped ring, segment ID and CSS distance show the
  chosen point. Alt bypasses snapping; Snap can also be disabled. The stroke
  follows the specified centreline between anchors, not an inferred contour.
- Each point contributes a native circular join. Oriented rectangle strips
  bridge consecutive points with interpolated diameters. Up to eight strips
  approximate a taper; strip count is determined **before** the ablations by
  the raw segment length and requested diameter change. There are no native
  spline layers. The session can reconstruct the native export exactly using
  `TraceCore.primitives` and `TraceCore.payload`. The transparent size sentinel
  is uncharged, every visible shape costs one layer, and export stops at 3,000.

## Compared programs

Baseline: DIRTY `24ed9e5`, shipped `KloudysGalateaGenesis.exe` SHA-256
`40f362aa4fafcef3f9985a064b3bc32accd8ff46ed330dcecb2d2b41f1444f11`,
OpenCL on RTX 4090, seed 11061101. Start from the tracked shaded-art profile;
cap resolution at 384, threads at 2, random samples at 8192, mutated samples
and random refinement at 1024. This measures the production binary at a bounded
research load, **not** unrestricted shipping-profile quality. Each source and
budget got its own serial run and isolated cwd; no early-checkpoint substitution.
The opaque Genesis backing colour costs one centred native rectangle, so
`stopAt = paid budget - 1`. Seed, exact INI/input/output hashes, binary identity,
actual counts, command arguments, timing, memory and guard readings are retained.

For each exact baseline, keep all but its final K primitives, then replace K
with the same scripted operator strokes: free/fixed, free/variable, snap/fixed,
snap/variable. K is 42 (lettering), 15 (character), 23 (cables) or 44 (stripe).
Identical raw anchors, ink, order, zoom, tolerance, strip counts, background,
source and budget across the four edits. The fixed diameter is each gesture's
mean. Snapping replays each stroke against the same visible reference with
previous ink hidden, isolating width from target selection. The unedited
Genesis baseline receives **no** operator guides. This tests where a fixed
manual edit spends layers; it is not an optimally selected replacement strategy.

All five programs use the same fixed bounds, offline C_group encoder, reopened
binary decoder, strict native shape resources and 2x rasterizer followed by
Lanczos downsampling. Fractional Genesis dimensions survive conversion; no
auto-fit, silhouette clipping, hidden shape deletion or integer normalizer is
substituted for the raw native codec. Each row verifies transforms, word, RGBA,
order, paid count and pre-/post-binary pixel differences. All 85 rows: **zero
changed pixels** at 2x. That is transport fidelity, not source fidelity.

## Inputs and fidelity

- **Development:** ARC lettering on an arched baseline; smooth independently
  rasterized C and R bowl, sparse offset gestures. The earlier faceted C was
  discarded as a curve control. The synthetic gestures use privileged source
  information; they are not user study data.
- **Real holdouts:** character hair, overlapping metallic pins, and the cables
  illustration's heart pin and cable over hair. Reference polylines were
  annotated on the source, independently of rendered variants. They are
  approximate, not segmentation ground truth. These assets were not used to
  fit the tracer; they were previously seen in the older nib study. The
  character showcase contains a baked checkerboard. Transparency is composited.
- **Automotive holdout:** four-colour decorative coachline on a shaded panel:
  three sweeping parallel bands (nominal diameters 1.3, 2.1, 1.4 px) and a
  2.6 px overcross with a dark keyline. Width varies along each curve. A panel
  break and the crossing hide underlying paint. A separately painted 6x
  ownership raster identifies visible source intervals. The scripted manual
  guides cover only selected sections; **all four lines** are scored.

The full-frame/crop metrics are byte-RGB RMSE, MAE, and MAE on both sides of
source transitions >=24. Crop coordinates are fixed in the numeric manifest.
For held-out line metrics, station one sample per pixel of source arclength.
Bilinearly sample eleven positions along the normal, from -5 to +5 px. Exclude
occluded synthetic stations and reference centre-to-flank RGB contrast norm
below 32. The source defines the mask once; no output can move or drop a station.

A hit retains at least half the signed source contrast relative to the render's
own flanks, and centre RGB distance is at most max(24, 0.65 times source contrast).
Report hits/eligible stations, longest consecutive hit and miss, centre-connected
width MAE and cross-section RGB MAE **per line**. Runs break at ineligible
stations; an intentional occlusion is not a missed segment. Width is a sampled
11-bin estimate, not exact vector width. Identical-reference and blank controls
run on every case. Separate tests distinguish a broken line, over-wide ink and an
intentional gap. Fragments and width errors are not hidden by global averages.

## Findings

Three common exact budgets: 64, 128, 192. Additional real holdouts reached 256
and 1,024; pinstripe reached 256. At requested 1,024 the stripe stopped at 470
paid layers. Those files were preserved and **not scored**. No padding.

At **192 paid primitives**, automotive holdout (1,547 eligible visible stations):

| Program | Whole RMSE | Line hits | Longest miss, px | Width MAE, px | Cross-section RGB MAE |
|---|---:|---:|---:|---:|---:|
| Genesis | 8.76 | 1,411 (91.21%) | 9 | 0.52 | 11.71 |
| Free, fixed | 12.76 | 1,270 (82.09%) | 48 | 0.81 | 16.89 |
| Free, varying | 12.95 | 1,270 (82.09%) | 48 | 0.80 | 17.18 |
| Snap, fixed | 12.97 | 1,273 (82.29%) | 48 | 0.82 | 17.18 |
| Snap, varying | 12.82 | 1,281 (82.81%) | 32 | 0.79 | 17.01 |

At 256, snapping and varying width together reduced the longest miss from 47 px
(free/fixed) to 21 px, still worse than Genesis at 9 px. The crossing crop
shows a thicker band of ink than the source. Snapping a centreline to an edge
can move a stroke *away* from a thin stripe's centre.

At 192, character line hits rose from 5.79% (Genesis) to 19.01% (snap/width);
whole RMSE worsened from 25.38 to 26.27. On cables, hits rose 48.95% to 53.15%
and the longest miss fell 29 to 12 px; whole RMSE worsened 30.75 to 31.77.
On the curved-letter control, whole RMSE worsened 6.30 to 22.06. A guide that
helps a selected feature is not necessarily a better whole-image program. No
further threshold tuning against these holdouts; a competing experiment would
compare explicit paired-edge centre estimation against manual edge placement.

## Resources and verification

Genesis: 18 serial runs, 53.33 s total measured generation, 1.81-7.02 s/run;
155-165 MiB observed peak working set. Scoring process peaked at 66.85 MiB;
Node replay at 46.83 MiB. The dense 2048-square interaction probe used 16 MiB
of RGBA and 4 MiB of index; query p95 was 0.014 ms at 1x/7 CSS px and 2.46 ms
at 0.125x/24 CSS px. This is core lookup time, not browser frame time or
total decoder/GPU memory. Browser JS heap samples are separately recorded.

Actual Playwright chrome-headless-shell 156.0.8078.4: 1280x800 DPR 1 and
390x844 DPR 2, offline contexts and local file loading. Verified visible vs
occluded boundaries, tolerance, Alt, pan/zoom, undo/redo, pen-pressure events
and downloads. Both exports reopened with 13 native layers and transparent
artwork. No page errors, external requests or sampled foreground matches.
No standard Chrome, game, Studio, profile, or save workflow was used.

Two independent **offline** replays of the same captured production outputs
matched all 375 deterministic score artifacts by relative path/SHA-256.
Summary: `73e992535ee7941f2d0bcaf1c44e118a98ddcf33708c25686ccb5c4eead059a4`.
This is not a claim of deterministic GPU output across devices. The receipt
checker independently matched all 18 recipe inputs, INIs and original programs
and rejected a one-byte settings change. No physical stylus/user study, native
game rendering, transparent-art quality comparison or shipping-default change.

## Portable replay

From this directory, the following are argument templates for an isolated CLI
environment. DATA, RECIPE, EDITS and SCORES denote distinct paths outside the
checkout, initially absent. Python needs NumPy, Pillow and psutil (measured with
the checkout's Python 3.12.10 / NumPy 1.26.4 / Pillow 12.3.0). Node uses built-ins.
The frontend, fixture preparation, tests, recipe generation and offline scoring
have no dependency on a particular checkout or temporary runner path. Run browser
validation with an isolated profile and a headless browser.

```text
python -B trace_data.py DATA
python -B genesis_capture.py DATA RECIPE --recipe-only
node test-tracer.cjs
python -B test-fidelity.py
node replay-traces.cjs DATA EDITS
python -B trace_score.py DATA CAPTURE EDITS SCORES
```

CAPTURE is either the output of the guarded capture stage, or an exact frozen
receipt. The portable recipe writes every input, INI, working directory and
argv to `RECIPE/commands.json`, launching nothing. To bind matching original
outputs from an approved isolated capture to this recipe, use
`python -B genesis_capture.py DATA RECIPE --verify-frozen evidence/2026-12-09-tracer/rows.json`.
This checks original program bytes, settings and input for **every** row before
creating `RECIPE/capture.json`. Use RECIPE as CAPTURE for scoring. Do not mix
in outputs from another binary, seed, budget or source. Frozen receipts retain
the original capture timings; they are not fresh measurements.

Only the compact numeric report belongs in source. All 85 rows include crop/line
metrics and output hashes. The self-contained preview gallery and its run artifacts
live under ignored local QA storage, not in this tools directory. The gallery
shows full frames and all declared crops at the largest *matched* budget per case.
The scoring command regenerates full-resolution crops and native programs at
every exact budget; the gallery can also be regenerated from the archived runs.
