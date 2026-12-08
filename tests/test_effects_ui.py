import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QUICK_BACKEND','software')
from pathlib import Path
from PIL import Image
from PySide6.QtCore import QPointF,Qt,qInstallMessageHandler
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from shiboken6 import delete
from localroom.quick.bridge import Bridge
from localroom.quick.main import create_engine
from localroom.operations import DEFAULT_POLICY
from localroom.effects import DEFAULT
from test_ui import wait_for

def test_effects_drag_style_reset_and_reload(tmp_path):
    app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf')
    messages=[];previous=qInstallMessageHandler(lambda t,c,m:messages.append(m))
    b=Bridge(tmp_path/'catalog.db',DEFAULT_POLICY);e=create_engine(b)
    idle=lambda:not b.host.loading and not b.host.rendering and not b.host.render_pending
    def find(item,name):
        if item.objectName()==name:return item
        for child in item.childItems():
            result=find(child,name)
            if result is not None:return result
    try:
        assert e.rootObjects(),messages
        w=e.rootObjects()[0];w.requestActivate()
        path=tmp_path/'photo.png';Image.new('RGB',(600,400),(130,160,180)).save(path)
        b.openPhoto(str(path));wait_for(app,idle)
        b.expand('effects',True);QTest.qWait(30)
        scroll=find(w.contentItem(),'editScroll');panel=find(w.contentItem(),'panel_effects')
        scroll.setProperty('contentY',panel.mapToItem(scroll,QPointF(0,0)).y()+scroll.property('contentY'));QTest.qWait(30)
        track=find(w.contentItem(),'track_effect_vignette_amount')
        start=track.mapToScene(QPointF(track.width()*.3,17)).toPoint()
        end=track.mapToScene(QPointF(track.width()*.15,45)).toPoint()
        count=len(b.host.history.entries)
        QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,start);QTest.mouseMove(w,end);QTest.qWait(450)
        assert len(b.host.history.entries)==count
        QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,end);wait_for(app,idle)
        assert -75<=b.host.recipe.effects[0]<=-65,messages
        assert len(b.host.history.entries)==count+1
        highlights=find(w.contentItem(),'track_effect_vignette_highlights')
        assert highlights.isEnabled()
        b.setVignetteStyle(2);wait_for(app,idle)
        assert not highlights.isEnabled()
        b.action('undo');wait_for(app,idle);assert highlights.isEnabled()
        b.adjust('effect_grain_amount',45);b.host.finish_adjustment();wait_for(app,idle)
        saved=b.host.recipe
        b.resetEffects();wait_for(app,idle);assert b.host.recipe.effects==DEFAULT
        b.action('undo');wait_for(app,idle);assert b.host.recipe==saved
        QTest.qWait(30);Path('artifacts').mkdir(exist_ok=True);w.grabWindow().save('artifacts/effects-active.png')
        b.expand('effects',False)
        assert not [m for m in messages if 'file:///' in m],messages
    finally:
        b.close();wait_for(app,lambda:b.host.closed);delete(e);qInstallMessageHandler(previous)
    reopened=Bridge(tmp_path/'catalog.db',DEFAULT_POLICY)
    try:
        reopened.openPhoto(str(path));wait_for(app,lambda:not reopened.host.loading)
        assert reopened.host.recipe==saved
        assert reopened.session['expanded']['effects'] is False
    finally:
        reopened.close();wait_for(app,lambda:reopened.host.closed)
