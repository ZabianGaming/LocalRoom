# Build validation

## Initial GitHub publication

The full suite passed on Windows with the Qt offscreen platform. All 110 tests
ran, including the three local RAW fixtures. The fixture downloads are listed
below for developers who want to run those cases on a fresh checkout.

## Manual lens, perspective and calibration completion

**94 tests passed in 38.20 seconds.** Five new correction tests verify every
control affects output, neutral calibration/identity geometry, gray preservation,
shadow tint, finite extremes, valid constrained borders, and combined optical,
perspective, crop, calibration and Effects export/native-region parity. QML
coverage includes real dragging, single history commits, reset/undo, before/after
dimensions, catalog reload and panel preferences. After a border roundoff guard,
the five targeted tests passed again (3.04 seconds), including a vignette-only
edge regression. Inspected all three active panel captures under `artifacts/`.

Manual geometry uses bilinear resampling and a centered valid crop, not an
automatic maximum-area composition. Automatic profiles/Upright and local edit
tools are deferred. Camera-specific calibration and Adobe pixel parity are not
claimed. Large-image geometry latency has not been benchmarked in this round.

## Effects

**89 tests passed in 36.75 seconds.** New tests cover vignette direction, center
preservation, distinct styles, highlight protection, all shaping controls,
deterministic grain with size/roughness changes, bounds and legacy defaults.
Cropped/rotated images with Clarity and Detail have exact tiled, native-region
and export pixel parity. UI tests cover drag history, style/Highlights enablement,
reset/undo and saved edits/panel expansion. Inspected `artifacts/effects-active.png`.
Reduced grain previews approximate spatial averaging; no Adobe parity is claimed.

## Detail

**85 tests passed in 34.54 seconds.** New tests measure luminance/chroma noise
reduction, edge sharpening and masking, verify that each control changes active
output, validate bounds and neutral defaults, and compare tiled/native-region
and export pixels exactly (including combinations with Clarity). UI tests cover
captured dragging, one history entry per drag, decimal radius display, reset/undo,
catalog reload and saved panel expansion. Inspected `artifacts/detail-panel.png`.
Fit/live views remain resized approximations; use native 100% for quality review.
No AI denoising, Adobe parity or hardware latency claim is made.

## Color Grading

**81 tests passed in 31.34 seconds.** New tests cover normalized tonal weights,
Blending/Balance behavior, shadow/highlight color separation, Global luminance,
neutral bypass, recipe bounds and legacy defaults, native-region/export parity,
unchanged originals, actual slider dragging, per-drag history, mode selection,
default-aware double-click reset, panel reset/undo, saved edits and expansion.
Inspected `artifacts/color-grading.png`. GPU responsiveness and Adobe pixel
parity are not claimed.

## HSL / Color

**77 tests passed in 28.35 seconds.** New coverage checks selective color changes,
unchanged untargeted/neutral colors, smooth red-wrap behavior, bounded settings,
finite extremes across all 24 controls, legacy recipe defaults, catalog/history,
native-region and export pixel parity, and unchanged original files. QML tests
exercise real drags across rows, one history entry per drag, mode selection,
reset/undo and reopening. Inspected `artifacts/hsl-panel.png`. This validates the
CPU implementation; no Adobe pixel-parity or hardware latency claim is made.

## Tone Curve

**73 tests passed in 26.76 seconds.** Added tests cover interpolation bounds,
ordered point validation, neutral compatibility, RGB/channel composition,
native-region and export pixel parity, unchanged originals, actual QML point
dragging/removal, presets, undo/redo, catalog reload and saved panel expansion.
Inspected the offscreen capture at `artifacts/tone-curve.png`. Hardware display
responsiveness has not been benchmarked for this feature.

## Crop, rotate and straighten

Full suite: **69 passed**. Added geometry tests cover quarter turns, both flips,
crop bounds, recipe persistence, straightening at positive/negative angles and
45 degrees, corner trimming, and exact exported pixels with unchanged originals.
The QML integration test covers actual handle dragging, Apply/Cancel, undo/redo,
transformed dimensions and saved catalog reload. Additional targeted checks for
horizon-line dragging, before/after geometry, and existing zoom behavior passed
(4 tests). Inspected the offscreen crop panel capture at `artifacts/crop-ui.png`.
Physical desktop and hardware presentation remain separate validation work.

## Sixth build — dedicated desktop frontend

**35 tests passed in 14.12 seconds** using `.venv\Scripts\python.exe -m pytest -q`. The `.bat` launcher's new `localroom.frontend` entry point was also verified through `--help`.

