import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QUICK_BACKEND','software')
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
from test_ui import wait_for


def test_curve_pointer_history_presets_and_reload(tmp_path):
    app=QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf')
    messages=[];previous=qInstallMessageHandler(lambda t,c,m:messages.append(m))
    bridge=Bridge(tmp_path/'catalog.db',DEFAULT_POLICY);engine=create_engine(bridge)
    idle=lambda:not bridge.host.loading and not bridge.host.rendering and not bridge.host.render_pending
    def find(item,name):
        if item.objectName()==name:return item
        for child in item.childItems():
            found=find(child,name)
            if found is not None:return found
    try:
        assert engine.rootObjects(),messages
        window=engine.rootObjects()[0];window.requestActivate()
        path=tmp_path/'photo.png';Image.new('RGB',(900,600),(95,135,180)).save(path)
        bridge.openPhoto(str(path));wait_for(app,idle)
        scroll=find(window.contentItem(),'editScroll')
        mouse=find(window.contentItem(),'toneCurveMouse')
        scroll.setProperty('contentY',max(0,mouse.mapToItem(scroll,QPointF(0,0)).y()+scroll.property('contentY')-40))
        QTest.qWait(50)
        mouse=find(window.contentItem(),'toneCurveMouse')
        point=mouse.mapToScene(QPointF(mouse.width()/2,mouse.height()/2)).toPoint()
        end=point+QPointF(0,-30).toPoint()
        QTest.mousePress(window,Qt.LeftButton,Qt.NoModifier,point)
        QTest.mouseMove(window,end)
        QTest.mouseRelease(window,Qt.LeftButton,Qt.NoModifier,end)
        wait_for(app,idle)
        curve=bridge.host.recipe.curves[0]
        assert len(curve)==3 and curve[1][1]>.6,messages
        bridge.action('undo');wait_for(app,idle)
        assert len(bridge.host.recipe.curves[0])==2
        bridge.action('redo');wait_for(app,idle)
        assert bridge.host.recipe.curves[0]==curve
        QTest.mouseDClick(window,Qt.LeftButton,Qt.NoModifier,end)
        wait_for(app,idle)
        assert len(bridge.host.recipe.curves[0])==2,messages
        bridge.curvePreset(0,'Medium Contrast');wait_for(app,idle)
        bridge.curvePreset(1,'Strong Contrast');wait_for(app,idle)
        assert bridge.host.recipe.curves[0][1]==(.25,.2)
        assert bridge.host.recipe.curves[1][1]==(.25,.13)
        saved=bridge.host.recipe
        QTest.qWait(30)
        Path('artifacts').mkdir(exist_ok=True)
        window.grabWindow().save('artifacts/tone-curve.png')
        bridge.expand('tone_curve',False)
        assert not [m for m in messages if 'file:///' in m],messages
    finally:
        bridge.close();wait_for(app,lambda:bridge.host.closed);delete(engine)
        qInstallMessageHandler(previous)
    reopened=Bridge(tmp_path/'catalog.db',DEFAULT_POLICY)
    try:
        reopened.openPhoto(str(path))
        wait_for(app,lambda:not reopened.host.loading)
        assert reopened.host.recipe==saved
        assert reopened.session['expanded']['tone_curve'] is False
    finally:
        reopened.close();wait_for(app,lambda:reopened.host.closed)
