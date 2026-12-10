# Colour-boundary pen study | 2026-12-09

**Historical nib experiment, not the interactive tracer or a Genesis baseline.**
See [the interactive tracer and exact-budget Genesis report](TRACER.md) for the
current study.

**Decision: keep this opt-in.** Variable width produced the intended pen contact,
but spending one native ellipse per dab was not competitive with the rectangle
baseline. At equal primitive counts it lost on whole-image error in all nine
held-out comparisons. This is a result about these policies, not evidence that
all variable-width strokes or the shipping generator perform this way.

## Reproduce

From the repository root with Python, NumPy and Pillow installed, use new
output directories outside the checkout:

```powershell
python -B tools/generator_research/benchmark.py test "$env:TEMP/kfps-pen-tests-01"
python -B tools/generator_research/benchmark.py all "$env:TEMP/kfps-pen-study-01"
```

Use a fresh directory after interruption rather than resuming partial rows. Modes `dev`
and `holdout` run just those partitions. The benchmark uses the checkout's
console Python 3.12.10, NumPy 1.26.4 and Pillow 12.3.0. No install step, RNG,
external generator, live game, saved profile, server or Studio entry point.

A successful study writes the following in the specified output directory:

| Path | Evidence |
|---|---|
| `summary.json` | Written last: input and study code hashes, versions, actual counts, per-row metrics, artifact hashes |
| `timings.json` | Per-row generation, serialization, rendering and verification wall time; not hashed for repeatability |
| `contact/` | Two scripted drags, per-dab centre/radius, native container, intended and reopened native images, wrong-side ink |
| `<case>/comparison.png` | Rows: increasing budgets. Columns: reference, rectangles, fixed, variable; no auto-fit |
| `<case>/<budget>-<mode>/` | Generated geometry JSON, compressed C_group, stroke log, intent PNG, native PNG |

## Experiment

`pen.py:replay` accepts a pen-down followed by drag events `(x, y, pressure)`.
The starting pixel selects a 32-colour median-cut swatch. Every intervening
pixel is sampled, not just drag endpoints. The first different swatch or zero
pressure lifts the pen; drawing the next colour takes a new pen-down.
Eight-neighbour erosion bounds the radius by same-swatch clearance, including
the canvas border. At full pressure diameters range from 1 to 19 study pixels.
This is a discrete swatch boundary, not semantic object recognition.

The contact plate sends two sparse, opposing pressure ramps across a sloping
red/blue boundary. Both stop on their own side (x=59 and x=60 at y=24). The
ideal had **zero** wrong-side ink. On the strict native render, 3 of 6,144
pixels had wrong-side contribution above 8/255, none above 127/255; peak
116/255. All 22 dabs and the witness rectangle counted. The ideal contact rule
does not guarantee bleed-free native meshes and resampling.

| Method | Allocation at the same upper bound |
|---|---|
| Rectangles | Deterministic greedy binary partition, each split chosen by RGB squared-error reduction; one mean-colour native rectangle per leaf |
| Fixed pen | 75% rectangle leaves, then residual strokes with a 5-pixel nib; stop when the nib no longer fits |
| Variable pen | Same rectangle allocation and ray proposals, pressure/clearance-limited dabs; prioritise correctable residuals with more room |

This is a CPU baseline, **not** a rerun of Genesis/GPU. Fixed versus variable
compares complete nib policies (including seed eligibility/weight), not radius
alone. Automatic drags use full pressure; their width variation comes from
source boundaries. The contact fixture separately exercises changing pressure.
Only positive local error reductions are accepted. Each recorded drag replays
from its events, truncated at the number of accepted radii. All three methods
used exactly the requested count in every scored row; no free opaque base layer.

## Native Path

Sources are the tracked artwork files pinned by path and SHA-256 in
`benchmark.py:CASES`. No new art or external implementation was copied.
Composite onto RGB (32,32,32), then Lanczos-resize proportionally to a
384-pixel long edge. The original holdouts are character detail (384x278) and
white line art (384x276). Their showcase PNGs contain visible checkerboards:
the metrics score those too, not just the subject. After inspecting the
reopened images we added the cables application illustration (384x384) as a
supplemental holdout without changing the generation or scoring policy.