All existing editing, slider interaction, saved preferences, ICC, RAW, export, cancellation, and zoom tests remain passing after moving widgets/layout/theme into a separate frontend package. New coverage verifies filmstrip navigation, filename filtering across Library/filmstrip, thumbnail cache files and reopening, and the history drawer toggle.

Both redesigned workspaces were captured and visually inspected with the existing Canon, Kodak, and Nikon RAW test fixtures: `artifacts/frontend-develop.png` and `artifacts/frontend-library.png`. The test catalog and screenshots are isolated in ignored artifacts. Toolbar symbols were replaced with vector-drawn icons after visual inspection exposed missing font glyphs.

This rebuild does not implement the future full gallery, ratings, curves, masks, or GPU rendering. Cached thumbnails show source sRGB previews and are not live edited/profile-managed previews. The main canvas continues to use existing ICC conversion.

## Fifth build — collapsible panels and workspace navigation

**34 tests passed in 11.95 seconds** using `.venv\Scripts\python.exe -m pytest -q`.

Additional checks verify positive/negative zero-to-value highlight pixels and no highlighted segment at zero; collapse arrows and body visibility; saved panel state after reopening; preservation when wheel preferences change; compatibility with older preferences files; and Library recent-file activation returning to highlighted Develop. Existing rendering/export tests remain green. The updated UI screenshot was visually inspected.

Library is a recent-file workspace, not the planned full thumbnail gallery. Panel visibility is a local preference, not part of the photo recipe. Develop remains the default workspace on startup.

## Fourth build — slider interaction, tone response, and zoom filtering

Command: `.venv\Scripts\python.exe -m pytest -q`

Result: **31 passed in 9.28 seconds**.

Added checks cover:

- Pressing away from the visible track jumps directly to the pointer; dragging reaches the limit while numeric values stay synchronized.
- Default wheel events over sliders, numeric boxes, and the nested text field scroll the panel without editing values. Enabling the saved preference permits wheel editing and survives reopening.
- File/Edit/etc. menus expose Preferences.
- A one-pixel black/white checkerboard downsampled to 25% becomes uniform gray within one 8-bit level; 100% restores the original buffer exactly.
- Both endpoints of each of the four tone controls produce a stronger effect; legacy history without a response version remains version 1 on load and round trip.
- Multiple distinct preview frames appear while the slider is still held down, and the final recipe commits on release.
- Existing color-management, export protection, RAW, and cancellation tests remain green. Prior viewer tests now distinguish the retained high-resolution buffer from its display-sized pixmap.

The updated UI capture was visually inspected for the requested compact rows, signed values, neutral panel styling, circular handles, and menus. A separate warmed synthetic 512 × 341 CPU render measurement had a median of **27.9 ms** over 12 iterations; it excludes UI, ICC, and upload overhead and is not an end-to-end frame-rate claim.

Tone expansion changes the rendering response intentionally. Untouched old recipes retain legacy output; editing any of the four tone controls opts that edit into response v2. Undo/history retain the old response. Zoom filtering is display-only and does not change exports.

## Third build — display and export ICC management

Command: `.venv\Scripts\python.exe -m pytest -q`

Result: **27 passed in 8.24 seconds** on Windows / Python 3.13.3, including all existing tests.

New validation:

- sRGB default leaves output values unchanged.
- sRGB → Display P3 conversion changes RGB values; independent inverse conversion restores saturated/neutral test swatches within an 8-level tolerance for the 8-bit round trip.
- Chunked conversions exactly match independent whole-image LittleCMS conversion for perceptual and relative intents. An initial 1-level mismatch was traced to live versus serialized sRGB profile precision and resolved by standardizing the ICC source representation.
- PNG exports embed the exact selected profile bytes, match destination-space reference pixels, and reimport with preserved appearance within the stated quantization tolerance.
- Invalid/non-RGB profiles and unknown settings versions are rejected. A cancelled conversion exits before processing.
- Saved profile snapshots survive deletion of the source ICC file. Simulated atomic-replace failure preserves the previous settings and removes the temporary file.
- Monitor-profile changes convert the displayed pixels but preserve recipes and histogram data. Switching to an unassigned screen identity restores the sRGB assumption.
- Color settings survive a fresh window; active exports retain their original output-profile snapshot when defaults change.

The main editor and color dialog were rendered offscreen and visually inspected (`artifacts/ui-smoke.png`, `artifacts/color-settings.png`). The bundled CC0 profile and license are recorded in `localroom/profiles/README.md`; no test or runtime download is needed for color tests.

