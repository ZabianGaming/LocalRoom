import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QUICK_BACKEND','software')
from pathlib import Path
import numpy as np
from PIL import Image
from PySide6.QtCore import QPointF,Qt,qInstallMessageHandler
from PySide6.QtTest import QTest
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication
from shiboken6 import delete
from localroom.quick.bridge import Bridge
from localroom.quick.main import create_engine
from localroom.operations import DEFAULT_POLICY
from test_ui import wait_for


def test_retouch_pointer_history_crop_and_reload(tmp_path):
    app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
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
        pixels=np.full((600,900,3),140,np.uint8);pixels[285:315,435:465]=10
        pixels[350:370,620:640]=[240,30,30]
        path=tmp_path/'photo.png';Image.fromarray(pixels).save(path)
        bridge.openPhoto(str(path));wait_for(app,idle)
        bridge.activateTool('spot');QTest.qWait(50)
        controller=bridge.retouch;assert controller.state['ready'],controller.state
        mouse=find(window.contentItem(),'retouchPointer');assert mouse.isVisible()
        def gesture(start,end=None,modifier=Qt.NoModifier):
            p=mouse.mapToScene(QPointF(start[0]*mouse.width(),start[1]*mouse.height())).toPoint()
            q=mouse.mapToScene(QPointF((end or start)[0]*mouse.width(),(end or start)[1]*mouse.height())).toPoint()
            QTest.mousePress(window,Qt.LeftButton,modifier,p);QTest.qWait(15)
            if end:QTest.mouseMove(window,q)
            QTest.mouseRelease(window,Qt.LeftButton,modifier,q);wait_for(app,idle)
        controller.configure('size',80,True)
        gesture((.5,.5))
        assert len(bridge.host.recipe.retouches)==1,(messages,controller.state)
        assert bridge.host.recipe.retouches[0].mode=='heal'
        assert bridge.host.geometry_cache[1][300,450,0]>.1
        controller.setMode('clone')
        gesture((.3,.5));assert len(bridge.host.recipe.retouches)==1
        assert 'Alt-click' in controller.state['message']
        gesture((.2,.3),modifier=Qt.AltModifier)
        gesture((.35,.65),(.4,.65))
        assert len(bridge.host.recipe.retouches)==2
        assert len(bridge.host.recipe.retouches[1].points)>1
        controller.configure('opacity',60,False);controller.configure('opacity',60,True);wait_for(app,idle)
        assert bridge.host.recipe.retouches[1].opacity==.6
        old=bridge.host.recipe
        # Source-pin drag updates only the selected source.
        source=controller.state['pins'][-1]
        gesture((source['sx'],source['sy']),(.25,.3))
        assert bridge.host.recipe.retouches[1].source!=old.retouches[1].source
        controller.deleteSelected();wait_for(app,idle);assert len(bridge.host.recipe.retouches)==1
        bridge.action('undo');wait_for(app,idle);assert len(bridge.host.recipe.retouches)==2
        bridge.activateTool('red_eye');QTest.qWait(30)
        controller.newStroke();controller.configure('opacity',100,True)
        gesture((.7,.6),(.72,.6))
        assert len(bridge.host.recipe.retouches)==3
        assert bridge.host.recipe.retouches[-1].mode=='red_eye'
        assert bridge.host.geometry_cache[1][360,630,0]<.05
        saved=bridge.host.recipe
        bridge.action('before');wait_for(app,idle);assert not controller.state['ready']
        bridge.action('before');wait_for(app,idle)
        bridge.activateTool('crop');wait_for(app,idle)
        bridge.cropGeometry('rotate',1);wait_for(app,idle)
        bridge.setCropRect(.1,.1,.8,.8);bridge.applyCrop();wait_for(app,idle)
        assert bridge.host.recipe.retouches==saved.retouches
        bridge.activateTool('spot');wait_for(app,idle);controller.setMode('heal');controller.clearSource()
        gesture((.5,.35));assert len(bridge.host.recipe.retouches)==4
        # Painting at native zoom uses the same source coordinates; Space drags only pan.
        QTest.keyClick(window,Qt.Key_1,Qt.ControlModifier);QTest.qWait(300);wait_for(app,idle)
        assert not window.property('fitting')
        controller.newStroke();controller.showPins(False)
        expected=controller.source_point(.65,.55)
        gesture((.65,.55));assert len(bridge.host.recipe.retouches)==5
        np.testing.assert_allclose(bridge.host.recipe.retouches[-1].points[0],expected,atol=.003)
        assert not window.property('fitting')
        count=len(bridge.host.recipe.retouches)
        QTest.keyPress(window,Qt.Key_Space);gesture((.5,.5),(.55,.55));QTest.keyRelease(window,Qt.Key_Space)
        assert len(bridge.host.recipe.retouches)==count
        QTest.keyClick(window,Qt.Key_0,Qt.ControlModifier);QTest.qWait(300);wait_for(app,idle)
        controller.showPins(True)
        saved=bridge.host.recipe
        # A canceled draft is not persisted.
        controller.begin(.3,.5,False,.001);controller.move(.4,.5);controller.cancel()
        assert bridge.host.recipe==saved
        Path('artifacts').mkdir(exist_ok=True);window.grabWindow().save('artifacts/retouch-ui.png')
        QTest.keyClick(window,Qt.Key_Escape);assert not controller.state['active']
        assert not [m for m in messages if 'file:///' in m],messages
    finally:
        bridge.close();wait_for(app,lambda:bridge.host.closed);delete(engine);qInstallMessageHandler(previous)
    reopened=Bridge(tmp_path/'catalog.db',DEFAULT_POLICY)
    try:
        reopened.openPhoto(str(path));wait_for(app,lambda:not reopened.host.loading and not reopened.host.rendering and not reopened.host.render_pending)
        assert reopened.host.recipe==saved
    finally:
        reopened.close();wait_for(app,lambda:reopened.host.closed)
