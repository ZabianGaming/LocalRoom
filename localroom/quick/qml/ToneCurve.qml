import QtQuick
import QtQuick.Controls

Column {
    id: curve
    spacing: 8
    property int channel: 0
    property var points: editor.curvePoints[channel]
    property var samples: editor.curveSamples[channel]
    property var colors: ['#dddddf','#f07878','#79ca91','#80abef']
    onPointsChanged: graph.requestPaint()
    onSamplesChanged: graph.requestPaint()
    Row {
        spacing: 4
        Repeater {
            model: ['RGB','R','G','B']
            Button {
                required property int index
                required property string modelData
                width: (curve.width-12)/4; height: 28
                text: modelData; checked: curve.channel===index; checkable: true
                onClicked: curve.channel=index
                palette.buttonText: curve.colors[index]
                background: Rectangle { radius: 3; color: parent.checked ? '#505b69' : parent.hovered ? '#414953' : '#343437' }
            }
        }
    }
    Canvas {
        id: graph; objectName: 'toneCurveGraph'
        width: parent.width; height: width
        property real pad: 8
        Connections { target: editor; function onHistogramChanged() { graph.requestPaint() } }
        onPaint: {
            let c=getContext('2d'); c.reset(); c.fillStyle='#202023'; c.fillRect(0,0,width,height)
            let size=width-2*pad; c.save(); c.translate(pad,pad)
            let bins=editor.histogram; let values=[]; let peak=1
            if(bins && bins.length===3) {
                for(let i=0;i<256;i++) {let v=curve.channel===0 ? (bins[0][i]+bins[1][i]+bins[2][i])/3 : bins[curve.channel-1][i];values.push(v);peak=Math.max(peak,v)}
                c.fillStyle='#3d3d42';c.beginPath();c.moveTo(0,size)
                for(let j=0;j<values.length;j++)c.lineTo(j/255*size,size*(1-values[j]/peak))
                c.lineTo(size,size);c.closePath();c.fill()
            }
            c.strokeStyle='#505054';c.lineWidth=1;c.beginPath()
            for(let k=0;k<=4;k++) {let p=k*size/4;c.moveTo(p,0);c.lineTo(p,size);c.moveTo(0,p);c.lineTo(size,p)}c.stroke()
            c.strokeStyle='#66666c';c.setLineDash([3,4]);c.beginPath();c.moveTo(0,size);c.lineTo(size,0);c.stroke();c.setLineDash([])
            c.strokeStyle=curve.colors[curve.channel];c.lineWidth=1.7;c.beginPath()
            for(let n=0;n<curve.samples.length;n++) {let x=n/(curve.samples.length-1)*size,y=(1-curve.samples[n])*size;if(n===0)c.moveTo(x,y);else c.lineTo(x,y)}c.stroke()
            for(let p of curve.points) {c.beginPath();c.arc(p[0]*size,(1-p[1])*size,4,0,Math.PI*2);c.fillStyle='#242426';c.fill();c.stroke()}
            c.restore()
        }
        MouseArea {
            id: mouse; objectName: 'toneCurveMouse'; anchors.fill: parent
            enabled: editor.session.hasPhoto && !editor.session.loading
            hoverEnabled: true; preventStealing: true; cursorShape: Qt.CrossCursor
            property int selected: -1
            function nearest(event) {
                let best=-1, distance=12
                for(let i=0;i<curve.points.length;i++) {
                    let p=curve.points[i],dx=event.x-graph.pad-p[0]*(width-2*graph.pad),dy=event.y-graph.pad-(1-p[1])*(height-2*graph.pad)
                    let d=Math.sqrt(dx*dx+dy*dy);if(d<distance){distance=d;best=i}
                }return best
            }
            function coordinates(event) { return [Math.max(0,Math.min(1,(event.x-graph.pad)/(width-2*graph.pad))),Math.max(0,Math.min(1,1-(event.y-graph.pad)/(height-2*graph.pad)))] }
            onPressed: function(event) {
                editor.beginCurve(); selected=nearest(event)
                if(selected<0 && curve.points.length<32) {
                    let p=coordinates(event),pts=curve.points.map(v=>[v[0],v[1]])
                    if(pts.some(v=>Math.abs(v[0]-p[0])<.003))return
                    pts.push(p);pts.sort((a,b)=>a[0]-b[0]);selected=pts.findIndex(v=>v===p)
                    editor.setCurve(curve.channel,pts,false)
                }
            }
            onPositionChanged: function(event) {
                if(!pressed || selected<0)return
                let p=coordinates(event),pts=curve.points.map(v=>[v[0],v[1]])
                p[0]=selected===0 ? 0 : selected===pts.length-1 ? 1 : Math.max(pts[selected-1][0]+.002,Math.min(pts[selected+1][0]-.002,p[0]))
                pts[selected]=p;editor.setCurve(curve.channel,pts,false)
            }
            onReleased: { editor.setCurve(curve.channel,curve.points,true);selected=-1 }
            onCanceled: { editor.setCurve(curve.channel,curve.points,true);selected=-1 }
            onDoubleClicked: function(event) {
                let i=nearest(event)
                if(i>0 && i<curve.points.length-1) {let pts=curve.points.map(v=>[v[0],v[1]]);pts.splice(i,1);editor.setCurve(curve.channel,pts,true)}
                selected=-1
            }
        }
    }
    ComboBox {
        objectName: 'curvePreset'; width: parent.width; height: 30
        model: ['Linear','Medium Contrast','Strong Contrast']
        displayText: 'Preset · ' + ['RGB','Red','Green','Blue'][curve.channel]
        onActivated: editor.curvePreset(curve.channel,currentText)
    }
    Label { width: parent.width; text: 'Click to add · Drag to adjust\nDouble-click a point to remove'; wrapMode: Text.WordWrap; font.pixelSize: 10; color: '#96969d' }
}