Limitations: screen changes are simulated through the same application handler; physical multi-monitor calibration, measured color error, OS HDR/advanced color, and actual monitor profile accuracy remain unverified. The engine remains sRGB float32 with 8-bit destination conversion, not a wide-gamut/high-bit-depth color pipeline. GPU acceleration remains unimplemented.

## Second build — native inspection and operation control

Final command: `.venv\Scripts\python.exe -m pytest -q`

Result: **18 passed in 7.64 seconds** on Windows x64 / Python 3.13.3.

Additional checks:

- Multiple strip sizes produce exact byte-for-byte output against the unchunked v1 formula, including strip boundaries and nontrivial tone/color edits.
- Cancellation between strips stops work; pre-cancelled operations do not open missing source files.
- Cancelling during encoding leaves no output or temporary file.
- Oversized raster images are rejected before pixel conversion under a small memory policy.
- Native inspection replaces a 1,400-pixel preview with the 1,800-pixel source render and uses one source pixel per physical display pixel. Fit restores the smaller preview while preserving native scene dimensions.
- Cancelling an open retains the previous photo; closing during decode drains work without losing edits; delayed preview timers cannot restart work after closing.
- Background export completes and reports its result through GUI-thread callbacks.
- Canon, Nikon, and Kodak RAW fixtures decode and export with unchanged source hashes, preserved dimensions, finite float32 pixels, and embedded output profiles.

The offscreen Qt screenshot was visually inspected. This does not establish native Windows window-manager interaction or calibrated monitor behavior.

### Performance baseline

Command: `.venv\Scripts\python.exe -m localroom.benchmark artifacts\fixtures\nikon.NEF --output artifacts\benchmark-nikon.json`

Measured separately from the test suite, with 12 warmed preview iterations:

| Measurement | Result |
| --- | --- |
| Source | Nikon RAW, 4,284 × 2,844 |
| Decode | 506.78 ms |
| Preview | 1,400 × 929 |
| Preview processing median / p95 | 200.36 / 204.78 ms |
| Native processing | 1,920.87 ms |
| Maximum reference error on sampled region | 0 / 255 |
| Peak benchmark process working set | 277.55 MiB |

This is CPU processing time, not end-to-end slider latency. GUI upload and histogram costs are excluded; OS file cache state is uncontrolled. The peak memory figure covers the benchmark process rather than the GUI with concurrent exports. The 16–33 ms interactive target is not met.

Additional ignored fixture sources from rawpy's public test suite:

