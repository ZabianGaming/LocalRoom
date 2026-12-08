"""Native desktop shell. Workers never touch widgets or the SQLite connection."""
import argparse
from dataclasses import replace
from functools import partial
from pathlib import Path
import sys
import traceback
import hashlib
from time import perf_counter
import numpy as np
from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Qt, Signal, Slot, QStandardPaths, QPointF, QEvent
from PySide6.QtGui import QAction, QColor, QImage, QKeySequence, QPainter, QPainterPath, QPixmap, QTransform, QPen, QIcon
from PySide6.QtWidgets import (QApplication, QDoubleSpinBox, QFileDialog, QGraphicsScene,
    QGraphicsView, QGroupBox, QHBoxLayout, QLabel, QListWidget, QMainWindow, QMessageBox,
    QPushButton, QScrollArea, QSlider, QSplitter, QVBoxLayout, QWidget,
    QAbstractSpinBox, QStyle, QStyleOptionSlider, QDialog, QDialogButtonBox, QCheckBox,
    QToolButton, QStackedWidget, QButtonGroup)
from .catalog import Catalog
from .imaging import decode, preview_source, render, render_region, export_image, CLARITY_RADIUS
from .coordinates import GeometryMap
from .state import CONTROLS, History, Recipe
from .operations import Cancellation, OperationCancelled, MemoryPolicy, DEFAULT_POLICY
from .color import ColorSettings, SRGB_PROFILE, convert_output
from .color_dialog import ColorDialog
from .preferences import Preferences
from .live_preview import LEVELS, LivePreviewQuality
from .photo_cache import PhotoCache, fingerprint
from .geometry import apply_geometry, geometry_key

from .frontend.widgets import Viewer, Histogram, ResetSlider, AdjustmentNumber, Adjustment, AdjustmentGroup
from .frontend.shell import build_frontend

class Signals(QObject):
    done = Signal(object)
    failed = Signal(str)
    progress = Signal(str)

    def __init__(self, parent, done, failed, progress=None):
        super().__init__(parent)
        self.on_done, self.on_failed = done, failed
        self.done.connect(self.deliver, Qt.ConnectionType.QueuedConnection)
        self.failed.connect(self.deliver_error, Qt.ConnectionType.QueuedConnection)
        self.on_progress = progress
        self.progress.connect(self.deliver_progress, Qt.ConnectionType.QueuedConnection)

    @Slot(str)
    def deliver_progress(self, message):
        if self.on_progress:
            self.on_progress(message)

    @Slot(object)
    def deliver(self, value):
        try:
            self.on_done(value)
        finally:
            self.deleteLater()

    @Slot(str)
    def deliver_error(self, message):
        try:
            self.on_failed(message)
        finally:
            self.deleteLater()

class Job(QRunnable):
    def __init__(self, parent, fn, done, failed, progress=None):
        super().__init__()
        self.fn = fn
        self.signals = Signals(parent, done, failed, progress)

    def run(self):
        try:
            result = self.fn()
        except Exception as exc:
            if not isinstance(exc, OperationCancelled):
                traceback.print_exc()
            self.signals.failed.emit(str(exc))
        else:
            self.signals.done.emit(result)

