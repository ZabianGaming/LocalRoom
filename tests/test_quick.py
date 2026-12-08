import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QUICK_BACKEND', 'software')
from pathlib import Path
from PIL import Image
from PySide6.QtCore import qInstallMessageHandler, QObject, QPointF, Qt, QMetaObject, Q_ARG
from PySide6.QtTest import QTest
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication
from shiboken6 import delete
from localroom.quick.bridge import Bridge
from localroom.quick.main import create_engine
from localroom.operations import DEFAULT_POLICY
from test_ui import wait_for


def test_quick_load_edit_export_and_reopen(tmp_path):
    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    font = Path('C:/Windows/Fonts/segoeui.ttf')
    if font.exists():
        QFontDatabase.addApplicationFont(str(font))
    messages = []
    previous = qInstallMessageHandler(lambda kind, context, message: messages.append(message))
    bridge = Bridge(tmp_path / 'catalog.db', DEFAULT_POLICY)
    errors = []
    bridge.errorRaised.connect(errors.append)
    engine = create_engine(bridge)
    try:
        assert engine.rootObjects(), messages
        window = engine.rootObjects()[0]
        source = tmp_path / 'photo.png'
        Image.new('RGB', (1800, 1200), (75, 135, 180)).save(source)
        bridge.openPhoto(str(source))
        idle = lambda: not bridge.host.loading and not bridge.host.rendering and not bridge.host.render_pending
        wait_for(app, idle)
        assert bridge.state['hasPhoto'] and bridge.revision > 0
        def find_item(item, name):
            if item.objectName() == name:
                return item
            for child in item.childItems():
                found = find_item(child, name)
                if found is not None:
                    return found
        app.processEvents()
        image_mouse = find_item(window.contentItem(), 'imageMouse')
        viewport = find_item(window.contentItem(), 'photoViewport')
        image_point = image_mouse.mapToScene(QPointF(image_mouse.width() * .65, image_mouse.height() * .5)).toPoint()
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, image_point)
        app.processEvents()
        assert not window.property('fitting')
        wait_for(app, lambda: bool(bridge.detail) and not bridge.host.rendering)
        assert viewport.property('contentX') > 0
        assert bridge.detail['width'] < bridge.host.native_source.shape[1]
        assert bridge.provider.frame.width() == 1400
        normal_pan = viewport.mapToScene(QPointF(viewport.width()/2, viewport.height()/2)).toPoint()
        normal_x = viewport.property('contentX')
        QTest.mousePress(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, normal_pan)
        QTest.mouseMove(window, normal_pan + QPointF(-25, 0).toPoint())
        QTest.mouseRelease(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, normal_pan + QPointF(-25, 0).toPoint())
        assert not window.property('fitting')
        assert viewport.property('contentX') > normal_x
        assert image_mouse.property('cursorMode') == 'hand'
        QTest.keyPress(window, Qt.Key.Key_Space)
        assert bridge.spaceHeld
        pan_point = viewport.mapToScene(QPointF(viewport.width() / 2, viewport.height() / 2)).toPoint()
        old_x = viewport.property('contentX')
        QTest.mousePress(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pan_point)
        QTest.mouseMove(window, pan_point + QPointF(-40, 0).toPoint())
        QTest.mouseRelease(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pan_point + QPointF(-40, 0).toPoint())
        assert viewport.property('contentX') > old_x
        QTest.keyRelease(window, Qt.Key.Key_Space)
        assert not bridge.spaceHeld
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pan_point)
        assert window.property('fitting')
        assert not bridge.detail
        zoom_menu = find_item(window.contentItem(), 'zoomMenu')
        assert zoom_menu.property('displayText').startswith('Fit (')
        QMetaObject.invokeMethod(window, 'setZoom', Q_ARG('QVariant', .5), Q_ARG('QVariant', .5), Q_ARG('QVariant', .5))
        assert zoom_menu.property('displayText') == '50%'
        QMetaObject.invokeMethod(window, 'fit')
        assert zoom_menu.property('displayText').startswith('Fit (')
        wait_for(app, idle)
        track = find_item(window.contentItem(), 'track_exposure')
        assert track is not None
        point = track.mapToScene(QPointF(track.width() * 0.75, 5)).toPoint()
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
        assert abs(bridge.state['values']['exposure'] - 2.5) <= 0.05
        QTest.mousePress(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
        far_point = track.mapToScene(QPointF(track.width() * .8, 100)).toPoint()
        QTest.mouseMove(window, far_point)
        assert bridge.host.adjustments['exposure'].slider.isSliderDown()
        assert abs(bridge.values['exposure'] - 3) <= .051
        QTest.mouseMove(window, viewport.mapToScene(QPointF(20, 20)).toPoint())
        assert not bridge.host.adjustments['exposure'].slider.isSliderDown()
        QTest.mouseRelease(window, Qt.MouseButton.LeftButton)
        bridge.action('reset')
        wait_for(app, idle)
        # First-frame quality assertion must not depend on machine load during
        # the preceding zoom/native render test. Adaptation has separate tests.
        bridge.host.live_quality.reset()
        bridge.dragging('exposure', True)
        notifications = []
        bridge.changed.connect(lambda: notifications.append('session'))
        bridge.histogramChanged.connect(lambda: notifications.append('histogram'))
        bridge.historyChanged.connect(lambda: notifications.append('history'))
        bridge.valuesChanged.connect(lambda: notifications.append('values'))
        bridge.adjust('exposure', 1.25)
        assert bridge.state['values']['exposure'] == 1.25
        # Synchronous input must not invalidate unrelated models or histogram.
        assert notifications == ['values']
        generation = bridge.host.generation
        bridge.adjust('exposure', 1.251)  # Same snapped position: no work.
        assert bridge.host.generation == generation
        assert notifications == ['values']
        revision = bridge.revision
        wait_for(app, lambda: bridge.revision > revision)
        assert bridge.host.adjustments['exposure'].slider.isSliderDown()
        assert bridge.provider.frame.width() > 512
        assert bridge.host.live_quality.display_edge > 512
        bridge.dragging('exposure', False)
        assert bridge.host.generation == generation + 1  # One refinement, not two.
        wait_for(app, idle)
        bridge.action('undo')
        assert bridge.state['values']['exposure'] == 0
        bridge.action('redo')
        assert bridge.state['values']['exposure'] == 1.25
        bridge.expand('light', False)
        bridge.setWheel(True)
        bridge.setWorkspace('Library')
        app.processEvents()
        bridge.setWorkspace('Develop')
        bridge.action('before')
        assert bridge.state['before']
        bridge.action('before')
        bridge.setFit(False)
        window.setProperty('fitting', False)
        bridge.setZoomRegion(200, 150, 600, 400)
        wait_for(app, lambda: bool(bridge.detail))
        wait_for(app, idle)
        assert bridge.provider.detail.width() < 1800
        destination = tmp_path / 'export.png'
        bridge.host.start_export(str(destination))
        wait_for(app, lambda: not bridge.host.exporting)
        assert destination.exists()
        bridge.expand('light', True)
        edit_scroll = find_item(window.contentItem(), 'editScroll')
        QMetaObject.invokeMethod(edit_scroll, 'flick', Q_ARG(float, 0), Q_ARG(float, -8000))
        for _ in range(12):
            QTest.qWait(15)
            assert 0 <= edit_scroll.property('contentY') <= max(0, edit_scroll.property('contentHeight') - edit_scroll.height()) + .1
        presence = find_item(window.contentItem(), 'group_PRESENCE')
        assert presence is not None
        for _ in range(10):
            app.processEvents()
        capture = window.grabWindow()
        assert not capture.isNull()
        Path('artifacts').mkdir(exist_ok=True)
        capture.save('artifacts/quick-develop.png')
        bridge.expand('light', False)
        assert not errors
        assert not [m for m in messages if 'file:///' in m or 'failed to load' in m], messages
    finally:
        bridge.close()
        wait_for(app, lambda: bridge.host.closed)
        delete(engine)
        qInstallMessageHandler(previous)
    reopened = Bridge(tmp_path / 'catalog.db', DEFAULT_POLICY)
    assert reopened.state['expanded']['light'] is False
    assert reopened.state['wheel'] is True
    reopened.openPhoto(str(source))
    wait_for(app, lambda: not reopened.host.loading)
    assert reopened.state['values']['exposure'] == 1.25
    reopened.close()
    wait_for(app, lambda: reopened.host.closed)
