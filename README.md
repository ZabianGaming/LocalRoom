# Localroom

An offline desktop photo editor, starting with the core Develop workflow in the supplied Lightroom-style development plan. This is an early working foundation, not a Lightroom replacement yet.

## Run on this computer

On a fresh checkout, follow [the Python setup instructions](#set-up-another-development-environment) first. Then double-click **Start Localroom.bat**. Open a photo with **Open photo…** or **Ctrl+O**.

The launcher uses the project-local Python environment. Initial dependency installation requires internet. The app runs offline once installed.

The default frontend is now written in **QML / Qt Quick**, in `localroom/quick/qml/`. Python retains image processing, catalogs, exports, and preferences. Run it through the batch launcher or `.venv\Scripts\python.exe -m localroom.quick`. The previous widget frontend remains available with `.venv\Scripts\python.exe -m localroom.frontend`, using the same catalog.

The layout has a large photo canvas, left navigator/history panel, bottom filmstrip, and compact collapsible Develop panels. Use the chevron beside the filename to hide the left panel. The search field filters filenames in Library and the filmstrip. Click a thumbnail or Library tile to open it in Develop. Export is available below the adjustment panel and in File. Fit, 100%, and the zoom selector control magnification; hold Space and drag a zoomed image to pan.

Click a point in the photo to inspect it at 100%; click again while zoomed in to
return to Fit. While zoomed, the hand cursor lets you drag without holding a key;
a stationary click returns to Fit. Space temporarily enables the hand tool in
Fit as well. Zoom changes animate over 180 ms. The dropdown offers 6.25%–800%
presets and displays the actual setting, including the calculated Fit percentage.
Zoom controls and panel
headers highlight on hover. Slider drags stay captured across rows until mouse
release or leaving the right editing panel.

The tool row below the histogram opens Crop Overlay (R). Drag its corners or
edges to resize, or drag inside to move the crop. Choose Free, Original, 1:1,
4:5, 3:2, or 16:9 proportions; Swap reverses the selected ratio. Rotate in
90-degree steps, flip horizontally/vertically, and straighten up to 45 degrees
with the angle control or by drawing along a horizon. Straightening trims empty
corners automatically. Changing orientation or angle resets the crop rectangle
so you can compose against the transformed image. Crop mode uses Fit view.
Apply (Enter) saves one undoable geometry edit; Cancel (Escape) discards the
draft. Export applies the draft before exporting. Originals remain untouched,
and geometry is restored from the catalog and applied at full export resolution.

Spot Removal (Q) offers **Heal** and **Clone**. Click a blemish or drag a stroke;
Heal chooses a nearby source automatically and blends its color into the target.
For Clone, Alt-click a source first, then paint. Alt-click also overrides a healing
source; **Auto source** restores automatic selection for new healing strokes.
Adjust Size (original-image pixels), Feather, and Opacity. Select a pin to adjust
or delete its correction; drag target/source pins to reposition them. **New**
deselects the current correction. **Clear all** removes all retouch corrections
as one undoable edit. Hide pins for inspection. Hold Space to pan while retouching.

Red Eye Correction (eye icon, initially unassigned) reduces red-dominant pixels
inside a pupil: click its center and drag outward to set the radius. Feather and
Opacity control blending and strength. Neutral pixels and white catchlights are
preserved. Click Done or press Escape to leave either retouch tool.

Completed strokes render on release, save in the catalog, support undo/redo,
follow subsequent crop/rotation/perspective edits, and appear in full-resolution
exports. Brush outlines update during the gesture. Healing is sampled-patch
texture/color blending, not content-aware or AI object removal. Recipes support
up to 256 corrections per photo and 1,024 recorded points per stroke.

Graduated Filter (M), Radial Filter (Shift+M), and Adjustment Brush (K) remain selectable UI placeholders.
Change shortcuts under Edit → Preferences; leave a field blank to disable
one. Shortcuts are saved locally, reject conflicts, and do not activate while
typing in a text field.

Recently opened photos retain decoded sources in a bounded in-memory cache, so
returning to them skips RAW decoding and preview preparation. The inactive cache
uses at most 256 MiB or one quarter of the configured memory budget, whichever is
smaller; oversized entries are not retained. It checks original path, size, and
modification time, and always reloads saved edit history. First opens, evicted
photos, and reopening the application still require decoding. Edited display
previews are rendered afresh, so recent edits and monitor profiles remain current.

This is the first QML migration stage. A Python adapter temporarily retains the existing hidden widget controller to preserve its tested worker and save lifecycle. The visible editor is QML; file/color dialogs remain native widgets. Processing still runs on the CPU; Qt Quick presentation does not complete the planned GPU image-processing milestone.

Thumbnails are generated from originals when opened and saved beside the catalog in its `.thumbnails` directory. Old catalog entries show file icons until first opened in this build. These are source thumbnails, not live edited thumbnails; they remain sRGB previews while the main editing canvas retains its selected monitor transform.

## Set up another development environment

Python 3.11–3.13 recommended; this build was developed with Python 3.13 on Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m localroom
```

If Python's bundled ensurepip fails, bootstrap from an existing pip installation:

```powershell
python -m pip --python .\.venv\Scripts\python.exe install -e ".[dev]"
```

## Available now

Below Tone Curve, **HSL / Color** now provides active Hue, Saturation and Luminance
adjustments for Red, Orange, Yellow, Green, Aqua, Blue, Purple and Magenta. Use
the mode selector to show one set or All. Colored tracks retain the standard
numeric entry, wheel preference, captured dragging and double-click reset.
Reset HSL clears only this mixer. Each drag produces one saved history edit;
undo/redo, reopening and exports include HSL settings.

**Color Grading** is also active. Select Shadows, Midtones, Highlights, Global,
or All, then adjust Hue, Saturation and Luminance. Hue becomes visible when
Saturation is above zero. Blending widens the overlap between tonal ranges;
positive Balance favors highlights and negative Balance favors shadows.
Reset Color Grading clears only this panel. Double-clicking Blending restores
50; the other grading controls reset to zero. Edits support live preview,
per-drag history, undo/redo, catalog persistence and full-resolution export.
Localroom uses normalized tonal weights and linear RGB gains after HSL; this
is its own grading response, not Adobe algorithm parity. Neutral grading
bypasses processing, and pure black stays black.

**Lens Corrections** now includes manual barrel/pincushion Distortion,
pre-crop Vignetting/Midpoint and Red/Cyan and Blue/Yellow channel alignment.
Use small alignment changes and inspect high-contrast edges at 100%.
Automatic lens identification, downloadable lens profiles and automatic
chromatic-aberration detection remain deferred.

**Transform** includes Vertical, Horizontal, Rotate, Aspect, Scale, X Offset
and Y Offset. Constrain Crop trims empty borders around a central valid area;
it is shared with Lens Corrections and can reduce output dimensions. Disable
it to retain the canvas, including any empty black borders. Reset Transform
also turns off Constrain Crop. Geometry adjustments return the view to Fit.
Automatic Upright and guided perspective detection remain deferred; the Crop
tool's existing horizon-line straightening is available for leveling.

**Calibration** includes Shadows Tint and Hue/Saturation for Red, Green and
Blue Primary. It adjusts Localroom's linear-sRGB working-space primaries before
the other color controls and preserves neutral gray under primary adjustments.
This is not a camera-specific RAW profile or Adobe processing parity.

These three panels support panel reset, per-drag history, undo/redo, saved
settings and exports. Optical corrections run before rotation, perspective
and the user crop. Geometry is prepared in cancellable worker blocks and cached
across color edits; large-image geometry changes can take longer than color edits.

**Detail** now provides Sharpening (Amount, Radius, Detail, Masking) and Noise
Reduction (Luminance, Detail, Contrast, Color, Color Detail, Smoothness).
Inspect at 100% when judging sharpening or noise: Fit is a resized approximation.
Radius uses 0.1-pixel steps and scales with preview resolution. Increasing
Masking restricts sharpening to stronger edges. Noise Detail preserves more
local texture; Contrast preserves more luminance variation; Smoothness expands
the color-noise neighborhood. Reset Detail restores only this panel's defaults.
Sharpening and both noise amounts default to zero, preserving existing images.
All controls support saved edits, undo/redo and exports.

Detail uses Localroom's CPU unsharp masking and local-variance noise reduction,
not AI denoising or Adobe algorithm parity. It runs after color adjustments in
display-referred sRGB, with surrounding pixels included for tiled/zoom rendering.
**Effects** is active with Post-Crop Vignetting (Style, Amount, Midpoint,
Roundness, Feather, Highlights) and Grain (Amount, Size, Roughness).
Negative vignette Amount darkens edges; positive values brighten them.
Highlight Priority changes linear exposure, Color Priority uses a common RGB
gain with highlight limiting, and Paint Overlay blends toward black or white.
Highlights protects bright areas when darkening in either priority mode.
These are Localroom responses, not Adobe algorithm parity.

Effects is applied after Detail using the final cropped image's coordinates.
Grain has a stable spatial pattern; Size changes its scale and Roughness its
fine texture. Inspect grain at 100%: reduced previews approximate its averaging.
Reset Effects clears both sections and restores Highlight Priority. Amounts
default to zero. Saved edits, undo/redo and full-resolution export include all
Effects controls. Each panel remembers its expanded state.

All Develop panels have active manual adjustments. Graduated Filter, Radial
Filter and Adjustment Brush are placeholders for local masks. Manual correction
panels share `CorrectionPanel.qml` and control specifications in
`localroom/corrections.py`.

The HSL mixer uses overlapping hue bands in display-referred sRGB after Tone
Curve, with a maximum hue shift of 30 degrees. Saturation scales within each
range; luminance moves its lightness toward white or black, tapering near gray.
Neutral colors are protected. This is Localroom's own response, not an exact
match to Adobe's HSL algorithm. Neutral settings bypass the mixer entirely.

The collapsible **Tone Curve** group sits below the Develop sliders. Select RGB
to affect all channels, or R/G/B for channel-specific adjustments. Click the graph
to add a point, drag to move it, and double-click an interior point to remove it.
Endpoints can move vertically; inputs stay ordered. Each channel offers Linear,
Medium Contrast and Strong Contrast presets; Linear resets that channel.
Curves use smooth, bounded interpolation over display-referred sRGB values after
the slider adjustments, with the combined curve applied before channel curves.
Releasing a point saves an undoable edit. Curves persist in the catalog and use
the same processing in Fit, native zoom and exports. Panel expansion is saved.

- Native Qt desktop UI with dark neutral panels, RGB histogram, recent photos, and edit history.
- RAW decode through LibRaw/rawpy with camera white balance and 16-bit linear output. Camera compatibility depends on LibRaw.
- JPEG, PNG, 8-bit TIFF, and WebP import, EXIF orientation, and embedded raster ICC conversion to sRGB.
- Float32 linear-sRGB processing: exposure, contrast, highlights, shadows, whites, blacks, relative temperature/tint, vibrance, and saturation.
- Presence groups Clarity, Vibrance, and Saturation. Clarity controls midtone local contrast; negative values soften it. Temperature uses a blue/yellow track, tint green/purple, and Presence uses neutral and muted-color tracks.
- Slider and numeric adjustments, generous click/drag targets, zero-relative highlights, and double-click slider reset. Mouse-wheel slider changes are opt-in under Edit → Preferences.
- Zoom/pan, fit, true 100% inspection (Ctrl+1), and original/edited toggle. Zoomed edits show a quick preview, then refine at native resolution.
- Versioned recipes, branching history, undo/redo, 400 ms debounced persistence in SQLite, recent-file reopening.
- Full-resolution JPEG/PNG export with sRGB, bundled Display P3, or a custom RGB ICC profile; pixels are converted and the destination profile is embedded.
- Manual per-monitor ICC assignment, profile-aware image previews, and locally saved color settings.
- Cancel work / Escape, export stage progress, per-operation memory admission checks, and decode/render timing in the status bar.
- Originals are opened read-only. Exports never overwrite any existing destination. Complete temporary exports are atomically published using a hard link in the destination directory.

An edit does not change the original. The application remembers edits by the original's absolute path; reopen the same photo to restore them. External modification or moving an original is not tracked yet.

## Shortcuts

| Shortcut | Action |
| --- | --- |
| Ctrl+O | Open photo |
| Ctrl+Z / Ctrl+Shift+Z | Undo / redo |
| Backslash | Original / edited |
| Ctrl+0 | Fit |
| Ctrl+1 | 100% (one source pixel per physical screen pixel) |
| Escape | Cancel active work |
| Ctrl+Shift+E | Export |
| Scroll / drag image | Zoom / pan |

## Data and safety

The default SQLite catalog is stored in Qt's local application data location for Localroom (under `%LOCALAPPDATA%` on Windows). Override it for testing or separate catalogs:

```powershell
.\.venv\Scripts\python.exe -m localroom --catalog .localroom\catalog.sqlite3 "C:\Photos\photo.nef"
```

The catalog uses transactions, WAL, and FULL synchronization. To back it up, close Localroom and copy the database. Automatic backups, portable sidecars, crash recovery tooling, and missing-file relinking are future work. Unsupported processing/catalog versions are rejected rather than silently converted.

## Color management

Click **Color…** in the top toolbar:

1. Under **Current display**, choose the RGB ICC/ICM profile created for your calibrated monitor. Without an assignment, Localroom assumes sRGB and says so in the status bar.
2. Under **Export default**, use sRGB, the bundled Display P3 compatibility profile, or select a custom RGB ICC file.
3. Choose relative colorimetric or perceptual export intent. Black-point compensation is enabled. Confirm with **OK**.

Monitor assignments are keyed by Qt's screen name/manufacturer/model/serial information and switch when the window moves to another screen. Assign profiles separately on each monitor; generic Display P3 is an output color space, not calibration for a physical monitor. Recheck assignments after changing your display configuration. OS profile assignments are not detected automatically.

The output profile is shown in the status bar and export file dialog title. Export captures the current profile and intent when it starts. Changing settings during an export does not change that job. Before/after previews both receive the monitor transform; the histogram and clipping percentages remain based on working sRGB, independent of the display profile. There is no export soft-proof preview yet.

Profile bytes are saved as snapshots in a `.color.json` file alongside the chosen catalog (for example `catalog.color.json`). Copy this file with your catalog backup. The original ICC file can subsequently be moved or deleted. Applying updated calibration requires reselecting the updated ICC file. Invalid profiles are rejected; unreadable saved settings produce a visible warning and an sRGB fallback. Settings changes use a temporary file and atomic replacement.

Color processing currently targets an SDR desktop: 32-bit float **sRGB working space**, followed by **8-bit output ICC conversion**. A wider output profile does not recover already-clipped colors or expand the renderer's working gamut. Calibrated RAW Kelvin controls, wide-gamut internal processing, high-bit-depth output conversion, HDR, and soft proofing remain future work. Physical monitor accuracy and Windows advanced-color/HDR behavior have not been validated.

## Adjustment controls and preferences

The top-right **Library** and **Develop** tabs switch workspaces. Develop is selected on startup and contains the editing panels. Library currently lists recent catalog photos; double-clicking one opens it in Develop. Open/export/color/cancel actions remain in the File, Settings, and Tools menus.

Each adjustment track highlights the distance from zero to the current value, in either direction. Click the arrow or title of **Light**, **White balance**, or **Color** to expand/collapse that group's sliders. These states save immediately to the local `.preferences.json` file beside the catalog and restore on the next launch. They are independent of photo edits and the wheel-scrolling preference; older config files default all groups to expanded.

The top-left menu bar exposes File, Edit, Develop, Photo, Settings, Tools, View, Window, and Help actions. Choose **Edit → Preferences…** (Ctrl+,) to enable **Use the mouse wheel to adjust hovered sliders and values**. It is off by default: scrolling over sliders or numeric values scrolls the adjustment panel. Image-canvas scrolling still zooms. Preferences are saved beside the catalog as `.preferences.json`.

Adjustment rows follow a compact label / track / signed-value layout. The thin tracks have a 32-pixel-high interaction area. Click anywhere within that area to move the circular handle directly to your pointer, then drag. Numeric values and recipe state update with every input event. Double-click a slider to reset it; numeric values remain editable and arrow keys adjust the focused control.

Highlights, shadows, whites, and blacks retain their -100…+100 ranges but use a stronger response near the ends: normalized amount `x` maps to `x + 3x³`, reaching four times the old log-exposure adjustment at either endpoint. Existing saved recipes without a tone-response version load with the legacy behavior. Changing one of these four controls switches that edit to the expanded response for all four controls; undo restores the earlier recipe. New photos and Reset use the expanded response.

At Fit, live resolution adapts between 512, 768, 1024, and 1400 pixels using display size and measured render speed. Zoomed-in adjustments instead render the visible native region at a zoom-relative scale: about 85% at 100% zoom and native detail at 200%. The previous detail patch stays visible until its replacement arrives, avoiding a flash back to a blurry whole-photo preview. One active render finishes while newer values replace the pending request. Releasing the slider triggers native regional refinement. Image resizing and processing run on the worker; export retains full detail. Zoomed regional updates favor clarity over the highest possible frame rate.

Zoom reduction uses smooth/mipmap sampling. In the QML frontend, zooming renders
the visible area at native resolution over the retained fit preview. A small
overscan margin lets short pans reuse sharp detail; larger pans request a new
region. Superseded renders are cancelled and detail is invalidated on edits,
original/edited changes, and display-profile changes. This does not alter exports.

## Current limitations

- CPU reference rendering; no GPU adjustment engine or guaranteed real-time frame rate yet.
- Fit previews use a 1,400-pixel long edge; QML zoom refines the visible region from the retained full-resolution source. Export decodes the original again and uses the same pipeline. Full-image native processing can still take seconds, but ordinary zoom refinement no longer waits for it.
- Adjustment rendering and raster linearization use strips to bound intermediate allocations. Full decoded source/output buffers are still in memory; this is not out-of-core decoding or viewport-only tile rendering.
- Default memory admission limit is an estimated 1,024 MiB **per operation**, configurable with `--memory-budget-mib 2048`. It is not a hard process RAM cap: concurrent work, retained images, Qt, and native codecs add overhead. LibRaw unpack happens before dimensions are checked.
- Cancellation is cooperative between stages/strips; active LibRaw decode, Pillow resize/encode, and filesystem calls cannot be interrupted. An export already published at the final atomic link remains successful. Closing saves edits, cancels work, and waits for workers without blocking the UI thread.
- Working space remains sRGB. Custom RGB display/export profiles are supported at the 8-bit output boundary; wide-gamut internal processing, proofing, and HDR output are not.
- Temperature/tint are relative adjustments after camera WB, not calibrated Kelvin or RAW-stage white balance. Tone controls are initial algorithms, not Adobe-compatible transforms.
- High-bit-depth TIFF/grayscale raster input is explicitly rejected. HEIF/AVIF, TIFF export, metadata preservation, and transparency workflows are not implemented.
- Atomic export requires a filesystem supporting hard links (e.g. NTFS). Unsupported filesystems report an error without publishing a partial output.
- Library and filmstrip cover the most recent 100 catalog photos with cached source thumbnails and filename filtering. Full catalog browsing/virtualization, collections, local adjustment masks, automatic lens profiles, and AI remain future work.
- No standalone packaged installer yet; launcher uses the local virtual environment.

## Test

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Tests cover neutral rendering and precision, exposure, source immutability, version rejection, history branching/reopen, EXIF orientation, export pixels/profile, no-overwrite protection, partial-output cleanup, and a Qt open/edit/undo/reopen smoke test. The UI test saves `artifacts/ui-smoke.png`.

Current validation includes Canon, Nikon, and Kodak RAW decode/edit/export fixtures plus native-resolution viewing, cancellation, memory rejection, safe closing, and strip-render parity. RAW integration cases use ignored local fixtures and skip if absent. See [validation details](docs/VALIDATION.md).

The suite also covers RGB profile conversion, exact chunked/whole-image ICC parity, profile-tagged export/reimport, saved profile snapshots, monitor/histogram isolation, and export profile snapshots. The bundled Display P3 profile is CC0. Provenance and license are in `localroom/profiles/`.

Measure processing without accessing the network:

```powershell
.\.venv\Scripts\python.exe -m localroom.benchmark "C:\Photos\photo.nef" --output artifacts\baseline.json
```

This records decode time, median/p95 fit-preview processing, native rendering, reference pixel error, and peak process working set on Windows. It excludes GUI display/histogram overhead and is not a frame-rate guarantee.

See [architecture](docs/ARCHITECTURE.md) and [development milestones](docs/ROADMAP.md) for the next work.
