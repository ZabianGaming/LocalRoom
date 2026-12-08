# Qt Quick frontend

`qml/Main.qml` owns the desktop layout and navigation. `qml/Adjustment.qml` owns
the adjustment appearance and pointer behavior. Both are bundled as package data.
`bridge.py` exposes recipe state, history, thumbnails, preferences, and explicit
actions as Qt properties/signals/slots. `main.py` owns application startup.

`PanelGroup.qml` is the reusable collapsible section template: provide `title`,
bind `expanded`, handle `toggled`, and add controls as its content. It supplies
the chevron, hover/pressed background, padding, and divider. `HoverButton.qml`
shares the zoom-button hover treatment. Adjustment controls receive the enclosing
panel as `dragBoundary` and prevent the ScrollView from stealing the mouse grab.

Image clicks center the selected point at 100%, then toggle back to Fit when
already zoomed; Space enables hand panning.
The bridge installs a window key filter for Space (excluding text inputs), resets
on deactivation, and supplies a vector-drawn magnifier cursor. No image asset or
external font is needed for the cursor.

UI notifications are separated into session metadata, adjustment values,
history, histogram, preview frame, status, and busy state. Each domain is cached
and notifies only when it changes; histogram data is converted once per accepted
render. QML must not bind to the Python-only aggregate `state` inspection helper.
This prevents slider input from rebuilding history delegates and repeatedly
serializing the histogram. Duplicate snapped input values do not request work.

The synchronous image provider publishes copied, display-profile-transformed
QImages. Image items use smooth filtering and mipmaps, with cache disabled for
revision URLs. Fit preview and native-resolution refinement still use the
existing render scheduler. Numeric feedback is immediate; rendering remains
asynchronous, with display- and timing-adaptive live previews followed by refinement.
The photo item reports its displayed dimensions and pixel ratio through
`setPreviewDisplay`. `live_preview.py` selects among cached 512/768/1024/1400-pixel
sources with hysteresis. Fit renders seed timing before the first drag. Live
quality remains bounded; full-resolution processing still follows on release
when zoomed in. Sources are never rescaled on the input/UI thread.

Zoom refinement uses `setZoomRegion` in native source coordinates. The existing
worker renders just that source slice and publishes it through the separate
`detail` image-provider URL. QML overlays it in the corresponding image position;
the navigator and global histogram keep their full-photo preview. Geometry
notifications are coalesced before the region is submitted, so click centering
finishes before rendering starts. A 64-source-pixel margin on each side permits
small pans without rerendering. Existing generation/cancellation rules reject
superseded regions. Recipe, before/after, and monitor changes clear the overlay.
Clarity uses a 24-source-pixel neighborhood halo before the result is cropped;
strip rendering uses the same halo so preview regions and exports agree. Fit/live
resizing scales the radius. Additional neighborhood filters must also supply
their halo. During zoomed slider drags, the region is rendered at a scale tied to
physical display zoom, never from the tiny whole-image live source. The last
detail patch remains until its replacement is published; it is still cleared
for Fit, photo, monitor, and original/edited context changes.

Presence replaces the former Color section and contains Clarity, Vibrance, and
Saturation. Existing Color expansion preferences migrate to Presence. The edit
pane is an explicitly bounded Flickable with both bounds behavior and movement
set to StopAtBounds, removing elastic overscroll.

`ToolStrip.qml` contains vector Canvas icons, selectable placeholder tools,
tooltips, and the tool shortcuts. Definitions and default keys live in Python;
custom keys persist through Preferences and are checked for duplicate/reserved
assignments. Selection changes only UI state. Text entry and the preferences
dialog suppress these shortcuts. The six actual editing tools remain pending.

Zoomed image drags use the hand without Space; movement beyond five logical
pixels marks a drag and suppresses click-to-Fit. Fit mode retains the magnifier.
A shared view-scale animation interpolates zoom over 180 ms, and region rendering
waits until the animation settles. The dropdown's display text derives from the
current zoom/Fit scale rather than the last selected preset.

Migration boundary: Bridge owns an invisible legacy Window controller. QML does
not access widgets. This preserves catalog transactions, history compatibility,
memory admission, cancellation, and export semantics. Next, extract those
controller services into a widget-independent QObject, then move remaining
file/color dialogs behind that interface. Do not duplicate the image engine.

Run `python -m localroom.quick`. The legacy fallback is
`python -m localroom.frontend`. Both use the same catalog and preferences.
Close waits for active jobs before releasing the catalog and quitting.

The QML integration test uses the Qt software/offscreen backend. It checks loading,
editing, history, export, native preview, saved settings, and shutdown, and writes
`artifacts/quick-develop.png`. Hardware presentation and calibrated-monitor
validation remain manual checks on the user's display.
