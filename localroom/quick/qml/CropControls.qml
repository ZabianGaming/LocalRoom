import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: controls
    Layout.minimumWidth: 0
    property real aspect: 0
    property bool horizon: false
    onVisibleChanged: { if(visible) { ratios.currentIndex=0; portrait.checked=false; aspect=0; horizon=false } }
    function chooseAspect() {
        let r=[0,editor.session.width/editor.session.height,1,4/5,3/2,16/9][ratios.currentIndex]
        if(portrait.checked && r>0)r=1/r
        aspect=r
        if(r>0) {
            let nr=r*editor.session.height/editor.session.width
            let w=Math.min(1,nr), h=w/nr
            editor.setCropRect((1-w)/2,(1-h)/2,w,h)
        }
    }
    Label { text: 'CROP & STRAIGHTEN'; font.pixelSize: 10; font.letterSpacing: 1 }
    RowLayout {
        ComboBox { id: ratios; model: ['Free','Original','1:1','4:5','3:2','16:9']; implicitWidth: 140; Layout.minimumWidth: 0; Layout.fillWidth: true; onActivated: controls.chooseAspect() }
        CheckBox { id: portrait; text: 'Swap'; onClicked: controls.chooseAspect() }
    }
    RowLayout {
        Label { text: 'Angle' }
        Slider { id: angle; from: -45; to: 45; stepSize: .1; value: editor.cropState.straighten || 0; implicitWidth: 140; Layout.minimumWidth: 0; Layout.fillWidth: true; onPressedChanged: if(!pressed)editor.cropGeometry('angle',value) }
        TextField { implicitWidth: 55; text: Number(editor.cropState.straighten || 0).toFixed(1); validator: DoubleValidator { bottom: -45; top:45 } onEditingFinished: if(acceptableInput)editor.cropGeometry('angle',Number(text)) }
    }
    Button { text: controls.horizon ? 'Draw along the horizon…' : 'Straighten: draw a line'; Layout.fillWidth: true; onClicked: controls.horizon=!controls.horizon }
    RowLayout {
        Button { text:'-90°'; implicitWidth:62; onClicked:editor.cropGeometry('rotate',-1) }
        Button { text:'+90°'; implicitWidth:62; onClicked:editor.cropGeometry('rotate',1) }
        Button { text:'Flip H'; implicitWidth:60; onClicked:editor.cropGeometry('horizontal',0) }
        Button { text:'Flip V'; implicitWidth:60; onClicked:editor.cropGeometry('vertical',0) }
    }
    RowLayout {
        Button { text:'Reset'; implicitWidth:80; Layout.fillWidth:true; onClicked:{editor.cropGeometry('reset',0);ratios.currentIndex=0;controls.aspect=0} }
        Button { text:'Cancel'; implicitWidth:80; Layout.fillWidth:true; onClicked:editor.cancelCrop() }
        Button { text:'Apply'; implicitWidth:80; Layout.fillWidth:true; onClicked:editor.applyCrop() }
    }
}
