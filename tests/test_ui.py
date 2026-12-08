import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import time
from pathlib import Path
from PIL import Image
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontDatabase
from localroom.app import Window, STYLE

def wait_for(app, predicate):
    deadline = time.monotonic() + 15
    while not predicate() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    assert predicate(), "UI operation did not complete"

def test_open_edit_undo_reopen_and_capture(tmp_path):
    app = QApplication.instance() or QApplication([])
    # The Windows offscreen platform does not enumerate the system font database.
    font = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/segoeui.ttf"
    if font.exists():
        QFontDatabase.addApplicationFont(str(font))
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    source = tmp_path / "test-photo.jpg"
    Image.new("RGB", (1800, 1200), (95, 140, 175)).save(source)
    window = Window(tmp_path / "catalog.db")
    errors = []
    window.error = errors.append
    window.show()
    window.open_photo(str(source))
    wait_for(app, lambda: window.source is not None and not window.loading and not window.rendering and not window.render_pending)
    window.adjustments["exposure"].number.setValue(0.75)
    wait_for(app, lambda: window.history.current.exposure == 0.75 and not window.rendering and not window.render_pending)
    window.move(-1)
    assert window.recipe.exposure == 0
    window.move(1)
    assert window.recipe.exposure == 0.75
    window.compare.setChecked(True)
    wait_for(app, lambda: not window.rendering and not window.render_pending)
    assert window.before
    assert window.viewer.original_display.width() == 1400
    assert window.viewer.item.pixmap().width() < 1400
    assert window.viewer.sceneRect().width() == 1800
    window.viewer.actual_size()
    wait_for(app, lambda: not window.rendering and not window.render_pending)
    assert window.viewer.item.pixmap().width() == 1800
    assert window.viewer.item.transform().m11() == 1
    assert abs(window.viewer.transform().m11() * window.viewer.devicePixelRatioF() - 1) < 1e-6
    window.viewer.fit()
    wait_for(app, lambda: not window.rendering and not window.render_pending)
    assert window.viewer.original_display.width() == 1400
    assert window.viewer.item.pixmap().width() < 1400
    artifact = Path("artifacts")
    artifact.mkdir(exist_ok=True)
    window.grab().save(str(artifact / "ui-smoke.png"))
    wait_for(app, lambda: window.pool.activeThreadCount() == 0)
    window.close()
    reopened = Window(tmp_path / "catalog.db")
    reopened.error = errors.append
    reopened.open_photo(str(source))
    wait_for(app, lambda: reopened.source is not None and not reopened.rendering and not reopened.render_pending)
    assert reopened.recipe.exposure == 0.75
    assert not errors
    wait_for(app, lambda: reopened.pool.activeThreadCount() == 0)
    reopened.close()

def test_cancel_open_keeps_previous_photo_and_close_drains_jobs(tmp_path, monkeypatch):
    from threading import Event
    import localroom.app as module
    app = QApplication.instance() or QApplication([])
    source = tmp_path / "original.jpg"
    Image.new("RGB", (200, 100), "red").save(source)
    window = Window(tmp_path / "catalog.db")
    errors = []
    window.error = errors.append
    window.open_photo(str(source))
    wait_for(app, lambda: window.source is not None and not window.loading and not window.rendering and not window.render_pending)
    other = tmp_path / "other.jpg"
    Image.new("RGB", (200, 100), "blue").save(other)
    original = window.native_source
    entered, release = Event(), Event()
    real_decode = module.decode
    def slow_decode(path, **kwargs):
        entered.set()
        assert release.wait(5)
        return real_decode(path, **kwargs)
    monkeypatch.setattr(module, "decode", slow_decode)
    window.open_photo(str(other))
    wait_for(app, entered.is_set)
    window.cancel_work()
    release.set()
    wait_for(app, lambda: not window.loading and not window.rendering and not window.render_pending)
    assert window.native_source is original
    assert not errors
    entered.clear()
    release.clear()
    window.open_photo(str(other))
    wait_for(app, entered.is_set)
    window.close()
    assert window.close_requested and not window.closed
    release.set()
    wait_for(app, lambda: window.closed)
    assert not errors

def test_background_export_progress_and_result(tmp_path):
    app = QApplication.instance() or QApplication([])
    source = tmp_path / "original.jpg"
    Image.new("RGB", (200, 100), "green").save(source)
    window = Window(tmp_path / "catalog.db")
    errors = []
    window.error = errors.append
    window.open_photo(str(source))
    wait_for(app, lambda: window.source is not None and not window.loading and not window.rendering and not window.render_pending)
    output = tmp_path / "export.png"
    window.start_export(str(output))
    wait_for(app, lambda: not window.exporting)
    assert output.exists() and not errors
    assert "Exported" in window.statusBar().currentMessage()
    wait_for(app, lambda: window.pool.activeThreadCount() == 0)
    window.close()

