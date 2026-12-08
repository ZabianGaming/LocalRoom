import QtQuick

Item {
    id: overlay
    property var state: editor.retouch.state
    property real hoverX: 0
    property real hoverY: 0
    property var radius: [0,0]
    onStateChanged: marks.requestPaint()
    onWidthChanged: marks.requestPaint()
    onHeightChanged: marks.requestPaint()
    Canvas {
        id: marks
        anchors.fill: parent
        onPaint: {
            let c=getContext('2d'); c.clearRect(0,0,width,height)
            function circle(x,y,rx,ry,color) {
                c.beginPath(); c.ellipse((x-rx)*width,(y-ry)*height,2*rx*width,2*ry*height)
                c.strokeStyle=color; c.lineWidth=1.5; c.stroke()
            }
            if (overlay.state.showPins || overlay.state.drawing) {
                let pins=overlay.state.pins || []
                for (let p of pins) {
                    let color=p.selected ? '#69cfff' : '#eeeeee'
                    circle(p.x,p.y,p.rx,p.ry,color)
                    circle(p.x,p.y,3/width,3/height,color)
                    if (p.path.length>1) {
                        c.beginPath(); c.moveTo(p.path[0][0]*width,p.path[0][1]*height)
                        for (let q of p.path) c.lineTo(q[0]*width,q[1]*height)
                        c.strokeStyle=color; c.stroke()
                    }
                    if (p.mode !== 'red_eye') {
                        circle(p.sx,p.sy,p.rx,p.ry,'#efca80')
                        c.beginPath(); c.moveTo(p.x*width,p.y*height); c.lineTo(p.sx*width,p.sy*height)
                        c.strokeStyle='#b39b6d'; c.stroke()
                    }
                }
                let s=overlay.state.source || []
                if(s.length===2) circle(s[0],s[1],5/width,5/height,'#efca80')
            }
            if (pointer.containsMouse && overlay.state.ready)
                circle(hoverX,hoverY,radius[0],radius[1],'#ffffff')
        }
    }
    MouseArea {
        id: pointer; objectName: 'retouchPointer'
        anchors.fill: parent; hoverEnabled: true; preventStealing: true
        enabled: overlay.state.ready && !editor.spaceHeld
        cursorShape: Qt.CrossCursor
        onPressed: function(mouse) { editor.retouch.begin(mouse.x/width,mouse.y/height,!!(mouse.modifiers & Qt.AltModifier),8/width) }
        onPositionChanged: function(mouse) {
            overlay.hoverX=mouse.x/width; overlay.hoverY=mouse.y/height
            if(pressed) editor.retouch.move(overlay.hoverX,overlay.hoverY)
            overlay.radius=editor.retouch.radiusAt(overlay.hoverX,overlay.hoverY); marks.requestPaint()
        }
        onReleased: function(mouse) { editor.retouch.move(mouse.x/width,mouse.y/height); editor.retouch.finish() }
        onCanceled: editor.retouch.cancel()
        onContainsMouseChanged: marks.requestPaint()
    }
}