- [Nikon NEF](https://github.com/letmaik/rawpy/blob/main/test/iss030e122639.NEF)
- [Kodak DC50 KDC](https://github.com/letmaik/rawpy/blob/main/test/RAW_KODAK_DC50_%C3%A9.KDC)

All three fixture cases skip individually if their local files are missing; test runs never download files.

Still unverified: calibrated cross-camera color accuracy, RAW orientation against known reference targets, monitor ICC behavior, GPU parity, frame-rate targets, process-wide memory bounds, large-catalog performance, power-loss recovery, and installer distribution. Cooperative cancellation does not interrupt native codec calls already running.

## Initial build validation (historical)

Environment: Windows x64, Python 3.13.3. Exact tested packages are in `requirements-lock.txt`.

Command: `.venv\Scripts\python.exe -m pytest -q`

Result: **8 passed in 2.93 seconds**.

Validated:

- Neutral 8-bit ramp round-trip, float32 output and retention of 4,096 distinct internal levels.
- Exposure +1 stop doubles linear intensity; processing never mutates its source array.
- Branching undo/redo, cursor/history restoration in a reopened SQLite catalog, and rejection of unknown versions/nonfinite parameters.
- EXIF orientation 6 produces the expected swapped dimensions.
- PNG export pixels exactly match the shared full-resolution reference render; JPEG/PNG embed an sRGB ICC profile.
- Export refuses source paths and existing destinations; encoder failures leave no published output or temporary file.
- Extreme valid parameters produce finite processing values.
- Offscreen Qt workflow: open, adjust, debounce save, undo, redo, original toggle, close, recreate window, reopen and restore.
- Real Canon 40D sRAW fixture decodes to finite float32 RGB, exports a full-size JPEG with an sRGB profile, and retains the source SHA-256 digest.

The Qt screenshot was inspected after explicitly loading the system font for the offscreen platform. Panel sizing was corrected. Worker completion callbacks were moved to QObject slots with explicit queued delivery after the initial smoke test exposed a lifecycle problem.

## RAW fixture provenance

Test-only local file: `artifacts/fixtures/canon40d.CR2` (ignored by source control).

Downloaded from [rawpy's public test suite](https://github.com/letmaik/rawpy/blob/main/test/RAW_CANON_40D_SRAW_V103.CR2). This is a development fixture, not an application asset. Tests do not access the network. The integration test skips with a stated reason if the local fixture is absent; the other seven tests remain self-contained.

## Not established by these tests

### Animated zoom and tool-strip placeholders

The expanded regression suite contains 47 tests. The 46 existing tests passed
in the full run; after adding explicit offscreen-window activation to the new
shortcut test, both affected UI/shortcut tests passed. Pointer checks cover hand
dragging without Space, stationary click-to-Fit, animated zoom completion, and
percentage-label changes from 50% back to Fit. Shortcut checks cover default
activation, Shift+M, remapping, disabled keys, duplicate/reserved rejection,
persisted settings, text-entry suppression, and unchanged photo recipes.

The captured Presence panel/tool strip was inspected for stronger color tracks,
six distinct icons, and the live Fit percentage. Tool selection is UI-only and
explicitly marked as coming soon. Zoom animation is 180 ms; sharp regional
refinement follows after it settles, avoiding requests for intermediate geometry.

### Zoom-relative live detail and Presence

46 tests passed. Zoomed slider updates now operate on the visible source region
at a display-relative scale, preserving about 85% native samples at 100% and all
native samples at 200%. Tests hold sliders while checking output dimensions and
verify native refinement on release. Last rendered regional detail stays visible
until replaced during edits; before/after, profile, photo, and Fit changes still
invalidate it. The published patch retains the actual render's recipe snapshot.

Clarity is a bounded midtone local-contrast operator over log luminance, with
positive/negative strength. Its 24-pixel box-filter neighborhood is included in
strip and region halos; radius scales for reduced previews. Tests confirm
increased/decreased contrast, flat-field preservation, exact tiled/region parity,
history compatibility (old recipes default to zero), and PNG export parity.

The QML test checks bounded scrolling, and the final Presence/white-balance
gradient screenshot was inspected (`artifacts/presence-panel.png`). Presence
contains working Clarity/Vibrance/Saturation controls and inherits saved Color
section expansion when present. The Clarity algorithm is Localroom's own local
contrast implementation, not an asserted match for Adobe's processing.

### Visible-region zoom refinement — September 7

QML zoom now submits the visible native-source rectangle plus 64 pixels of
overscan per side directly to the existing render worker. This skips the
redundant fit render, 150 ms refinement delay, and full-original native pass.
The native patch overlays the retained fit image. Clicking the magnifier while
zoomed returns to Fit; Space-panning remains independent of that toggle.

Local Nikon RAW check (4284×2844 original, 1023×664 rendered patch):
179–190 ms from click to published sharp detail across two runs, 123–129 ms
patch processing; a full-original render measured 2473–2721 ms. These are local
offscreen/software measurements and exclude physical display scanout. The
zoomed screenshot `artifacts/zoom-native-region.png` was inspected. Diagnostic
script: `artifacts/benchmark_zoom.py`.

Full suite: 42 passed before the additional race test; both zoom-specific tests
passed after that addition (43 total tests now). Checks cover exact crop parity
against full-image processing, retained global histogram, cached overscan reuse,
invalidation after edits and original toggles, clamped edge regions, and rejecting
an in-flight region superseded by panning. The QML pointer test verifies both
click-to-100% and click-back-to-Fit. Existing native legacy-view and export paths
remain covered by their previous tests.

### Navigation and photo-switching update

41 tests pass. QML pointer tests cover click-to-100% positioning, Space-drag
panning, space release, slider capture 100 pixels below its row, and ending the
adjustment when leaving the right panel. Cache tests verify byte budgeting,
eviction, shared-buffer accounting, source invalidation, skipping repeated
decodes, and restoring edits. Cold-load cancellation is tested on a different,
uncached photo. The adaptive-preview integration check resets timing history so
its initial-resolution assertion does not depend on machine load.

Develop/Library screenshots were captured with the Nikon RAW and inspected for
text navigation alignment and reusable section layout. Offscreen RAW switch
benchmark: Nikon first open 1319 ms, cached return 303 ms; Canon first open 617 ms,
cached return 307 ms. Both returns skipped decoding. The cache held 58–169 MiB
of inactive sources in this scenario. These include fit rendering, not hardware
display latency, and do not imply faster uncached opens. Script:
`artifacts/benchmark_switching.py` (ignored local diagnostic).

### Adaptive live-preview quality

The 512-pixel fixed preview is replaced by cached 512/768/1024/1400 levels,
selected using display size/DPI and measured render cost. Deterministic tests
cover display sizing, high-DPI/zoom bounds, slow-render fallback, promotion
hysteresis, invalid geometry, small originals, and per-photo timing reset.
The QML integration test verifies a preview larger than 512 pixels arrives while
the slider is still held. The full suite passed 39 tests; after final timing
seeding changes, all 11 affected interaction/QML/quality tests passed again.

Local offscreen/software Nikon RAW check, 90 paced exposure updates: 768-pixel
live width (2.25× the pixels of 512), 19 frames delivered during the drag,
101 ms to first preview, 0.50 ms median / 3.59 ms p95 input/event-pump time,
then the normal 1400-pixel fit refinement. This deliberately trades some live
frame rate for more detail; UI input remains independent of render completion.
Native refinement and export behavior are unchanged. Hardware display latency
and subjective sharpness still require checking on the user's screen.
Reproduction script: ignored `artifacts/benchmark_adaptive_preview.py`.

### QML slider responsiveness fix

Diagnosed broad `changed` notifications repeatedly converting the aggregate
state map (including 768 histogram bins) for every QML binding. A profiled burst
of 100 slider updates produced 60,400 state getter calls. Replaced that binding
with cached, separately notified UI domains; histogram serialization now occurs
once per accepted preview. Removed duplicate release refinement and no-op
snapped-value renders. Image-provider returns use a shared QImage snapshot rather
than another deep pixel copy; the published NumPy image is still copied safely.

Same local offscreen/software benchmark, synthetic 1800×1200 input, 100 exposure
updates with `processEvents` after each, cProfile enabled:

| Input-handler/event-pump measurement | Before | After |
| --- | ---: | ---: |
| Median | 94.38 ms | 0.27 ms |
| 95th percentile | 104.62 ms | 1.08 ms |

These are diagnostic UI-overhead measurements, not display FPS or final-render
latency. Faster input naturally coalesces more intermediate render requests.
A separate Nikon RAW check paced 90 updates at approximately 16 ms intervals:
0.44 ms median input cost, 1.50 ms p95, 44 previews delivered while dragging,
first preview at 61 ms, and a final 1400-pixel fit refinement after release.
Image processing, color transforms, and preview quality were not reduced.
Full regression suite: 36 passed. The extended QML test additionally verifies
that a value change does not notify history/histogram/session, repeated snapped
values do no work, and release requests exactly one refinement.
Diagnostic scripts/results are in the ignored `artifacts/benchmark_slider*.py`.

QML frontend migration: 36 tests passed, including a new Qt Quick integration
test for QML loading, editing, undo/redo, original toggle, native preview, export,
preferences/catalog reopening, and worker-safe shutdown. Offscreen software
captures of both Develop and Library were inspected with a real Nikon RAW.
Artifacts: `artifacts/quick-raw-develop.png`, `artifacts/quick-library.png`.
This validates software presentation; hardware GPU presentation and actual
calibrated-monitor appearance still require a desktop check.

Cross-camera RAW correctness, calibrated color accuracy, monitor ICC behavior, GPU parity, frame-rate guarantees, native-resolution preview detail, large-catalog performance, crash/power-loss recovery, memory bounds on very large files, and installer distribution. One real-camera test does not establish broad RAW compatibility.

## Retouching implementation

Full regression suite: **110 passed**. New engine tests cover clone opacity and
frozen overlapping sources, healing color matching and automatic source search,
red-eye reduction with catchlight/neutral preservation, invalid records, history
round trips, legacy recipe defaults, exact export parity, source immutability,
and pixel-coordinate tracing through crop, rotation, straighten, lens distortion,
and perspective.

The offscreen QML test drives actual pointer gestures for healing, Alt-click
source selection, clone strokes, source-pin dragging, red-eye sizing, deletion,
undo, Before, crop/rotation, native zoom, and Space-panning. It checks canceled
drafts, reopening the catalog, and QML errors. The retouch panel capture at
`artifacts/retouch-ui.png` was visually inspected and its control widths corrected.
Tests use deterministic synthetic images; challenging photographic textures,
unusual pupil colors, and hardware-rendered desktop interaction still warrant
manual evaluation. Sampled healing is not content-aware reconstruction.
