import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QUICK_BACKEND', 'software')
from pathlib import Path
from PIL import Image
from PySide6.QtCore import QPointF, Qt, qInstallMessageHandler
from PySide6.QtTest import QTest
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication
from shiboken6 import delete
from localroom.quick.bridge import Bridge
from localroom.quick.main import create_engine
from localroom.operations import DEFAULT_POLICY
from localroom.geometry import apply_geometry
from test_ui import wait_for


def test_crop_gestures_apply_cancel_undo_and_reload(tmp_path):
    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf')
    messages=[]
    previous=qInstallMessageHandler(lambda t,c,m: messages.append(m))
    bridge=Bridge(tmp_path/'catalog.db', DEFAULT_POLICY)
    engine=create_engine(bridge)
    def find(item, name):
        if item.objectName()==name: return item
        for child in item.childItems():
            result=find(child,name)
            if result is not None: return result
    idle=lambda: not bridge.host.loading and not bridge.host.rendering and not bridge.host.render_pending
    try:
        assert engine.rootObjects(), messages
        window=engine.rootObjects()[0]
        window.requestActivate()
        path=tmp_path/'photo.png'
        Image.new('RGB',(1200,800),(90,140,190)).save(path)
        bridge.openPhoto(str(path)); wait_for(app,idle)
        original=bridge.host.recipe
        bridge.activateTool('crop'); wait_for(app,idle)
        QTest.qWait(50)
        mouse=find(window.contentItem(),'cropMouse')
        assert mouse.isVisible()
        start=mouse.mapToScene(QPointF(mouse.width()-11,mouse.height()-11)).toPoint()
        end=mouse.mapToScene(QPointF(mouse.width()*.75,mouse.height()*.75)).toPoint()
        QTest.mousePress(window,Qt.LeftButton,Qt.NoModifier,start)
        QTest.qWait(20)
        assert mouse.property('pressed'), messages
        QTest.mouseMove(window,end)
        QTest.mouseRelease(window,Qt.LeftButton,Qt.NoModifier,end)
        assert .73 < bridge.crop_draft.crop[2] < .77, (messages, start, end, mouse.width(), mouse.height())
        assert bridge.host.recipe==original
        bridge.applyCrop(); wait_for(app,idle)
        saved=bridge.host.recipe
        expected=apply_geometry(bridge.host.native_source,saved)
        assert tuple(bridge.dimensions)==(expected.shape[1],expected.shape[0])
        assert not mouse.isVisible()
        bridge.action('undo'); wait_for(app,idle)
        assert bridge.host.recipe==original
        bridge.action('redo'); wait_for(app,idle)
        assert bridge.host.recipe==saved
        bridge.action('before'); wait_for(app,idle)
        assert tuple(bridge.dimensions)==(1200,800)
        bridge.action('before'); wait_for(app,idle)
        bridge.activateTool('crop'); wait_for(app,idle)
        assert tuple(bridge.dimensions)==(1200,800)
        bridge.cropGeometry('rotate',1); wait_for(app,idle)
        assert tuple(bridge.dimensions)==(800,1200)
        controls=find(window.contentItem(),'cropControls')
        controls.setProperty('horizon',True)
        QTest.qWait(30)
        start=mouse.mapToScene(QPointF(mouse.width()*.2,mouse.height()*.4)).toPoint()
        end=mouse.mapToScene(QPointF(mouse.width()*.8,mouse.height()*.45)).toPoint()
        QTest.mousePress(window,Qt.LeftButton,Qt.NoModifier,start)
        QTest.mouseMove(window,end)
        QTest.mouseRelease(window,Qt.LeftButton,Qt.NoModifier,end)
        wait_for(app,idle)
        assert -10 < bridge.crop_draft.straighten < -1
        bridge.cancelCrop(); wait_for(app,idle)
        assert bridge.host.recipe==saved
        bridge.activateTool('crop'); wait_for(app,idle)
        bridge.cropGeometry('angle',8); wait_for(app,idle)
        bridge.setCropRect(.1,.1,.8,.8)
        bridge.applyCrop(); wait_for(app,idle)
        saved=bridge.host.recipe
        assert saved.straighten==8
        assert not [m for m in messages if 'file:///' in m], messages
        Path('artifacts').mkdir(exist_ok=True)
        bridge.activateTool('crop'); wait_for(app,idle)
        window.grabWindow().save('artifacts/crop-ui.png')
        bridge.cancelCrop(); wait_for(app,idle)
    finally:
        bridge.close(); wait_for(app,lambda:bridge.host.closed)
        delete(engine)
        qInstallMessageHandler(previous)
    reopened=Bridge(tmp_path/'catalog.db',DEFAULT_POLICY)
    try:
        reopened.openPhoto(str(path))
        wait_for(app,lambda:not reopened.host.loading and not reopened.host.rendering and not reopened.host.render_pending)
        assert reopened.host.recipe==saved
    finally:
        reopened.close(); wait_for(app,lambda:reopened.host.closed)
