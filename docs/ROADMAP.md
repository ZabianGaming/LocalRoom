# Development milestones

The supplied document describes a multi-release product. This first implementation addresses a bounded portion of Phases 0–2 plus minimal export and recent-file persistence. The full Phase 0 and Phase 1 acceptance gates are still open.

## Cycle 1 — runnable foundation (this build)

- [x] Native offline application shell and module boundaries
- [x] LibRaw integration, raster decoding, orientation handling
- [x] Float32 CPU reference pipeline and basic tone/color controls
- [x] Histogram, before/after toggle, preview zoom/pan
- [x] Recipe validation, version checks, undo/redo, local persistence
- [x] Separate full-resolution sRGB JPEG/PNG export
- [x] Core regression tests and Qt interaction smoke test
- [x] Decode/edit/export smoke coverage for Canon, Nikon, and Kodak fixtures (color-reference validation remains open)
- [ ] GPU preview and measured slider latency
- [x] Manual RGB monitor ICC assignment and profile-converted/tagged export
- [ ] Validate physical calibrated display/output accuracy, HDR, and wide-gamut internal processing

## Cycle 2 — complete the first editing milestone

Add calibrated RAW white balance, camera test fixtures, native-resolution zoom refinement, GPU preview parity, cancellation, memory limits, and robust RAW error handling. Measure decode latency, peak memory, slider latency, and preview/export differences. Add clarity only after the spatial-processing interface is defined.

Implemented in the second build:

- [x] True 100% viewing with source-pixel scene coordinates and high-DPI scaling
- [x] Quick preview followed by native-resolution refinement after input settles
- [x] Cooperative open/render/export cancellation and safe asynchronous closing
- [x] Strip processing with exact v1 CPU pixel parity and bounded intermediate arrays
- [x] Conservative configurable per-operation memory admission checks
- [x] Export stage progress and decode/render status timings
- [x] Repeatable offline CPU benchmark and additional RAW fixtures
- [ ] Hard process-wide memory budget, viewport tiles, cancellable native decoders
- [x] Manual per-monitor ICC transforms, saved profile snapshots, sRGB/P3/custom RGB output
- [ ] Calibrated RAW white balance and measured monitor color accuracy
- [ ] GPU preview parity and end-to-end slider latency target

Measured Nikon 4284 × 2844 baseline: decode 507 ms, fit-preview median 200 ms / p95 205 ms, full-resolution render 1,921 ms, peak benchmark process working set 278 MiB. Rendering does not meet the 16–33 ms target yet. Measurements exclude UI upload/histogram and do not establish interactive performance across hardware.

Acceptance: representative camera RAWs open/orient correctly; basic edits survive restart; output has verified ICC behavior; GPU output matches reference within a documented tolerance. Do not claim Phase 0 completion until these gates pass.

Third build: Color settings now assign a profile to each Qt-identified monitor, refresh previews on screen changes, and select an independent output profile/intent. ICC transform and persistence tests pass. The CPU engine remains v1 and internally sRGB; output conversion is currently 8-bit. Actual calibrated monitor validation is still open, so this does not complete the color-accuracy acceptance gate.

Next implementation priority: GPU preview with measured parity against the CPU reference, followed by RAW-stage white balance and wider/high-bit-depth color processing. Do not defer the remaining rendering gates by expanding into the library yet.

User-requested interaction update (fourth build): compact reference-style controls, generous absolute-position slider dragging, default panel wheel scrolling with a saved preference, functional menu bar, expanded/versioned tone endpoints, continuous live previews, and display-scale smoothing are implemented and covered by 31 tests. GPU preview and the remaining color-accuracy gates are still open.

Fifth build: slider tracks highlight their offset from zero; Light/White balance/Color groups collapse independently and restore saved local visibility; Library/Develop tabs replace header action buttons. Library exposes existing recent files only. The full gallery milestone remains open. Validation: 34 passing tests.

