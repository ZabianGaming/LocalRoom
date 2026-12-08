"""Qt Quick boundary. QML sees data and actions, never Python widgets.

The hidden widget controller is intentionally retained during migration so its
catalog transactions, cancellation and image-processing lifecycle stay intact.
"""
from dataclasses import asdict, replace, fields
from pathlib import Path
import math
from PySide6.QtCore import QObject, Property, Signal, Slot, QUrl, QTimer, QEvent, Qt
from PySide6.QtGui import QImage, QCursor, QPixmap, QPainter, QPen, QColor, QKeySequence
from ..preferences import TOOL_DEFAULTS
from ..geometry import FIELDS, geometry_key
from ..curves import IDENTITY, curve_table
from PySide6.QtQuick import QQuickImageProvider
from ..app import Window
from ..state import CONTROLS, Recipe
from ..frontend.shell import PANEL_GROUPS
from .panel_specs import PLACEHOLDER_PANELS
from ..hsl import KEYS as HSL_KEYS, COLORS as HSL_COLORS, MODES as HSL_MODES
from ..grading import KEYS as GRADING_KEYS, SPECS as GRADING_SPECS, TONES as GRADING_TONES
from ..detail import KEYS as DETAIL_KEYS, SPECS as DETAIL_SPECS
from ..effects import KEYS as EFFECTS_KEYS, SPECS as EFFECTS_SPECS, STYLES as VIGNETTE_STYLES
from ..corrections import KEYS as CORRECTION_KEYS, TABLES as CORRECTION_TABLES
from .retouch_controller import RetouchController


