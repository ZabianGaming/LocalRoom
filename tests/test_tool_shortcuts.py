import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QUICK_BACKEND', 'software')
from PySide6.QtCore import Qt, QObject
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from shiboken6 import delete
from localroom.quick.bridge import Bridge
from localroom.quick.main import create_engine
from localroom.operations import DEFAULT_POLICY
from localroom.preferences import Preferences
from test_ui import wait_for


def test_tool_shortcuts_activate_only_ui_and_persist(tmp_path):
    app = QApplication.instance() or QApplication([])
    bridge = Bridge(tmp_path/'catalog.db', DEFAULT_POLICY)
    engine = create_engine(bridge)
    assert engine.rootObjects()
    window = engine.rootObjects()[0]
    window.requestActivate()
    QTest.qWait(50)
    errors = []
    bridge.errorRaised.connect(errors.append)
    initial = bridge.host.recipe
    try:
        QTest.keyClick(window, Qt.Key.Key_R)
        assert bridge.active_tool == 'crop'
        QTest.keyClick(window, Qt.Key.Key_M, Qt.KeyboardModifier.ShiftModifier)
        assert bridge.active_tool == 'radial'
        bridge.activateTool('radial')
        assert bridge.active_tool == ''
        assert bridge.setToolShortcut('crop', 'Ctrl+R')
        QTest.keyClick(window, Qt.Key.Key_R)
        assert bridge.active_tool == ''
        QTest.keyClick(window, Qt.Key.Key_R, Qt.KeyboardModifier.ControlModifier)
        assert bridge.active_tool == 'crop'
        field = window.findChild(QObject, 'photoFilter')
        assert field is not None
        field.forceActiveFocus()
        QTest.keyClick(window, Qt.Key.Key_Q)
        assert field.property('text').lower() == 'q'
        assert bridge.active_tool == 'crop'  # Typing must not activate tools.
        window.contentItem().forceActiveFocus()
        assert not bridge.setToolShortcut('crop', 'M')
        assert not bridge.setToolShortcut('crop', 'Ctrl+O')
        assert bridge.host.preferences.tool_shortcuts['crop'] == 'Ctrl+R'
        assert bridge.setToolShortcut('red_eye', 'E')
        assert bridge.setToolShortcut('spot', '')
        saved = Preferences.load(bridge.host.preferences_path)
        assert saved.tool_shortcuts['crop'] == 'Ctrl+R'
        assert saved.tool_shortcuts['red_eye'] == 'E'
        assert saved.tool_shortcuts['spot'] == ''
        assert len(errors) == 2
        assert bridge.host.recipe == initial
    finally:
        bridge.close()
        wait_for(app, lambda: bridge.host.closed)
        delete(engine)
