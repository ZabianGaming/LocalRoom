# Architecture decision: native Qt shell and a replaceable reference renderer

## QML migration — September 2026

The default presentation now uses QML / Qt Quick in `localroom/quick/qml`, with
QObject properties/slots in `quick/bridge.py`. Layout and controls can evolve
without rewriting the Python image engine. The image provider supplies copied,
monitor-transformed QImages; smooth/mipmap sampling handles scaled presentation.
The bridge temporarily retains an invisible legacy Window controller to preserve
worker cancellation and transactional saves. Extracting that controller into
widget-independent services is the next migration step. Qt Quick rendering is
separate from the still-pending GPU image-processing milestone.

API references: [QQuickImageProvider](https://doc.qt.io/qt-6/qquickimageprovider.html)
and [QML Image sampling](https://doc.qt.io/qt-6/qml-qtquick-image.html).

## Selected stack

Python coordinates the application and its workflows. PySide6 provides Qt's native desktop controls, file dialogs, image viewing, and worker queues. NumPy performs vectorized float32 processing in native code. rawpy wraps LibRaw for camera decoding; Pillow/ImageCms handles common raster codecs and LittleCMS profile conversion. SQLite stores transactional edit history without a service.

This combination reaches a testable offline editing workflow quickly and keeps image processing separate from widgets. It avoids committing the core editing model to browser storage or an 8-bit canvas. Python is not the final answer for every hot loop: add C++/GPU implementations behind the imaging interface after measuring the reference pipeline. The existing recipes and tests define behavior that accelerated implementations must preserve.

Primary references used to validate the APIs:

- [Qt worker pools](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QThreadPool.html)
- [rawpy / LibRaw integration and linear 16-bit postprocessing](https://github.com/letmaik/rawpy)
- [Pillow ImageCms transforms](https://pillow.readthedocs.io/en/stable/reference/ImageCms.html)

## Module boundaries

| Module | Responsibility |
| --- | --- |
| `state.py` | Validated immutable recipes, processing version, branching history serialization |
| `catalog.py` | SQLite schema version and transactional persistence; UI-thread-owned connection |
| `imaging.py` | Decode, working-space conversion, float preview resize, deterministic adjustments, export |
| `color.py` | Validated immutable ICC snapshots, per-thread transform cache, strip output conversion, atomic settings persistence |
| `color_dialog.py` | Monitor profile assignment and independent export-profile/intent controls |
| `app.py` | Application controller, worker scheduling, history/persistence, shortcuts, frontend binding |
| `frontend/shell.py` | Native workspace composition, filmstrip, library tiles, toolbar, panel registry |
| `frontend/widgets.py` | Reusable viewer, histogram, adjustment controls, collapsible groups |
| `frontend/theme.py`, `frontend/icons.py` | Visual theme and font-independent vector icons |

Pipeline v1: decode/orient → camera or input-profile conversion → linear sRGB float32 → relative WB → exposure → tonal gains → contrast → vibrance/saturation → output clipping/sRGB encoding → optional 8-bit RGB ICC destination transform → display or JPEG/PNG.

The default sRGB output bypasses the new transform, preserving existing recipe output. Monitor transforms use relative colorimetric intent and black-point compensation. Export independently snapshots its destination profile and perceptual/relative intent at dispatch. Histograms use the pre-monitor sRGB buffer. Output ICC transforms use the serialized sRGB profile as their source, so reference/production conversions agree at ICC fixed-point precision. A bounded thread-local cache retains at most eight transforms per worker thread.

`ColorSettings` stores schema-versioned JSON beside the catalog with embedded base64 profile snapshots (maximum 4 MiB per profile, 32 MiB settings file). Validation rejects non-RGB and unsupported device-link/abstract profiles and tests destination transform construction before activation. Save writes/fsyncs a temporary file then atomically replaces the previous settings. Failure leaves active settings unchanged. Corrupt settings show a visible sRGB fallback; no edit recipes are rewritten.

Interaction preferences are independently stored beside the catalog with atomic replacement. Slider and numeric-text wheel events explicitly route to the containing scroll viewport unless wheel editing is enabled. Slider painting uses an antialiased outlined circle while pointer mapping covers the full control height.

Tone response is separately versioned: legacy recipe JSON without `tone_version` loads as version 1; new recipes use version 2. The expanded response maps four tone controls through `x + 3x³`; engine v1's other operators remain unchanged. Editing a legacy tone control opts that edit into the new response, recorded in history. Unknown tone versions are rejected.

Monitor profiles are assigned manually to Qt's screen identity and refreshed on `QWindow.screenChanged`. Display buffers carry already-converted device RGB values; automatic OS assignment discovery and HDR/advanced-color compositing are outside this SDR implementation. Profile application is not a claim of physical calibration accuracy. Generic bundled Display P3 is intended for export and is not assigned to monitors automatically.

RAW enters through LibRaw's demosaic and camera transform with camera WB and no automatic brightness. Raster ICC conversion happens before linearization. Untagged raster input is assumed sRGB. Linear values above 1 are retained through editing and clipped only at output. Negative values are not fully preserved by the prototype contrast operator.

## Concurrency and lifetime

Qt's GUI thread owns widgets and SQLite. A pool capped at two workers handles decode, render, and export. A single preview render can be active; further changes coalesce into the latest request. A generation counter prevents obsolete results from replacing newer states. Opening is serialized; editing is disabled during decode. Export snapshots the source path and immutable recipe, so subsequent edits do not change an in-progress export.

The app retains a bounded linear preview pyramid (512, 768, 1024, and 1400 pixels) and the full decoded source for native inspection. The 1400-pixel level shares the normal fit source. Lower levels are prepared from it on the decode worker, adding at most about 19 MiB beyond the former 512/1400 pair. `LivePreviewQuality` uses displayed size and device pixel ratio plus smoothed render cost per pixel to select a level. It reduces resolution above a predicted 95 ms render budget; promotion requires three fast frames and a predicted cost below 60 ms, preventing oscillation. Cancelled/stale renders do not train the estimator. Graphics scene coordinates always use native dimensions regardless of preview resolution; QML uses smooth mipmap sampling. Final fit/native rendering and exports do not use the adaptive live-quality limit.

Live adjustment dispatch uses a zero-delay event-loop task, not a restart-on-input debounce. One live render finishes while newer values coalesce into the next job. Its intermediate frame may display only within the same visual epoch (photo, view, profile, and before/after state). Non-edit changes increment that epoch and cancel stale work. After slider release or 120 ms of idle numeric input, the regular preview refines; zoomed views then refine natively. Autosave remains independent. This improves continuous feedback without claiming GPU acceleration or a fixed frame rate.

Export reloads the full source. Pointwise v1 operations render in horizontal strips, preserving exact output while bounding intermediate arrays. Raster sRGB linearization also uses strips. Future spatial operations must define halo pixels and boundary semantics before using this path.

`operations.py` provides cancellation tokens and memory admission policies. Memory estimates are per operation, not process-wide enforcement; retained source buffers and concurrent jobs add overhead. RawPy unpack precedes the RAW dimensions guard, so the native decoder can allocate before rejection. The default is 1,024 MiB; the CLI exposes an override. Cooperative cancellation checkpoints sit between decode/convert stages and render strips and immediately before atomic output publication. Codec calls themselves are not interruptible. An export that has passed the publication point completes successfully even if a cancellation request races with it.

Workers report progress through queued QObject slots. Closing commits edits, cancels jobs, stops queued preview work, and retries closing asynchronously until completion callbacks have drained. Future work should add out-of-core/viewport decoding, prioritized queues, source fingerprints, and global memory/cache budgets.

## Persistence contract

Retouch corrections are immutable source-coordinate records in `Recipe.retouches`.
Clone/heal strokes store normalized path points, radius, donor anchor, feather,
and opacity; red-eye spots use the same record with a single pupil center.
Old recipes default to no retouching. Processing precedes optical corrections and
geometry, so later crops and transforms retain the same corrections. A geometry
trace maps on-image pointer coordinates back to the EXIF-oriented original and
projects pins forward through crop, lens distortion, rotation, and perspective.
The green-channel lens map anchors pins; channel-specific chromatic corrections
can move red/blue pixels slightly relative to these guides.

Retouch preparation runs in the existing cancellable worker and is cached across
tonal changes. Donor pixels are frozen per stroke, with earlier strokes visible
to later strokes. Overlapping dabs use maximum coverage to avoid opacity buildup.
Healing matches the donor's surrounding color to the destination ring; automatic
source selection compares nearby rings. This is a local patch method, not a
semantic object-removal model. Retouch previews use the same preparation as export.
QML displays gesture outlines immediately and commits one correction on release;
it does not render image pixels continuously during painting.

Recipes include `engine_version=1`; history envelopes include `schema=1`. The catalog has `user_version=1`. Unsupported versions fail explicitly. Future algorithm changes need a new renderer version and continued dispatch to the old renderer, or an explicit migration with previews and user consent. Current version checks are a foundation, not implemented support for multiple historical renderers.

One complete history document is committed transactionally per edit pause. Undo position is persisted as well as history entries. New edits from an older point remove the redo branch. Catalog persistence is independent of the original file.

## Next architectural gates

The frontend now has a dedicated `python -m localroom.frontend` entry point. Layout and style changes are isolated from imaging and catalog code. The shell binds to controller callbacks; this is a native in-process frontend, not a separate network service. Cached source thumbnails use a hash of resolved path, size, and modification time; cache failures do not prevent editing. No background thumbnail backfill or eviction is implemented yet.

1. RAW fixtures from multiple cameras, orientation and color reference targets.
2. Monitor/output ICC management and a wider working space with precision tests.
3. GPU preview implementation tested against this CPU reference with tolerances.
4. Tile-based full-resolution rendering and preview refinement.
5. Catalog migrations, source identity, backups, sidecars, and corruption recovery.

Audit third-party distribution licenses and ship notices when producing an installer. No redistribution licensing decision is made by this prototype.
