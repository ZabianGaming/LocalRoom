import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QUICK_BACKEND','software')
from pathlib import Path
from PIL import Image
from PySide6.QtCore import Qt, QPointF, qInstallMessageHandler
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from shiboken6 import delete
from localroom.quick.bridge import Bridge
from localroom.quick.main import create_engine
from localroom.operations import DEFAULT_POLICY
from test_ui import wait_for

def test_hsl_drag_history_reset_and_reopen(tmp_path):
    app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf')
    messages=[];previous=qInstallMessageHandler(lambda t,c,m:messages.append(m))
    b=Bridge(tmp_path/'catalog.db',DEFAULT_POLICY);e=create_engine(b)
    def idle():return not b.host.loading and not b.host.rendering and not b.host.render_pending
    def find(item,name):
        if item.objectName()==name:return item
        for child in item.childItems():
            result=find(child,name)
            if result is not None:return result
    try:
        assert e.rootObjects(),messages
        w=e.rootObjects()[0];w.requestActivate()
        path=tmp_path/'photo.png';Image.new('RGB',(1000,600),(190,70,60)).save(path)
        b.openPhoto(str(path));wait_for(app,idle)
        b.expand('hsl_color',True);QTest.qWait(30)
        scroll=find(w.contentItem(),'editScroll');panel=find(w.contentItem(),'panel_hsl_color')
        scroll.setProperty('contentY',panel.mapToItem(scroll,QPointF(0,0)).y()+scroll.property('contentY'))
        QTest.qWait(30)
        track=find(w.contentItem(),'track_hsl_hue_red')
        start=track.mapToScene(QPointF(track.width()*.7,track.height()/2)).toPoint()
        end=track.mapToScene(QPointF(track.width()*.8,track.height()/2+40)).toPoint()
        count=len(b.host.history.entries)
        QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,start)
        QTest.mouseMove(w,end)
        assert b.host.external_adjusting
        QTest.qWait(450)
        assert len(b.host.history.entries)==count
        QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,end);wait_for(app,idle)
        assert 55<=b.host.recipe.hsl[0][0]<=65,messages
        assert len(b.host.history.entries)==count+1
        saved=b.host.recipe
        b.action('undo');wait_for(app,idle);assert b.host.recipe.hsl[0][0]==0
        b.action('redo');wait_for(app,idle);assert b.host.recipe==saved
        mode=find(w.contentItem(),'hslMode');mode.setProperty('currentIndex',1);QTest.qWait(30)
        saturation=find(w.contentItem(),'track_hsl_saturation_red')
        assert saturation.isVisible()
        point=saturation.mapToScene(QPointF(saturation.width()*.25,saturation.height()/2)).toPoint()
        QTest.mouseClick(w,Qt.LeftButton,Qt.NoModifier,point);wait_for(app,idle)
        assert -55<=b.host.recipe.hsl[1][0]<=-45
        b.resetHsl();wait_for(app,idle);assert not any(v for row in b.host.recipe.hsl for v in row)
        b.action('undo');wait_for(app,idle);saved=b.host.recipe
        QTest.qWait(30);Path('artifacts').mkdir(exist_ok=True);w.grabWindow().save('artifacts/hsl-panel.png')
        b.expand('hsl_color',False)
        assert not [m for m in messages if 'file:///' in m],messages
    finally:
        b.close();wait_for(app,lambda:b.host.closed);delete(e);qInstallMessageHandler(previous)
    reopened=Bridge(tmp_path/'catalog.db',DEFAULT_POLICY)
    try:
        reopened.openPhoto(str(path));wait_for(app,lambda:not reopened.host.loading)
        assert reopened.host.recipe==saved
        assert reopened.session['expanded']['hsl_color'] is False
    finally:
        reopened.close();wait_for(app,lambda:reopened.host.closed)