Sixth build (requested UI redesign): dedicated native frontend package, large image canvas, compact editing sidebar, tool rail, collapsible history drawer, thumbnail filmstrip, filename search, and tile-based recent-photo Library. The panel registry and theme are independent of processing code. Validation: 35 passing tests. Full library scale, advanced panels, and GPU rendering are still separate milestones.

## Cycle 3 — safe daily-use editing

Manual panel completion: lens distortion/falloff, red/blue channel alignment,
seven perspective/placement controls, shared Constrain Crop, shadow tint and
primary-color calibration. Undo/redo, per-panel reset, catalog persistence and
export are integrated. No Develop panel is now entirely a placeholder.
Deferred: automatic lens-profile matching, automatic chromatic-aberration
detection, automatic/guided Upright, Spot Removal, Red Eye, graduated/radial masks
and Adjustment Brush. These need profile data, vision or local-edit systems.

Effects is active: three vignette styles, all vignette and grain sliders,
deterministic spatial grain, cropped-image coordinates, preview/export parity,
per-drag history and reset. Lens Corrections, Transform and Calibration remain
scaffolded. Reduced grain previews are approximations; native output is stable.

Detail is active: four sharpening controls and six manual noise-reduction
controls, decimal radius entry, panel reset, history/persistence/export. Finite
filter support is included in tile and viewport margins and preview radius
scales with resolution. Four panels remain scaffolded. AI denoising and GPU
processing remain separate work.

Color Grading is active: Shadows/Midtones/Highlights/Global hue, saturation and
luminance, Blending, Balance, panel reset, persistence, per-drag history and
shared preview/export processing. Five panels remain scaffolded. Grading wheels
remain a future UI option; the current implementation uses the prepared sliders.

HSL/Color is now functional: 24 selective color adjustments, single-mode or All
layout, colored tracks, per-drag history, mixer reset, persistence and export.
CPU processing uses smoothly overlapping circular hue bands and preserves
neutral colors. The six remaining scaffolded panels are still placeholders.

Tone Curve is implemented below the Develop slider groups: histogram-backed
point editor, combined RGB and individual channels, contrast presets, smooth
bounded interpolation, live previews, history, persistence and export parity.

Implemented crop/rotate/straighten in the QML frontend: crop handles and thirds
grid, aspect presets, quarter turns, flips, angle and horizon-line straightening,
Apply/Cancel, persistent geometry recipes, undo/redo and matching exports.
Geometry preparation runs in the worker and is cached across tonal adjustments.
Straightening trims empty corners; the other daily-use milestones below remain open.

User-requested QML migration: the default launcher now opens a QML/Qt Quick
frontend with Library/Develop, navigator/history, filmstrip, histogram, saved
collapsible panels, generous sliders, live values, and native-preview refinement.
Python processing remains unchanged behind a transitional controller adapter.
Next migration step: extract widget-independent controller services and migrate
remaining dialogs. Advanced adjustment panels and GPU processing remain open.

Add crop/rotate, sidecar export/recovery, source fingerprinting and relinking, catalog backup/integrity checks, worker cancellation, export progress, and a Windows distribution package. Test interrupted writes, unavailable drives, corrupt files, invalid recipes, and high-resolution memory exhaustion.

## Cycle 4 — library foundation

Build thumbnail caches, schema migrations, metadata extraction, a virtualized justified gallery, filmstrip, ratings/flags, and indexed filters. Benchmark 1,000 then 10,000 photos before expanding to 50,000. Existing recent-file entries can migrate into the photo table.

## Later cycles

Implemented ahead of the original sequence: sampled spot healing, freehand
healing/cloning, and manual red-eye correction, with editable pins, source choice,
saved history, geometry alignment, and export. Content-aware removal and local
adjustment masks (graduated, radial, brush) remain open.

Follow the supplied plan's ordered areas: curves/HSL, grading/calibration, detail/lens correction, effects/presets/batch/virtual copies, richer organization, local masks/healing, then offline AI and secondary output workflows.

Avoid calendar promises until representative RAW files and hardware benchmarks establish throughput. Each cycle should end with a runnable build and concrete acceptance results.
