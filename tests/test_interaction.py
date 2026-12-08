import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import json
from dataclasses import asdict
import numpy as np
from PIL import Image
from PySide6.QtCore import Qt, QPoint, QPointF
from PySide6.QtGui import QWheelEvent, QImage
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from localroom.app import Window, Viewer, STYLE
from localroom.app import ResetSlider
from localroom.preferences import Preferences
from localroom.state import Recipe, History
from localroom.imaging import process
from test_ui import wait_for

def wheel(widget, delta=-120):
    point = widget.rect().center()
    event = QWheelEvent(QPointF(point), QPointF(widget.mapToGlobal(point)), QPoint(), QPoint(0, delta),
                        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(widget, event)

def test_generous_slider_track_jump_drag_and_wheel_preference(tmp_path):
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    window = Window(tmp_path / "catalog.db")
    window.resize(1100, 500)
    window.show()
    window.controls_panel.setEnabled(True)
    app.processEvents()
    control = window.adjustments["exposure"]
    slider = control.slider
    # Click far above the two-pixel track, inside the generous hit area.
    QTest.mousePress(slider, Qt.MouseButton.LeftButton, pos=QPoint(round(slider.width() * .75), 2))
    assert slider.isSliderDown()
    assert 1.8 < control.number.value() < 3.2
    QTest.mouseMove(slider, QPoint(slider.width() - 1, slider.height() - 2))
    assert control.number.value() == 5
    QTest.mouseRelease(slider, Qt.MouseButton.LeftButton)
    scroll = window.adjustment_scroll.verticalScrollBar()
    scroll.setValue(0)
    before = slider.value()
    wheel(slider)
    assert slider.value() == before
    assert scroll.value() > 0
    scroll.setValue(0)
    wheel(control.number)
    assert control.number.value() == 5
    assert scroll.value() > 0
    scroll.setValue(0)
    wheel(control.number.lineEdit())
    assert control.number.value() == 5 and scroll.value() > 0
    window.apply_preferences(Preferences(True))
    wheel(slider)
    assert slider.value() < before
    value = control.number.value()
    wheel(control.number)
    assert control.number.value() < value
    assert "Edit" in [a.text() for a in window.menuBar().actions()]
    edit = next(a.menu() for a in window.menuBar().actions() if a.text() == "Edit")
    assert any(a.text() == "Preferences…" for a in edit.actions())
    window.close()
    reopened = Window(tmp_path / "catalog.db")
    assert reopened.preferences.wheel_adjusts_controls
    assert reopened.adjustments["exposure"].slider.wheel_enabled
    reopened.close()

def test_zoom_averages_high_frequency_pixels_and_restores_native():
    app = QApplication.instance() or QApplication([])
    checker = ((np.indices((512, 512)).sum(axis=0) % 2) * 255).astype(np.uint8)
    pixels = np.repeat(checker[:, :, None], 3, axis=2)
    viewer = Viewer()
    viewer.resize(140, 140)
    viewer.show()
    app.processEvents()
    viewer.fitted = False
    viewer.resetTransform()
    viewer.scale(.25 / viewer.devicePixelRatioF(), .25 / viewer.devicePixelRatioF())
    viewer.show_pixels(pixels)
    reduced = viewer.item.pixmap().toImage().convertToFormat(QImage.Format.Format_RGB888)
    data = np.frombuffer(reduced.bits(), dtype=np.uint8).reshape(128, reduced.bytesPerLine())[:, :128 * 3]
    assert np.abs(data.astype(int) - 127.5).max() <= 1
    viewer.actual_size()
    assert viewer.item.pixmap().width() == 512
    restored = viewer.item.pixmap().toImage().convertToFormat(QImage.Format.Format_RGB888)
    np.testing.assert_array_equal(np.frombuffer(restored.bits(), dtype=np.uint8).reshape(512, 512, 3), pixels)
    viewer.close()

def test_expanded_tone_extremes_and_legacy_history():
    for name, level in [("shadows", .1), ("blacks", .05), ("highlights", .8), ("whites", .95)]:
        source = np.full((3, 3, 3), level, dtype=np.float32)
        for value in (-100, 100):
            legacy = process(source, Recipe(tone_version=1, **{name: value}))[0, 0, 0]
            expanded = process(source, Recipe(tone_version=2, **{name: value}))[0, 0, 0]
            assert expanded < legacy if value < 0 else expanded > legacy
    original = asdict(Recipe(shadows=70, highlights=-80))
    original.pop("tone_version")
    history = History.loads(json.dumps({"schema": 1, "cursor": 0, "entries": [["Legacy", original]]}))
    assert history.current.tone_version == 1
    assert History.loads(history.dumps()).current == history.current

def test_preview_updates_while_slider_is_still_held(tmp_path):
    app = QApplication.instance() or QApplication([])
    source = tmp_path / "source.png"
    Image.new("RGB", (1800, 1200), (80, 90, 100)).save(source)
    window = Window(tmp_path / "catalog.db")
    window.open_photo(str(source))
    wait_for(app, lambda: window.source is not None and not window.render_pending and not window.rendering)
    frames = []
    original_show = window.viewer.show_pixels
    def capture(pixels, shape):
        frames.append(pixels[0, 0, 0])
        original_show(pixels, shape)
    window.viewer.show_pixels = capture
    slider = window.adjustments["exposure"].slider
    slider.setSliderDown(True)
    for value in (10, 20, 30):
        count = len(frames)
        slider.setValue(value)
        wait_for(app, lambda: len(frames) > count)
        assert slider.isSliderDown()
        assert window.recipe.exposure == value * .05
    assert len(set(frames)) == 3
    slider.setSliderDown(False)
    wait_for(app, lambda: not window.render_pending and not window.rendering and not window.refine_timer.isActive())
    assert window.history.current.exposure == 1.5
    window.close()

def test_slider_highlight_runs_from_zero_in_both_directions():
    app = QApplication.instance() or QApplication([])
    slider = ResetSlider(Qt.Orientation.Horizontal)
    slider.setRange(-100, 100)
    slider.resize(210, 32)
    slider.show()
    app.processEvents()
    slider.setValue(70)
    positive = slider.grab().toImage()
    assert positive.pixelColor(140, 16).red() > positive.pixelColor(60, 16).red() + 50
    slider.setValue(-70)
    negative = slider.grab().toImage()
    assert negative.pixelColor(60, 16).red() > negative.pixelColor(140, 16).red() + 50
    slider.setValue(0)
    neutral = slider.grab().toImage()
    assert neutral.pixelColor(60, 16) == neutral.pixelColor(140, 16)
    slider.close()

def test_collapsible_groups_persist_and_tabs_preserve_develop_state(tmp_path):
    from dataclasses import replace
    app = QApplication.instance() or QApplication([])
    source = tmp_path / "source.png"
    Image.new("RGB", (300, 200), "gray").save(source)
    path = tmp_path / "catalog.db"
    window = Window(path)
    window.show()
    assert window.workspace_buttons["Develop"].isChecked()
    window.open_photo(str(source))
    wait_for(app, lambda: window.source is not None and not window.render_pending and not window.rendering)
    group = window.adjustment_groups["light"]
    QTest.mouseClick(group.header, Qt.MouseButton.LeftButton)
    assert group.body.isHidden() and group.header.arrowType() == Qt.ArrowType.RightArrow
    assert window.preferences.expanded_groups["light"] is False
    window.apply_preferences(replace(window.preferences, wheel_adjusts_controls=True))
    assert group.body.isHidden()
    window.switch_workspace("Library")
    assert window.workspaces.currentIndex() == 0
    assert window.workspace_buttons["Library"].isChecked()
    assert window.library_list.count() == 1
    window.library_list.itemActivated.emit(window.library_list.item(0))
    wait_for(app, lambda: not window.loading and not window.render_pending and not window.rendering)
    assert window.workspace_buttons["Develop"].isChecked()
    assert group.body.isHidden()
    wait_for(app, lambda: window.pool.activeThreadCount() == 0)
    window.close()
    reopened = Window(path)
    assert reopened.adjustment_groups["light"].body.isHidden()
    assert reopened.adjustment_groups["white_balance"].header.isChecked()
    assert reopened.preferences.wheel_adjusts_controls
    reopened.close()

def test_old_preferences_default_to_expanded_groups(tmp_path):
    path = tmp_path / "prefs.json"
    path.write_text('{"schema":1,"wheel_adjusts_controls":true}', encoding="utf-8")
    prefs = Preferences.load(path)
    assert prefs.wheel_adjusts_controls and prefs.expanded_groups == {}