def test_close_stops_queued_preview(tmp_path):
    app = QApplication.instance() or QApplication([])
    source = tmp_path / "original.jpg"
    Image.new("RGB", (200, 100), "blue").save(source)
    window = Window(tmp_path / "catalog.db")
    errors = []
    window.error = errors.append
    window.open_photo(str(source))
    wait_for(app, lambda: window.source is not None and not window.loading and not window.rendering and not window.render_pending)
    wait_for(app, lambda: window.pool.activeThreadCount() == 0)
    window.request_render()
    assert window.render_timer.isActive()
    window.close()
    assert window.closed and not window.render_timer.isActive()
    window.start_render()
    assert not window.rendering and not errors

def test_monitor_conversion_preserves_histogram_recipe_and_settings(tmp_path):
    import numpy as np
    from PySide6.QtGui import QImage
    from localroom.color import ColorSettings, SRGB_PROFILE, display_p3_profile, convert_output
    from localroom.color_dialog import ColorDialog
    app = QApplication.instance() or QApplication([])
    pixels = np.random.default_rng(12).integers(0, 256, (100, 201, 3), dtype=np.uint8)
    source = tmp_path / "colors.png"
    Image.fromarray(pixels).save(source)
    window = Window(tmp_path / "catalog.db")
    errors = []
    window.error = errors.append
    window.show()
    window.open_photo(str(source))
    wait_for(app, lambda: window.source is not None and not window.rendering and not window.render_pending)
    bins = [b.copy() for b in window.histogram.bins]
    recipe = window.recipe
    screen = window.active_screen_key
    p3 = display_p3_profile()
    window.apply_color_settings(ColorSettings({screen: p3}, p3, 0))
    wait_for(app, lambda: not window.rendering and not window.render_pending)
    image = window.viewer.item.pixmap().toImage().convertToFormat(QImage.Format.Format_RGB888)
    actual = np.frombuffer(image.bits(), dtype=np.uint8).reshape(image.height(), image.bytesPerLine())[:, :image.width() * 3].reshape(image.height(), image.width(), 3)
    np.testing.assert_array_equal(actual, convert_output(pixels, p3))
    for before, after in zip(bins, window.histogram.bins):
        np.testing.assert_array_equal(before, after)
    assert window.recipe == recipe
    window.activate_screen("Unassigned display")
    wait_for(app, lambda: not window.rendering and not window.render_pending)
    assert window.monitor_profile == SRGB_PROFILE
    dialog = ColorDialog(window.color_settings, screen, window)
    assert dialog.result_settings() == window.color_settings
    dialog.show()
    app.processEvents()
    Path("artifacts").mkdir(exist_ok=True)
    dialog.grab().save("artifacts/color-settings.png")
    dialog.reject()
    wait_for(app, lambda: window.pool.activeThreadCount() == 0)
    window.close()
    reopened = Window(tmp_path / "catalog.db")
    assert reopened.color_settings.output == p3
    assert reopened.color_settings.monitors[screen] == p3
    reopened.close()
    assert not errors

def test_export_keeps_profile_snapshot_when_settings_change(tmp_path, monkeypatch):
    from threading import Event
    import localroom.app as module
    from localroom.color import ColorSettings, display_p3_profile
    app = QApplication.instance() or QApplication([])
    source = tmp_path / "original.png"
    Image.new("RGB", (100, 100), "red").save(source)
    window = Window(tmp_path / "catalog.db")
    errors = []
    window.error = errors.append
    window.open_photo(str(source))
    wait_for(app, lambda: window.source is not None and not window.rendering and not window.render_pending)
    p3 = display_p3_profile()
    window.apply_color_settings(ColorSettings(output=p3))
    entered, release = Event(), Event()
    original_export = module.export_image
    def slow_export(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        return original_export(*args, **kwargs)
    monkeypatch.setattr(module, "export_image", slow_export)
    output = tmp_path / "snapshot.png"
    window.start_export(str(output))
    wait_for(app, entered.is_set)
    window.apply_color_settings(ColorSettings())
    release.set()
    wait_for(app, lambda: not window.exporting)
    with Image.open(output) as result:
        assert result.info["icc_profile"] == p3.data
    wait_for(app, lambda: window.pool.activeThreadCount() == 0)
    window.close()
    assert not errors