class Window(QMainWindow):
    def __init__(self, catalog_path, policy=DEFAULT_POLICY):
        super().__init__()
        self.setWindowTitle("Localroom · Offline photo editor")
        self.resize(1440, 920)
        self.catalog = Catalog(catalog_path)
        self.thumbnail_cache = Path(catalog_path).with_suffix(".thumbnails")
        self.preferences_path = Path(catalog_path).with_suffix(".preferences.json")
        try:
            self.preferences = Preferences.load(self.preferences_path)
        except (OSError, ValueError):
            self.preferences = Preferences()
        self.color_path = Path(catalog_path).with_suffix(".color.json")
        self.color_warning = ""
        try:
            self.color_settings = ColorSettings.load(self.color_path)
        except (OSError, ValueError) as exc:
            self.color_settings = ColorSettings()
            self.color_warning = str(exc)
        self.active_screen_key = self.screen_key(self.screen())
        self.monitor_profile = self.color_settings.monitors.get(self.active_screen_key, SRGB_PROFILE)
        self.screen_connected = False
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(2)
        self.path = None
        self.source = None
        self.native_source = None
        self.live_source = None
        self.live_sources = {}
        self.live_quality = LivePreviewQuality()
        self.live_display_external = False
        self.photo_cache = PhotoCache(min(256, policy.budget_mib // 4) * 1024 * 1024)
        self.loaded_bundle = None
        self.loaded_key = None
        self.visual_epoch = 0
        self.interactive_pending = False
        self.active_interactive = False
        self.policy = policy
        self.load_cancel = None
        self.render_cancel = None
        self.export_cancel = None
        self.close_requested = False
        self.closed = False
        self.decode_ms = 0
        self.render_ms = 0
        self.history = History()
        self.recipe = Recipe()
        self.before = False
        self.generation = 0
        self.rendering = False
        self.render_pending = False
        self.native_next = False
        self.geometry_override = None
        self.geometry_cache = None
        self.display_shape = (1, 1, 3)
        self.native_region = None
        self.zoom_live_scale = 1.0
        self.region_presenter = None
        self.loading = False
        self.exporting = False
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(400)
        self.save_timer.timeout.connect(self.commit)
        self.render_timer = QTimer(self)
        self.render_timer.setSingleShot(True)
        self.render_timer.setInterval(30)
        self.render_timer.timeout.connect(self.start_render)
        self.refine_timer = QTimer(self)
        self.refine_timer.setSingleShot(True)
        self.refine_timer.timeout.connect(self.finish_adjustment)
        build_frontend(self)
        menus = {name: self.menuBar().addMenu(name) for name in ("File", "Edit", "Develop", "Photo", "Settings", "Tools", "View", "Window", "Help")}
        self.menuBar().setNativeMenuBar(False)
        for menu, text, key, fn in [("File", "Open…", "Ctrl+O", self.choose_open), ("Edit", "Undo", "Ctrl+Z", lambda: self.move(-1)), ("Edit", "Redo", "Ctrl+Shift+Z", lambda: self.move(1)), ("File", "Export…", "Ctrl+Shift+E", self.choose_export), ("Develop", "Original / edited", "\\", self.compare.toggle), ("View", "Fit", "Ctrl+0", self.viewer.fit), ("View", "100%", "Ctrl+1", self.viewer.actual_size), ("Tools", "Cancel work", "Escape", self.cancel_work), ("Edit", "Preferences…", "Ctrl+,", self.choose_preferences), ("Develop", "Reset adjustments", "", self.reset), ("Photo", "Export photo…", "", self.choose_export), ("Settings", "Color management…", "", self.choose_color_settings), ("Window", "Minimize", "", self.showMinimized), ("Help", "About Localroom", "", lambda: QMessageBox.information(self, "Localroom", "Localroom · Offline photo editor\nNon-destructive editing with local catalogs.")), ("File", "Exit", "Alt+F4", self.close)]:
            existing = {("File", "Open…"): self.open_button, ("File", "Export…"): self.export_button,
                        ("Settings", "Color management…"): self.color_button, ("Tools", "Cancel work"): self.cancel_button}
            action = existing.get((menu, text)) or QAction(text, self)
            action.setShortcut(QKeySequence(key))
            if (menu, text) not in existing:
                action.triggered.connect(fn)
            menus[menu].addAction(action)
        self.statusBar().showMessage("Ready · CPU reference renderer · Linear sRGB / float32")

    def error(self, message):
        QMessageBox.warning(self, "Localroom", message)

    def toggle_history_drawer(self, checked):
        self.history_drawer.setVisible(checked)

    def thumbnail_path(self, path):
        source = Path(path)
        try:
            stat = source.stat()
            identity = f"{source.resolve()}:{stat.st_size}:{stat.st_mtime_ns}"
        except OSError:
            identity = str(source)
        return self.thumbnail_cache / (hashlib.sha256(identity.encode()).hexdigest() + ".png")

    def save_thumbnail(self, path, pixels):
        try:
            self.thumbnail_cache.mkdir(parents=True, exist_ok=True)
            h, w = pixels.shape[:2]
            image = QImage(pixels.data, w, h, pixels.strides[0], QImage.Format.Format_RGB888)
            image.save(str(self.thumbnail_path(path)))
        except OSError:
            pass  # Rebuildable cache failure must not interrupt editing.

    def filter_photos(self, query):
        query = query.strip().casefold()
        visible = 0
        for widget in (self.library_list, self.filmstrip, self.recent):
            for index in range(widget.count()):
                item = widget.item(index)
                match = query in item.text().casefold()
                item.setHidden(not match)
                if widget is self.filmstrip and match:
                    visible += 1
        self.photo_count.setText(f"{visible} photo{'s' if visible != 1 else ''}")

    def switch_workspace(self, name):
        self.workspace_buttons[name].setChecked(True)
        self.workspaces.setCurrentIndex(0 if name == "Library" else 1)
        if name == "Library":
            self.commit()
            self.refresh_recent()

    def save_group_state(self, key, expanded):
        groups = {**self.preferences.expanded_groups, key: expanded}
        try:
            self.apply_preferences(replace(self.preferences, expanded_groups=groups))
        except OSError as exc:
            if key in self.adjustment_groups:
                self.adjustment_groups[key].set_expanded(self.preferences.expanded_groups.get(key, True))
            self.error(f"Panel preferences could not be saved: {exc}")

    def apply_preferences(self, preferences):
        preferences.save(self.preferences_path)
        self.preferences = preferences
        for key, group in self.adjustment_groups.items():
            group.set_expanded(preferences.expanded_groups.get(key, True))
        for control in self.adjustments.values():
            control.slider.wheel_enabled = preferences.wheel_adjusts_controls
            control.number.wheel_enabled = preferences.wheel_adjusts_controls

    def choose_preferences(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Preferences")
        layout = QVBoxLayout(dialog)
        wheel = QCheckBox("Use the mouse wheel to adjust hovered sliders and values")
        wheel.setChecked(self.preferences.wheel_adjusts_controls)
        layout.addWidget(wheel)
        layout.addWidget(QLabel("When off, scrolling over adjustment controls scrolls the panel."))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                self.apply_preferences(replace(self.preferences, wheel_adjusts_controls=wheel.isChecked()))
            except OSError as exc:
                self.error(f"Preferences could not be saved: {exc}")

    def finish_adjustment(self):
        if getattr(self, 'external_adjusting', False) or any(control.slider.isSliderDown() for control in self.adjustments.values()):
            self.refine_timer.start(120)
            return
        self.refine_timer.stop()
        self.commit()
        self.request_render()

    @staticmethod
    def screen_key(screen):
        if screen is None:
            return "Default display"
        return " / ".join(part for part in (screen.name(), screen.manufacturer(), screen.model(), screen.serialNumber()) if part) or "Default display"

    def showEvent(self, event):
        super().showEvent(event)
        handle = self.windowHandle()
        if handle and not self.screen_connected:
            handle.screenChanged.connect(lambda screen: self.activate_screen(self.screen_key(screen)))
            self.screen_connected = True
            self.activate_screen(self.screen_key(handle.screen()))

    def activate_screen(self, key):
        self.active_screen_key = key
        profile = self.color_settings.monitors.get(key, SRGB_PROFILE)
        changed = profile != self.monitor_profile
        self.monitor_profile = profile
        self.refresh_color_status()
        if changed and self.source is not None:
            self.request_render()

    def refresh_color_status(self):
        if self.color_warning:
            self.color_status.setText("Color settings need attention · using sRGB")
            self.color_status.setToolTip(self.color_warning)
        else:
            display = "sRGB assumed" if self.monitor_profile == SRGB_PROFILE else self.monitor_profile.description
            self.color_status.setText(f"Display: {display[:30]} · Export: {self.color_settings.output.description[:30]}")
            self.color_status.setToolTip(f"{self.active_screen_key}\nDisplay: {display}\nExport: {self.color_settings.output.description}")
        self.color_button.setToolTip("Assign a monitor ICC profile and choose export color settings")

    def apply_color_settings(self, settings):
        # Persist first: a failed write leaves the active settings unchanged.
        settings.save(self.color_path)
        self.color_settings = settings
        self.color_warning = ""
        self.activate_screen(self.active_screen_key)

    def choose_color_settings(self):
        dialog = ColorDialog(self.color_settings, self.active_screen_key, self)
        if dialog.exec() == ColorDialog.DialogCode.Accepted:
            try:
                self.apply_color_settings(dialog.result_settings())
            except (OSError, ValueError) as exc:
                self.error(f"Color settings were not changed: {exc}")

    def update_busy(self):
        busy = self.loading or self.rendering or self.exporting
        self.cancel_button.setEnabled(busy)
        if self.close_requested and not busy:
            QTimer.singleShot(0, self.close)

    def cancel_work(self):
        self.visual_epoch += 1
        self.refine_timer.stop()
        self.generation += 1
        self.render_pending = False
        self.render_timer.stop()
        for token in (self.load_cancel, self.render_cancel, self.export_cancel):
            if token:
                token.cancel()
        self.statusBar().showMessage("Cancelling… Waiting for any active codec call to return.")

    def refresh_recent(self):
        self.recent.clear()
        self.library_list.clear()
        self.filmstrip.clear()
        for path in self.catalog.recent():
            cached = self.thumbnail_path(path)
            icon = QIcon(str(cached)) if cached.exists() else self.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon)
            for widget in (self.recent, self.library_list, self.filmstrip):
                widget.addItem(Path(path).name)
                item = widget.item(widget.count() - 1)
                item.setToolTip(path)
                if widget is not self.recent:
                    item.setIcon(icon)
                if path == self.path:
                    widget.setCurrentItem(item)
        self.filter_photos(self.search.text())

    def choose_open(self):
        if self.loading:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Open photo", "", "Photos (*.jpg *.jpeg *.png *.tif *.tiff *.webp *.arw *.cr2 *.cr3 *.nef *.nrw *.dng *.raf *.rw2 *.orf *.pef *.srw *.kdc);;All files (*)")
        if path:
            self.open_photo(path)

    def open_photo(self, path):
        if self.loading or not self.commit():
            return
        try:
            key = fingerprint(path)
            history = self.catalog.load(path)
        except Exception as exc:
            self.error(str(exc))
            return
        self.loading = True
        self.visual_epoch += 1
        self.generation += 1
        if self.render_cancel:
            self.render_cancel.cancel()
        token = self.load_cancel = Cancellation()
        self.update_busy()
        self.controls_panel.setEnabled(False)
        self.export_button.setEnabled(False)
        self.open_button.setEnabled(False)
        cached = self.photo_cache.take(key)
        if key == self.loaded_key:
            cached = self.loaded_bundle
        self.statusBar().showMessage(f"{'Loading cached' if cached else 'Decoding'} {Path(path).name}…")
        def work():
            started = perf_counter()
            if cached is not None:
                token.check()
                return (*cached[:3], 0.0, cached[4])
            source = decode(path, cancel=token, policy=self.policy)
            preview = preview_source(source)
            token.check()
            # Build once on the decode worker, never resize during pointer input.
            live = {1400: preview}
            for edge in LEVELS[:-1]:
                token.check()
                live[edge] = preview_source(preview, edge=edge)
            thumbnail = render(preview_source(source, edge=220), Recipe(), cancel=token, policy=self.policy)
            if fingerprint(path) != key:
                raise ValueError("The original changed while it was being decoded. Open it again.")
            return preview, source, live, (perf_counter() - started) * 1000, thumbnail
        def ready(result):
            if token.cancelled:
                failed("Operation cancelled")
                return
            self.loading = False
            self.load_cancel = None
            self.open_button.setEnabled(True)
            if self.loaded_bundle is not None and self.loaded_key != key:
                self.photo_cache.put(self.loaded_key, self.loaded_bundle)
            self.loaded_key, self.loaded_bundle = key, result
            self.path = str(Path(path).resolve())
            self.source, self.native_source, self.live_sources, self.decode_ms, thumbnail = result
            self.live_source = self.live_sources[512]
            self.live_quality.reset()
            self.save_thumbnail(self.path, thumbnail)
            shape = self.native_source.shape
            self.history = history
            self.recipe = history.current
            self.compare.setChecked(False)
            self.before = False
            self.viewer.fitted = True
            self.caption.setText(f"{Path(path).name}    ·    {shape[1]:,} × {shape[0]:,}")
            self.controls_panel.setEnabled(True)
            self.export_button.setEnabled(not self.exporting)
            self.sync_controls()
            self.commit()
            self.refresh_recent()
            self.switch_workspace("Develop")
            self.request_render()
            self.update_busy()
        def failed(message):
            self.loading = False
            self.load_cancel = None
            self.open_button.setEnabled(True)
            self.controls_panel.setEnabled(self.source is not None)
            self.export_button.setEnabled(self.source is not None and not self.exporting)
            self.statusBar().showMessage("Open cancelled" if token.cancelled else "Photo could not be opened")
            if not token.cancelled:
                self.error(message)
            if self.source is not None and not self.close_requested:
                self.request_render()
            else:
                self.render_pending = False
            self.update_busy()
        self.pool.start(Job(self, work, ready, failed))

    def change(self, name, value):
        updates = {name: value}
        if name in ("highlights", "shadows", "whites", "blacks"):
            updates["tone_version"] = 2
        self.recipe = replace(self.recipe, **updates)
        self.last_label = f"{name.title()} {value:+g}"
        self.save_timer.start()
        self.request_render(interactive=True)
        self.refine_timer.start(120)

    def commit(self):
        self.save_timer.stop()
        if self.path:
            self.history.commit(getattr(self, "last_label", "Adjustment"), self.recipe)
            try:
                self.catalog.save(self.path, self.history)
            except Exception as exc:
                self.error(f"Edits could not be saved: {exc}")
                return False
            self.refresh_history()
        return True

    def refresh_history(self):
        self.history_list.clear()
        self.history_list.addItems([entry[0] for entry in self.history.entries])
        self.history_list.setCurrentRow(self.history.cursor)

    def sync_controls(self):
        for name, control in self.adjustments.items():
            control.set_value(getattr(self.recipe, name))
        self.refresh_history()

    def move(self, delta):
        if self.loading or not self.path or not self.commit():
            return
        self.history.move(delta)
        self.recipe = self.history.current
        self.sync_controls()
        self.commit()
        self.request_render()

    def select_history(self, item):
        row = self.history_list.row(item)
        if self.loading or not self.commit():
            return
        self.history.cursor = row
        self.recipe = self.history.current
        self.sync_controls()
        self.commit()
        self.request_render()

    def reset(self):
        if self.source is None or self.loading:
            return
        if not self.commit():
            return
        self.recipe = Recipe()
        self.last_label = "Reset adjustments"
        self.commit()
        self.sync_controls()
        self.request_render()

    def toggle_before(self, checked):
        self.before = checked
        self.compare.setText("Show edited  [\\]" if checked else "Show original  [\\]")
        self.request_render()

    def request_render(self, interactive=False):
        if self.close_requested or self.closed:
            return
        self.generation += 1
        if not interactive:
            self.visual_epoch += 1
        if self.render_cancel and not (interactive and self.active_interactive):
            self.render_cancel.cancel()
        self.interactive_pending = interactive
        self.render_pending = True
        self.native_next = False
        self.render_timer.start(0)

    def start_render(self):
        if self.closed or self.close_requested or self.source is None or self.loading or self.rendering:
            return
        self.rendering = True
        token = self.render_cancel = Cancellation()
        self.update_busy()
        self.render_pending = False
        generation = self.generation
        epoch = self.visual_epoch
        interactive = self.active_interactive = self.interactive_pending
        native = self.native_next and not self.viewer.fitted and not interactive
        region = self.native_region if (native or interactive) and not self.viewer.fitted and self.region_presenter else None
        recipe = Recipe() if self.before else self.recipe
        geometry = (self.geometry_override or recipe) if not self.before else recipe
        uncropped = self.geometry_override is not None and not self.before
        original = self.native_source
        original_preview, original_levels = self.source, self.live_sources
        cache_key = (id(original), geometry_key(geometry, uncropped),geometry.retouches)
        cached = self.geometry_cache if self.geometry_cache and self.geometry_cache[0] == cache_key else None
        selected_level = self.live_quality.select(self.live_sources) if interactive else 1400
        monitor = self.monitor_profile
        presentation_key = (self.path, recipe, self.before, monitor)
        region_scale = self.zoom_live_scale if interactive else 1.0
        def work():
            started = perf_counter()
            mapping=GeometryMap(original.shape)
            if cached:
                _, full, preview, levels, mapping = cached
            elif not geometry.retouches and geometry_key(geometry, uncropped) == geometry_key(Recipe()):
                full, preview, levels = original, original_preview, original_levels
            else:
                full = apply_geometry(original, geometry, uncropped=uncropped, cancel=token,trace=mapping)
                preview = preview_source(full)
                levels = {1400: preview}
                for edge in LEVELS[:-1]:
                    token.check()
                    levels[edge] = preview_source(preview, edge=edge)
            token.check()
            source = full if region is not None or native else (levels[selected_level] if interactive else preview)
            clarity_radius = max(1, round(CLARITY_RADIUS * source.shape[1] / full.shape[1]))
            pixels = (render_region(source, recipe, region, scale=region_scale, cancel=token, policy=self.policy)
                      if region is not None else render(source, recipe, cancel=token, policy=self.policy, clarity_radius=clarity_radius,detail_scale=source.shape[1]/full.shape[1],effect_frame=(full.shape[1],full.shape[0],0,0,full.shape[1]/source.shape[1],full.shape[0]/source.shape[0])))
            display_pixels = convert_output(pixels, monitor, cancel=token, policy=self.policy)
            return pixels, display_pixels, (perf_counter() - started) * 1000, (cache_key, full, preview, levels,mapping), source.shape
        def ready(result):
            pixels, display_pixels, elapsed, prepared, source_shape = result
            shape = prepared[1].shape
            self.rendering = False
            self.render_cancel = None
            if (generation == self.generation or (interactive and epoch == self.visual_epoch)) and not token.cancelled:
                self.geometry_cache = prepared
                self.display_mapping = prepared[4]
                self.display_shape = shape
                self.render_ms = elapsed
                # Fit renders seed the estimate before the first drag, avoiding
                # an unnecessarily expensive first interactive frame.
                if not native and region is None:
                    self.live_quality.observe(elapsed, source_shape)
                if region is not None:
                    self.region_presenter(display_pixels, region, presentation_key)
                else:
                    self.viewer.show_pixels(display_pixels, shape)
                    self.histogram.update_pixels(pixels)
                    dark = np.mean(np.all(pixels == 0, axis=2)) * 100
                    bright = np.mean(np.any(pixels == 255, axis=2)) * 100
                    self.clipping.setText(f"Black {dark:.1f}%    ·    Highlight {bright:.1f}%")
                mode = "Original" if self.before else "Edited"
                resolution = f"Live preview {max(source_shape[:2])} px" if interactive else ("Native resolution" if native else "Fit preview")
                if interactive and region is not None:
                    resolution = f"Live detail {pixels.shape[1]} × {pixels.shape[0]}"
                self.statusBar().showMessage(f"{mode} · {resolution} · Render {elapsed:.0f} ms · Decode {self.decode_ms:.0f} ms")
            elif token.cancelled and not self.render_pending:
                self.statusBar().showMessage("Preview cancelled · Display may show an earlier edit")
            if self.render_pending:
                self.start_render()
            elif (generation == self.generation and not token.cancelled and not native and not interactive
                  and not self.viewer.fitted and (self.region_presenter is None or self.native_region is not None)):
                # Show a quick preview first, then refine after the latest input settles.
                self.native_next = True
                self.render_pending = True
                self.render_timer.start(0 if self.region_presenter else 150)
            self.update_busy()
        def failed(message):
            self.rendering = False
            self.render_cancel = None
            if not token.cancelled:
                self.error(message)
            elif not self.render_pending:
                self.statusBar().showMessage("Preview cancelled · Display may show an earlier edit")
            if self.render_pending:
                self.start_render()
            self.update_busy()
        self.pool.start(Job(self, work, ready, failed))

    def choose_export(self):
        if self.path is None or self.loading or self.exporting or not self.commit():
            return
        source, recipe = self.path, self.recipe
        destination, _ = QFileDialog.getSaveFileName(self, f"Export · {self.color_settings.output.description}", str(Path(source).with_name(Path(source).stem + "-edited.jpg")), "JPEG (*.jpg);;PNG (*.png)")
        if not destination:
            return
        self.start_export(destination, source, recipe)

    def start_export(self, destination, source=None, recipe=None):
        if self.exporting or self.loading or self.path is None:
            return
        source = source or self.path
        recipe = recipe if recipe is not None else self.recipe
        output_profile = self.color_settings.output
        output_intent = self.color_settings.intent
        self.exporting = True
        token = self.export_cancel = Cancellation()
        self.update_busy()
        self.export_button.setEnabled(False)
        protected = self.catalog.recent()
        self.statusBar().showMessage("Exporting full-resolution image…")
        def done(path):
            self.exporting = False
            self.export_cancel = None
            self.export_button.setEnabled(not self.loading)
            self.statusBar().showMessage(f"Exported {path}")
            self.update_busy()
        def failed(message):
            self.exporting = False
            self.export_cancel = None
            self.export_button.setEnabled(not self.loading)
            if not token.cancelled:
                self.error(message)
            else:
                self.statusBar().showMessage("Export cancelled · No output published")
            self.update_busy()
        def progress(message):
            if not token.cancelled:
                self.statusBar().showMessage(f"Export · {message}")
        job = Job(self, None, done, failed, progress)
        job.fn = partial(export_image, source, destination, recipe, protected,
                         cancel=token, policy=self.policy, progress=job.signals.progress.emit,
                         output_profile=output_profile, output_intent=output_intent)
        self.pool.start(job)

    def closeEvent(self, event):
        if self.closed:
            event.accept()
            return
        if self.loading or self.rendering or self.exporting or self.pool.activeThreadCount():
            if not self.commit():
                event.ignore()
                return
            self.close_requested = True
            self.cancel_work()
            QTimer.singleShot(50, self.close)
            event.ignore()
            return
        if not self.commit():
            event.ignore()
            return
        self.render_timer.stop()
        self.refine_timer.stop()
        self.render_pending = False
        self.catalog.close()
        self.closed = True
        event.accept()

from .frontend.theme import STYLE


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("photo", nargs="?")
    parser.add_argument("--catalog", type=Path)
    parser.add_argument("--memory-budget-mib", type=int, default=1024,
                        help="Estimated per-operation memory admission limit (default: 1024 MiB)")
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Localroom")
    app.setOrganizationName("Localroom")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    catalog = args.catalog or Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)) / "catalog.sqlite3"
    try:
        policy = MemoryPolicy(args.memory_budget_mib)
    except ValueError as exc:
        parser.error(str(exc))
    window = Window(catalog, policy)
    window.show()
    if args.photo:
        QTimer.singleShot(0, lambda: window.open_photo(args.photo))
    sys.exit(app.exec())
