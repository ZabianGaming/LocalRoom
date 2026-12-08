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
from localroom.grading import DEFAULT
from test_ui import wait_for

def test_grading_drag_modes_reset_and_reload(tmp_path):
    app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf')
    messages=[];previous=qInstallMessageHandler(lambda t,c,m:messages.append(m))
    b=Bridge(tmp_path/'catalog.db',DEFAULT_POLICY);e=create_engine(b)
    idle=lambda:not b.host.loading and not b.host.rendering and not b.host.render_pending
    def find(item,name):
        if item.objectName()==name:return item
        for child in item.childItems():
            value=find(child,name)
            if value is not None:return value
    try:
        assert e.rootObjects(),messages
        w=e.rootObjects()[0];w.requestActivate()
        path=tmp_path/'photo.png';Image.new('RGB',(900,600),(100,100,100)).save(path)
        b.openPhoto(str(path));wait_for(app,idle)
        b.expand('color_grading',True);QTest.qWait(30)
        scroll=find(w.contentItem(),'editScroll');panel=find(w.contentItem(),'panel_color_grading')
        scroll.setProperty('contentY',panel.mapToItem(scroll,QPointF(0,0)).y()+scroll.property('contentY'));QTest.qWait(30)
        b.adjust('grade_shadows_hue',240);b.host.finish_adjustment();wait_for(app,idle)
        track=find(w.contentItem(),'track_grade_shadows_saturation')
        start=track.mapToScene(QPointF(track.width()*.6,17)).toPoint()
        end=track.mapToScene(QPointF(track.width()*.8,40)).toPoint()
        count=len(b.host.history.entries)
        QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,start);QTest.mouseMove(w,end);QTest.qWait(450)
        assert len(b.host.history.entries)==count
        QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,end);wait_for(app,idle)
        assert 75<=b.host.recipe.grading[1]<=85,messages
        assert len(b.host.history.entries)==count+1
        saved=b.host.recipe
        b.action('undo');wait_for(app,idle);assert b.host.recipe.grading[1]==0
        b.action('redo');wait_for(app,idle);assert b.host.recipe==saved
        mode=find(w.contentItem(),'gradingMode');mode.setProperty('currentIndex',3);QTest.qWait(30)
        assert find(w.contentItem(),'track_grade_global_luminance').isVisible()
        b.adjust('grade_blending',80);b.host.finish_adjustment();wait_for(app,idle)
        blend=find(w.contentItem(),'track_grade_blending');point=blend.mapToScene(QPointF(blend.width()*.5,17)).toPoint()
        QTest.mouseDClick(w,Qt.LeftButton,Qt.NoModifier,point);QTest.qWait(180);wait_for(app,idle)
        assert b.host.recipe.grading[12]==50
        b.resetGrading();wait_for(app,idle);assert b.host.recipe.grading==DEFAULT
        b.action('undo');wait_for(app,idle);saved=b.host.recipe
        mode.setProperty('currentIndex',0);QTest.qWait(30)
        Path('artifacts').mkdir(exist_ok=True);w.grabWindow().save('artifacts/color-grading.png')
        b.expand('color_grading',False)
        assert not [m for m in messages if 'file:///' in m],messages
    finally:
        b.close();wait_for(app,lambda:b.host.closed);delete(e);qInstallMessageHandler(previous)
    reopened=Bridge(tmp_path/'catalog.db',DEFAULT_POLICY)
    try:
        reopened.openPhoto(str(path));wait_for(app,lambda:not reopened.host.loading)
        assert reopened.host.recipe==saved
        assert reopened.session['expanded']['color_grading'] is False
    finally:
        reopened.close();wait_for(app,lambda:reopened.host.closed)