class PreviewProvider(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.frame = QImage()
        self.detail = QImage()

    def requestImage(self, identifier, size, requested_size):
        frame = self.detail if identifier.startswith('detail/') else self.frame
        size.setWidth(frame.width())
        size.setHeight(frame.height())
        return QImage(frame)


class Bridge(QObject):
    changed = Signal()
    valuesChanged = Signal()
    histogramChanged = Signal()
    historyChanged = Signal()
    frameChanged = Signal()
    detailChanged = Signal()
    statusChanged = Signal()
    busyChanged = Signal()
    photosChanged = Signal()
    errorRaised = Signal(str)
    closeReady = Signal()
    spaceChanged = Signal()
    cropChanged = Signal()

    def __init__(self, catalog, policy, parent=None):
        super().__init__(parent)
        self._space_held = False
        icon = QPixmap(28, 28)
        icon.fill(Qt.GlobalColor.transparent)
        painter = QPainter(icon)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for color, width in (('#151515', 4), ('#ffffff', 2)):
            painter.setPen(QPen(QColor(color), width))
            painter.drawEllipse(3, 3, 14, 14)
            painter.drawLine(16, 16, 24, 24)
            painter.drawLine(7, 10, 13, 10)
            painter.drawLine(10, 7, 10, 13)
        painter.end()
        self.zoom_cursor = QCursor(icon, 10, 10)
        self.provider = PreviewProvider()
        self.host = Window(catalog, policy)
        self.revision = 0
        self.detail_revision = 0
        self._detail = {}
        self._detail_key = None
        self._view_geometry = None
        self.dimensions = [1, 1]
        self.workspace = 'Develop'
        self.active_tool = ''
        self.crop_draft = None
        self._session = {}
        self._values = {}
        self._history = {}
        self._status = ''
        self._busy = False
        self._histogram = []
        self.host.error = self.errorRaised.emit
        self.host.viewer.show_pixels = self.publish
        self.host.region_presenter = self.publish_detail
        original_request = self.host.request_render
        def request_render(*args, **kwargs):
            g = (self.host.path, geometry_key(self.host.geometry_override or (Recipe() if self.host.before else self.host.recipe)))
            if g != self._view_geometry:
                self._view_geometry = g
                self.host.native_region = None
                self.host.viewer.fitted = True
                self.clear_detail()
            # Keep the last zoom patch until its replacement arrives during
            # editing, rather than flashing the low-resolution full photo.
            key = self.detail_key()
            same_view = self._detail_key and self._detail_key[0] == key[0] and self._detail_key[2:] == key[2:]
            if self.host.viewer.fitted or not same_view:
                self.clear_detail()
            original_request(*args, **kwargs)
        self.host.request_render = request_render
        # Notifications follow completed controller actions, including worker
        # delivery. No timer polls UI state or throttles numeric feedback.
        for name in ('refresh_history', 'refresh_recent', 'sync_controls',
                     'update_busy', 'apply_preferences', 'refresh_color_status'):
            original = getattr(self.host, name)
            def observed(*args, _original=original, **kwargs):
                result = _original(*args, **kwargs)
                self.sync_state()
                return result
            setattr(self.host, name, observed)
        self.host.statusBar().messageChanged.connect(lambda _: self.sync_state())
        original_histogram = self.host.histogram.update_pixels
        def update_histogram(pixels):
            original_histogram(pixels)
            self._histogram = [b.tolist() for b in self.host.histogram.bins]
            self.histogramChanged.emit()
        self.host.histogram.update_pixels = update_histogram
        self.host_switch = self.host.switch_workspace
        self.host.switch_workspace = self.setWorkspace
        self._photos = []
        original_recent = self.host.refresh_recent
        def refresh_photos():
            original_recent()
            self.refresh_photos()
        self.host.refresh_recent = refresh_photos
        self.refresh_photos()
        self._retouch=RetouchController(self)
        self.sync_state()

    @Property(QObject,constant=True)
    def retouch(self):return self._retouch

    def publish(self, pixels, shape):
        if self.host.viewer.fitted or (self._detail_key and self._detail_key[0] != self.host.path):
            self.clear_detail()
        h, w = pixels.shape[:2]
        self.provider.frame = QImage(pixels.data, w, h, pixels.strides[0], QImage.Format.Format_RGB888).copy()
        self.dimensions = [int(shape[1]), int(shape[0])]
        self.revision += 1
        self.sync_state()
        self.frameChanged.emit()

    def detail_key(self):
        h = self.host
        return (h.path, Recipe() if h.before else h.recipe, h.before, h.monitor_profile)

    def clear_detail(self):
        if self._detail:
            self._detail = {}
            self._detail_key = None
            self.detailChanged.emit()

    def publish_detail(self, pixels, region, key=None):
        h, w = pixels.shape[:2]
        self.provider.detail = QImage(pixels.data, w, h, pixels.strides[0], QImage.Format.Format_RGB888).copy()
        self.detail_revision += 1
        x, y, width, height = region
        self._detail_key = key or self.detail_key()
        self._detail = dict(url=f'image://preview/detail/{self.detail_revision}',
                            x=x, y=y, width=width, height=height)
        self.detailChanged.emit()

    @Property('QVariantMap', notify=detailChanged)
    def detail(self):
        return self._detail

    @Slot(float, float, float, float)
    def setZoomRegion(self, x, y, width, height):
        h = self.host
        if h.native_source is None or h.viewer.fitted or h.loading or h.close_requested or h.closed:
            return
        if not all(math.isfinite(v) for v in (x, y, width, height)) or width <= 0 or height <= 0:
            return
        rows, cols = h.display_shape[:2]
        left, top = max(0, min(cols - 1, math.floor(x))), max(0, min(rows - 1, math.floor(y)))
        right, bottom = min(cols, math.ceil(x + width)), min(rows, math.ceil(y + height))
        if right <= left or bottom <= top:
            return
        d = self._detail
        if d and self._detail_key == self.detail_key() and d['x'] <= left and d['y'] <= top and d['x'] + d['width'] >= right and d['y'] + d['height'] >= bottom:
            return  # Reuse native detail while panning inside the margin.
        # Small overscan reduces re-renders for minor pans without processing
        # the entire off-screen original. Coordinates are native source pixels.
        left, top = max(0, left - 64), max(0, top - 64)
        right, bottom = min(cols, right + 64), min(rows, bottom + 64)
        region = (left, top, right - left, bottom - top)
        if region == h.native_region and (h.render_pending or h.rendering):
            return
        h.native_region = region
        h.request_render()
        h.native_next = True  # Skip the redundant fit render and delay on zoom.

    @Property(bool, notify=spaceChanged)
    def spaceHeld(self):
        return self._space_held

    def eventFilter(self, watched, event):
        held = self._space_held
        if event.type() == QEvent.Type.WindowDeactivate:
            held = False
        elif event.type() in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease) and event.key() == Qt.Key.Key_Space:
            focus = watched.activeFocusItem()
            if focus and (focus.inherits('QQuickTextInput') or focus.inherits('QQuickTextEdit')):
                return False
            if event.isAutoRepeat():
                return True
            held = event.type() == QEvent.Type.KeyPress
            if held != self._space_held:
                self._space_held = held
                self.spaceChanged.emit()
            return True
        if held != self._space_held:
            self._space_held = held
            self.spaceChanged.emit()
        return False

    @Slot(QObject, str)
    def setImageCursor(self, item, mode):
        if item is not None:
            item.setCursor(self.zoom_cursor if mode == 'zoom' else QCursor(
                Qt.CursorShape.ClosedHandCursor if mode == 'grabbing' else Qt.CursorShape.OpenHandCursor))

    def sync_state(self):
        """Emit only the domains that changed; never serialize pixels per binding."""
        h = self.host
        effect_values={key:h.recipe.effects[i] for key,i in EFFECTS_KEYS.items()}
        recipe_values={f.name:getattr(h.recipe,f.name) for f in fields(h.recipe) if f.name!='retouches'}
        effect_values.update({key:getattr(h.recipe,name)[i] for key,(name,i,spec) in CORRECTION_KEYS.items()})
        geometry = list(geometry_key(Recipe() if h.before else (h.geometry_override or h.recipe)))
        geometry = [list(v) if isinstance(v,tuple) else v for v in geometry]
        session = dict(hasPhoto=h.source is not None, loading=h.loading,
                       before=h.before, workspace=self.workspace,
                       filename=Path(h.path).name if h.path else 'No photo selected',
                       path=str(h.path or ''), width=self.dimensions[0], height=self.dimensions[1],
                       wheel=h.preferences.wheel_adjusts_controls,
                       toolShortcuts=h.preferences.tool_shortcuts, activeTool=self.active_tool,
                       geometry=geometry,
                       expanded=h.preferences.expanded_groups, color=h.color_status.text())
        domains = (('_session', session, self.changed),
                   ('_values', {**recipe_values, **{key:h.recipe.hsl[m][c] for key,(m,c) in HSL_KEYS.items()}, **{key:h.recipe.grading[i] for key,i in GRADING_KEYS.items()}, **{key:h.recipe.detail[i] for key,i in DETAIL_KEYS.items()}, **effect_values}, self.valuesChanged),
                   ('_history', dict(entries=[label for label, _ in h.history.entries],
                                     cursor=h.history.cursor), self.historyChanged),
                   ('_status', h.statusBar().currentMessage(), self.statusChanged),
                   ('_busy', h.loading or h.rendering or h.exporting, self.busyChanged))
        for attr, value, signal in domains:
            if getattr(self, attr) != value:
                setattr(self, attr, value)
                signal.emit()

    @Property('QVariantMap', notify=changed)
    def session(self):
        return self._session

    @Property('QVariantMap', notify=valuesChanged)
    def values(self):
        return self._values

    @Property('QVariantMap', notify=historyChanged)
    def history(self):
        return self._history

    @Property('QVariantList', notify=histogramChanged)
    def histogram(self):
        return self._histogram

    @Property(str, notify=frameChanged)
    def frame(self):
        return f'image://preview/frame/{self.revision}' if self.revision else ''

    @Property(str, notify=statusChanged)
    def status(self):
        return self._status

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @property
    def state(self):
        # Python inspection compatibility; QML uses narrowly notified properties.
        return dict(self._session, values=self._values, history=self._history['entries'],
                    cursor=self._history['cursor'], frame=self.frame, busy=self.busy,
                    status=self.status, histogram=self._histogram)

    def refresh_photos(self):
        self._photos = [dict(path=p, name=Path(p).name,
                     thumbnail=QUrl.fromLocalFile(str(self.host.thumbnail_path(p))).toString()
                     if self.host.thumbnail_path(p).exists() else '') for p in self.host.catalog.recent()]
        self.photosChanged.emit()

    @Property('QVariantList', notify=photosChanged)
    def photos(self):
        return self._photos

    @Property('QVariantList', constant=True)
    def placeholderPanels(self):
        return PLACEHOLDER_PANELS

    @Property('QVariantList', constant=True)
    def groups(self):
        return [dict(key=key, title=title, controls=[dict(key=n, title=n.title(),
                    low=CONTROLS[n][0], high=CONTROLS[n][1], step=CONTROLS[n][2]) for n in names])
                for key, title, names in PANEL_GROUPS]

    @Slot(str)
    def setWorkspace(self, name):
        self.workspace = name
        self.host_switch(name)
        self.sync_state()

    @Slot(str)
    def openPhoto(self, path):
        self._retouch.cancel()
        if self.crop_draft is not None:
            self.cancelCrop()
        self.host.open_photo(path)

    @Slot(str, float)
    def adjust(self, name, value):
        if name in CORRECTION_KEYS:
            h=self.host
            if h.source is None or h.loading or not math.isfinite(value):return
            field,i,spec=CORRECTION_KEYS[name]
            if field in ('lens','transform') and self.crop_draft is not None:self.cancelCrop()
            value=round(max(spec['low'],min(spec['high'],round(value/spec['step'])*spec['step'])),1)
            values=list(getattr(h.recipe,field))
            if values[i]==value:return
            values[i]=value;h.recipe=replace(h.recipe,**{field:values})
            h.last_label=name.replace('_',' ').title()+f' {value:g}'
            if not getattr(h,'external_adjusting',False):h.save_timer.start()
            h.request_render(interactive=True);h.refine_timer.start(120);self.sync_state()
            return
        if name in EFFECTS_KEYS:
            h=self.host
            if h.source is None or h.loading or not math.isfinite(value):return
            i=EFFECTS_KEYS[name];spec=EFFECTS_SPECS[i]
            value=max(spec['low'],min(spec['high'],round(value)))
            if h.recipe.effects[i]==value:return
            values=list(h.recipe.effects);values[i]=value
            h.recipe=replace(h.recipe,effects=values)
            h.last_label=name.replace('effect_','').replace('_',' ').title()+f' {value:+g}'
            if not getattr(h,'external_adjusting',False):h.save_timer.start()
            h.request_render(interactive=True);h.refine_timer.start(120);self.sync_state()
            return
        if name in DETAIL_KEYS:
            h=self.host
            if h.source is None or h.loading or not math.isfinite(value):return
            i=DETAIL_KEYS[name];spec=DETAIL_SPECS[i]
            value=round(max(spec['low'],min(spec['high'],round(value/spec['step'])*spec['step'])),1)
            if h.recipe.detail[i]==value:return
            values=list(h.recipe.detail);values[i]=value
            h.recipe=replace(h.recipe,detail=values)
            h.last_label=name.replace('detail_','').replace('_',' ').title()+f' {value:g}'
            if not getattr(h,'external_adjusting',False):h.save_timer.start()
            h.request_render(interactive=True);h.refine_timer.start(120);self.sync_state()
            return
        if name in GRADING_KEYS:
            h=self.host
            if h.source is None or h.loading or not math.isfinite(value):return
            i=GRADING_KEYS[name];spec=GRADING_SPECS[i]
            value=max(spec['low'],min(spec['high'],round(value)))
            if h.recipe.grading[i]==value:return
            values=list(h.recipe.grading);values[i]=value
            h.recipe=replace(h.recipe,grading=values)
            h.last_label=name.replace('grade_','').replace('_',' ').title()+f' {value:+g}'
            if not getattr(h,'external_adjusting',False):h.save_timer.start()
            h.request_render(interactive=True);h.refine_timer.start(120);self.sync_state()
            return
        if name in HSL_KEYS:
            h = self.host
            if h.source is None or h.loading or not math.isfinite(value):
                return
            m,c = HSL_KEYS[name]
            value=max(-100,min(100,round(value)))
            if h.recipe.hsl[m][c] == value:
                return
            rows=[list(row) for row in h.recipe.hsl];rows[m][c]=value
            h.recipe=replace(h.recipe,hsl=rows)
            h.last_label=f'{HSL_COLORS[c]} {HSL_MODES[m]} {value:+g}'
            if not getattr(h,'external_adjusting',False): h.save_timer.start()
            h.request_render(interactive=True);h.refine_timer.start(120)
            self.sync_state()
            return
        if name not in CONTROLS or self.host.source is None or self.host.loading:
            return
        low, high, step = CONTROLS[name]
        value = max(low, min(high, round(value / step) * step))
        if value == getattr(self.host.recipe, name):
            return
        self.host.change(name, value)
        self.sync_state()

    @Slot(str, bool)
    def dragging(self, name, active):
        if name in HSL_KEYS or name in GRADING_KEYS or name in DETAIL_KEYS or name in EFFECTS_KEYS or name in CORRECTION_KEYS:
            if active:
                self.host.commit()
                self.host.save_timer.stop()
            self.host.external_adjusting=active
            if not active: self.host.finish_adjustment()
            return
        self.host.adjustments[name].slider.setSliderDown(active)

    @Property('QVariantList', constant=True)
    def hslGroups(self):
        return [dict(title=mode, controls=[dict(key=f'hsl_{mode.lower()}_{color.lower()}',title=color,low=-100,high=100,step=1)
                 for color in HSL_COLORS]) for mode in HSL_MODES]

    @Slot()
    def resetHsl(self):
        h=self.host
        if h.source is None or h.loading or not h.commit(): return
        h.recipe=replace(h.recipe,hsl=Recipe().hsl);h.last_label='Reset HSL / Color'
        h.commit();h.request_render();self.sync_state()

    @Property('QVariantList', constant=True)
    def gradingGroups(self):
        return [dict(title=tone,controls=GRADING_SPECS[i*3:i*3+3]) for i,tone in enumerate(GRADING_TONES)] + [dict(title='Blend',controls=GRADING_SPECS[12:])]

    @Slot()
    def resetGrading(self):
        h=self.host
        if h.source is None or h.loading or not h.commit():return
        h.recipe=replace(h.recipe,grading=Recipe().grading);h.last_label='Reset Color Grading'
        h.commit();h.request_render();self.sync_state()

    @Property('QVariantList', constant=True)
    def detailGroups(self):
        return [dict(title='Sharpening',controls=DETAIL_SPECS[:4]),dict(title='Noise Reduction',controls=DETAIL_SPECS[4:])]

    @Slot()
    def resetDetail(self):
        h=self.host
        if h.source is None or h.loading or not h.commit():return
        h.recipe=replace(h.recipe,detail=Recipe().detail);h.last_label='Reset Detail'
        h.commit();h.request_render();self.sync_state()

    @Property('QVariantList', constant=True)
    def effectsGroups(self):
        return [dict(title='Post-Crop Vignetting',controls=EFFECTS_SPECS[:5]),dict(title='Grain',controls=EFFECTS_SPECS[5:])]

    @Slot(int)
    def setVignetteStyle(self, style):
        h=self.host
        if style not in range(3) or h.source is None or h.loading or not h.commit():return
        h.recipe=replace(h.recipe,vignette_style=style);h.last_label='Vignette '+VIGNETTE_STYLES[style]
        h.commit();h.request_render();self.sync_state()

    @Slot()
    def resetEffects(self):
        h=self.host
        if h.source is None or h.loading or not h.commit():return
        h.recipe=replace(h.recipe,effects=Recipe().effects,vignette_style=0);h.last_label='Reset Effects'
        h.commit();h.request_render();self.sync_state()

    @Slot(str, bool)
    def expand(self, key, expanded):
        self.host.save_group_state(key, expanded)

    @Property('QVariantList', constant=True)
    def correctionPanels(self):
        section=lambda title,controls:dict(title=title,controls=controls)
        return [dict(key='lens_corrections',field='lens',title='LENS CORRECTIONS',
                     sections=[section('Manual',CORRECTION_TABLES['lens'][:3]),section('Channel Alignment',CORRECTION_TABLES['lens'][3:])],
                     note='Manual corrections. Automatic lens profiles and aberration detection are not available yet.'),
                dict(key='transform',field='transform',title='TRANSFORM',sections=[section('Manual Perspective',CORRECTION_TABLES['transform'])],
                     note='Adjust geometry manually. Automatic Upright detection is not available yet. Geometry changes return to Fit.'),
                dict(key='calibration',field='calibration',title='CALIBRATION',
                     sections=[section('Shadows',CORRECTION_TABLES['calibration'][:1])]+[section(c+' Primary',CORRECTION_TABLES['calibration'][1+i*2:3+i*2]) for i,c in enumerate(('Red','Green','Blue'))],
                     note='Working-space color adjustments; not a camera-specific RAW profile.')]

    @Slot(str)
    def resetCorrection(self, field):
        h=self.host
        if field not in CORRECTION_TABLES or h.source is None or h.loading:return
        if self.crop_draft is not None:self.cancelCrop()
        if not h.commit():return
        updates={field:getattr(Recipe(),field)}
        if field=='transform':updates['constrain_crop']=False
        h.recipe=replace(h.recipe,**updates);h.last_label='Reset '+field.title()
        h.commit();h.request_render();self.sync_state()

    @Slot(bool)
    def setConstrainCrop(self, enabled):
        h=self.host
        if h.source is None or h.loading:return
        if self.crop_draft is not None:self.cancelCrop()
        if not h.commit():return
        h.recipe=replace(h.recipe,constrain_crop=enabled);h.last_label='Constrain Crop '+('On' if enabled else 'Off')
        h.commit();h.request_render();self.sync_state()

    @Slot(bool)
    def setWheel(self, enabled):
        try:
            self.host.apply_preferences(replace(self.host.preferences, wheel_adjusts_controls=enabled))
        except OSError as exc:
            self.errorRaised.emit(str(exc))

    @Property('QVariantList', constant=True)
    def toolDefinitions(self):
        return [dict(key=k, title=t) for k, t in (
            ('crop', 'Crop Overlay'), ('spot', 'Spot Removal'), ('red_eye', 'Red Eye Correction'),
            ('graduated', 'Graduated Filter'), ('radial', 'Radial Filter'), ('brush', 'Adjustment Brush'))]

    @Slot(str)
    def activateTool(self, key):
        self._retouch.cancel()
        self._retouch.selected=-1
        if key in ('spot','red_eye') and self.host.before:self.host.toggle_before(False)
        if self.crop_draft is not None:
            self.cancelCrop()
            if key == 'crop':
                return
        if key == 'crop' and self.host.source is not None and not self.host.loading:
            if not self.host.commit():
                return
            if self.host.before:
                self.host.toggle_before(False)
            self.crop_draft = self.host.recipe
            self.host.geometry_override = self.crop_draft
            self.active_tool = key
            self.setFit(True)
            self.cropChanged.emit()
            self.sync_state()
            return
        if key in TOOL_DEFAULTS:
            self.active_tool = '' if self.active_tool == key else key
            self.sync_state()

    @Property('QVariantMap', notify=cropChanged)
    def cropState(self):
        if self.crop_draft is None:
            return {}
        return {**asdict(self.crop_draft), 'crop': list(self.crop_draft.crop)}

    @Slot(float, float, float, float)
    def setCropRect(self, x, y, width, height):
        if self.crop_draft is None:
            return
        x, y = max(0, min(.999, x)), max(0, min(.999, y))
        self.crop_draft = replace(self.crop_draft, crop=(x, y, max(.001, min(1-x, width)), max(.001, min(1-y, height))))
        self.host.geometry_override = self.crop_draft
        self.cropChanged.emit()

    @Slot(str, float)
    def cropGeometry(self, action, value):
        if self.crop_draft is None:
            return
        d = self.crop_draft
        updates = dict(crop=(0, 0, 1, 1))
        if action == 'rotate': updates['rotation'] = (d.rotation + int(value)) % 4
        elif action == 'horizontal': updates['flip_horizontal'] = not d.flip_horizontal
        elif action == 'vertical': updates['flip_vertical'] = not d.flip_vertical
        elif action == 'angle': updates['straighten'] = max(-45, min(45, value))
        elif action == 'reset': updates = {name: getattr(Recipe(), name) for name in FIELDS}
        else: return
        self.crop_draft = replace(d, **updates)
        self.host.geometry_override = self.crop_draft
        self.clear_detail()
        self.setFit(True)
        self.cropChanged.emit()
        self.sync_state()

    @Property('QVariantList', notify=valuesChanged)
    def curvePoints(self):
        return [[list(p) for p in c] for c in self.host.recipe.curves]

    @Property('QVariantList', notify=valuesChanged)
    def curveSamples(self):
        return [curve_table(c)[::16].tolist() for c in self.host.recipe.curves]

    @Slot(int, 'QVariantList', bool)
    def setCurve(self, channel, points, final):
        h = self.host
        if h.source is None or h.loading or not 0 <= channel < 4:
            return
        curves = list(h.recipe.curves)
        curves[channel] = points
        try:
            recipe = replace(h.recipe, curves=curves)
        except (ValueError, TypeError):
            return
        if recipe != h.recipe:
            h.save_timer.stop()
            h.refine_timer.stop()
            h.recipe = recipe
            h.last_label = 'Tone curve — ' + ('RGB','Red','Green','Blue')[channel]
            h.request_render(interactive=not final)
            self.sync_state()
        if final:
            h.commit()
            h.request_render()

    @Slot(int, str)
    def curvePreset(self, channel, preset):
        points = {'Linear': IDENTITY,
                  'Medium Contrast': ((0,0),(.25,.2),(.75,.8),(1,1)),
                  'Strong Contrast': ((0,0),(.25,.13),(.75,.87),(1,1))}.get(preset)
        if points is not None:
            self.host.commit()
            self.setCurve(channel, [list(p) for p in points], True)

    @Slot()
    def beginCurve(self):
        self.host.commit()

    @Slot()
    def applyCrop(self):
        if self.crop_draft is None:
            return
        self.host.recipe = replace(self.host.recipe, **{name: getattr(self.crop_draft, name) for name in FIELDS})
        self.host.last_label = 'Crop and geometry'
        if not self.host.commit():
            return
        self.cancelCrop()
        self.host.sync_controls()

    @Slot()
    def cancelCrop(self):
        self.crop_draft = None
        self.host.geometry_override = None
        self.active_tool = ''
        self.clear_detail()
        self.setFit(True)
        self.cropChanged.emit()
        self.sync_state()

    @Slot(str, str, result=bool)
    def setToolShortcut(self, key, value):
        if key not in TOOL_DEFAULTS:
            return False
        sequence = QKeySequence.fromString(value.strip(), QKeySequence.SequenceFormat.PortableText)
        normalized = sequence.toString(QKeySequence.SequenceFormat.PortableText)
        reserved = {'Space', 'Esc', 'Escape', 'Ctrl+O', 'Ctrl+Z', 'Ctrl+Shift+Z', 'Ctrl+Shift+E', 'Ctrl+0', 'Ctrl+1', '\\'}
        others = [v for k, v in self.host.preferences.tool_shortcuts.items() if k != key]
        if (value.strip() and (sequence.isEmpty() or sequence.count() != 1 or not normalized or normalized.endswith('+'))) or (normalized and (normalized in others or normalized in reserved)):
            self.errorRaised.emit('Choose a single unused shortcut, or leave it blank to disable it.')
            return False
        try:
            self.host.apply_preferences(replace(self.host.preferences,
                tool_shortcuts={**self.host.preferences.tool_shortcuts, key: normalized}))
        except OSError as exc:
            self.errorRaised.emit(str(exc))
            return False
        return True

    @Slot(int)
    def selectHistory(self, row):
        if self.crop_draft is not None:
            self.cancelCrop()
        if 0 <= row < self.host.history_list.count():
            self.host.select_history(self.host.history_list.item(row))

    @Slot(bool)
    def setFit(self, fitted):
        self.host.viewer.fitted = fitted
        if fitted:
            self.host.native_region = None
            self.host.request_render()
        # Zoomed views report their final position via setZoomRegion, then render
        # directly at native resolution. No full-image native pass is needed.

    @Slot(float, float, float)
    def setPreviewDisplay(self, width, height, pixel_ratio):
        self.host.live_display_external = True
        self.host.live_quality.set_display(width, height, pixel_ratio)
        if self.host.native_source is not None:
            # About one preview sample per display pixel, even at 200% zoom.
            self.host.zoom_live_scale = min(1.0, max(.5, .85 * width * pixel_ratio / self.host.display_shape[1]))

    @Slot(str)
    def action(self, name):
        if name in ('undo','redo','reset','before','open','cancel'):
            self._retouch.cancel()
        if self.crop_draft is not None and name == 'export':
            self.applyCrop()
            if self.crop_draft is not None:
                return
        if self.crop_draft is not None and name in ('undo', 'redo', 'reset', 'before', 'open'):
            self.cancelCrop()
        actions = dict(open=self.host.choose_open, export=self.host.choose_export,
                       undo=lambda: self.host.move(-1), redo=lambda: self.host.move(1),
                       reset=self.host.reset, cancel=self.host.cancel_work,
                       before=lambda: self.host.toggle_before(not self.host.before),
                       color=self.host.choose_color_settings)
        if name in actions:
            actions[name]()
            self.sync_state()

    @Slot()
    def close(self):
        self.host.close()
        if self.host.closed:
            self.closeReady.emit()
        elif self.host.close_requested:
            QTimer.singleShot(60, self.close)
