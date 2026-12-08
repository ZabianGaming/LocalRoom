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
from localroom.state import Recipe
from localroom.geometry import apply_geometry
from test_ui import wait_for

def test_correction_ui_drag_reset_before_and_reopen(tmp_path):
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
        path=tmp_path/'photo.png';Image.new('RGB',(600,400),(110,150,180)).save(path)
        b.openPhoto(str(path));wait_for(app,idle)
        scroll=find(w.contentItem(),'editScroll')
        for key in ('lens_corrections','transform','calibration'):b.expand(key,True)
        QTest.qWait(30)
        panel=find(w.contentItem(),'panel_transform')
        scroll.setProperty('contentY',panel.mapToItem(scroll,QPointF(0,0)).y()+scroll.property('contentY'));QTest.qWait(30)
        track=find(w.contentItem(),'track_transform_vertical')
        start=track.mapToScene(QPointF(track.width()*.6,17)).toPoint();end=track.mapToScene(QPointF(track.width()*.7,45)).toPoint()
        count=len(b.host.history.entries)
        QTest.mousePress(w,Qt.LeftButton,Qt.NoModifier,start);QTest.mouseMove(w,end);QTest.qWait(450)
        assert len(b.host.history.entries)==count
        QTest.mouseRelease(w,Qt.LeftButton,Qt.NoModifier,end);wait_for(app,idle)
        assert 35<=b.host.recipe.transform[0]<=45
        assert len(b.host.history.entries)==count+1
        b.adjust('lens_distortion',35);b.host.finish_adjustment();wait_for(app,idle)
        b.setConstrainCrop(True);wait_for(app,idle)
        b.adjust('calibration_red_hue',25);b.host.finish_adjustment();wait_for(app,idle)
        saved=b.host.recipe
        shape=apply_geometry(b.host.native_source,saved).shape
        assert tuple(b.dimensions)==(shape[1],shape[0])
        b.action('before');wait_for(app,idle);assert tuple(b.dimensions)==(600,400)
        b.action('before');wait_for(app,idle)
        for field in ('lens','transform','calibration'):
            b.resetCorrection(field);wait_for(app,idle)
            assert getattr(b.host.recipe,field)==getattr(Recipe(),field)
            b.action('undo');wait_for(app,idle);assert b.host.recipe==saved
        Path('artifacts').mkdir(exist_ok=True)
        for key in ('lens_corrections','transform','calibration'):
            panel=find(w.contentItem(),'panel_'+key)
            scroll.setProperty('contentY',max(0,min(scroll.property('contentHeight')-scroll.height(),panel.mapToItem(scroll,QPointF(0,0)).y()+scroll.property('contentY'))))
            QTest.qWait(30);w.grabWindow().save('artifacts/'+key+'-active.png')
            b.expand(key,False)
            QTest.qWait(30)
        assert not [m for m in messages if 'file:///' in m],messages
    finally:
        b.close();wait_for(app,lambda:b.host.closed);delete(e);qInstallMessageHandler(previous)
    reopened=Bridge(tmp_path/'catalog.db',DEFAULT_POLICY)
    try:
        reopened.openPhoto(str(path));wait_for(app,lambda:not reopened.host.loading)
        assert reopened.host.recipe==saved
        assert all(reopened.session['expanded'][key] is False for key in ('lens_corrections','transform','calibration'))
    finally:
        reopened.close();wait_for(app,lambda:reopened.host.closed)