Write KFPS geometry JSON (4 units/pixel), reopen with the project normalizer,
export with `tools.cgroup.cgroup_codec`, write the compressed C_group and read
it back. Check layer count, order, native words 101/102, transforms, RGBA and
mask flags. The transparent dimension sentinel is not a drawable. Render
**decoded** layers with `render_typecode_layers_canvas(strict_assets=True)`
on the original world bounds at 2x; downsample, save, reopen and score.
No inferred bounding box, thumbnail, substitute primitive or clipping to the
ideal silhouette. Integer rounding, mesh dimensions and antialiasing can
change the raster even when all native records match. This is the offline
flat codec and project renderer, not in-game rendering or alpha fidelity.

## Measurements

Native RGB RMSE (byte values; lower is better). Each cell is **rectangles /
fixed / variable**. All methods use the identical reference at each budget.

| Source | 64 layers | 256 layers | 1,024 layers |
|---|---:|---:|---:|
| Painted moon (dev) | 22.99 / 23.49 / 23.49 | 19.80 / 20.22 / 20.20 | 17.42 / 17.46 / 17.54 |
| KFPS logo (dev) | 39.53 / 41.83 / 41.81 | 27.46 / 29.22 / 28.84 | 20.51 / 21.41 / **20.05** |
| Character (holdout) | 37.72 / 38.90 / 39.01 | 30.28 / 31.41 / 31.33 | 24.74 / 25.34 / 24.88 |
| White line art (holdout) | 15.97 / 16.09 / 16.14 | 15.28 / 15.25 / 15.35 | 13.48 / 13.34 / 13.91 |
| Cables (supplemental holdout) | 46.55 / 47.55 / 47.51 | 37.45 / 38.79 / 38.45 | 29.97 / 31.21 / 30.39 |

Native edge MAE measures both sides of source neighbour transitions of at
least 24 in any RGB channel. At 1,024 layers, rectangles vs variable: character
24.03 vs 24.27, line art 13.32 vs 13.48, cables 35.01 vs 35.32. Variable
slightly improved line-art edge MAE at 64 and 256 while worsening global error;
fixed improved its global error at 1,024 while degrading edges. The character's
facial details remain blocky, and large patches of the white line work disappear
in both 1,024-layer renders. Do not equate small aggregate differences with
legibility. The separate intent-to-native MAE for variable ranged from 0.23
to 3.55; the table uses native, never the cheaper intent score.

At 1,024 layers the variable character used 256 dabs in 108 strokes; only 4
of those strokes changed radius within the accepted prefix. On the logo the
same budget's win contained **no** within-stroke width changes. That win is
not evidence that tapering caused an improvement. The representation and
allocation are the next issues to investigate, not pressure-curve tuning.
One competing approach is to charge a fitted native oriented segment against
the *next available rectangle split* rather than reserving 25% for dabs.
No integration or further tuning is justified by this run.

## Verification

- Seven tests, lane `gen-contact-tests-05`: one-pixel barrier, pressure/lift,
  fixed width, native orientation/radius/colour/order, two-pen contact,
  deterministic runs, corruption rejection, digest mismatch, flat image,
  counted budgets and refusal to reuse a row directory.
- Final matrices: `gen-contact-matrix-03` and `gen-contact-matrix-04`.
  Each contains 45 rows. All 242 deterministic JSON, C_group and PNG artifacts
  matched by relative path and SHA-256 across the two fresh lanes (timings
  excluded). Summary digest:
  `b17b971d77036bc589df1676530307ec98b7d9a746b17a1a9415376e9ff78b8a`.
- Both matrix runs and the final test run reported exit 0, two observed job
  PIDs and zero sampled foreground matches. The supplied runner used a private
  non-input desktop and kill-on-close job. First final matrix: 0.04-0.28 s
  per evaluated row locally; not a throughput or production latency claim.
- Earlier 36-row matrices `gen-contact-matrix-01/02` are preserved as the
  pre-supplement comparison. No code fitting against the holdouts. No tests
  of full-resolution generation, other Windows versions, Genesis parity, real
  save import, interactive editing, or the game.
