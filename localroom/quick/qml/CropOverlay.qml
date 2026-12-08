import QtQuick

Item {
    id: overlay
    property real aspect: 0
    property bool horizon: false
    property var rect: editor.cropState.crop || [0,0,1,1]
    Rectangle { x: 0; y: 0; width: parent.width; height: overlay.rect[1]*parent.height; color: '#88000000' }
    Rectangle { x: 0; y: (overlay.rect[1]+overlay.rect[3])*parent.height; width: parent.width; height: parent.height-y; color: '#88000000' }
    Rectangle { x: 0; y: overlay.rect[1]*parent.height; width: overlay.rect[0]*parent.width; height: overlay.rect[3]*parent.height; color: '#88000000' }
    Rectangle { x: (overlay.rect[0]+overlay.rect[2])*parent.width; y: overlay.rect[1]*parent.height; width: parent.width-x; height: overlay.rect[3]*parent.height; color: '#88000000' }
    Rectangle {
        x: overlay.rect[0]*parent.width; y: overlay.rect[1]*parent.height
        width: overlay.rect[2]*parent.width; height: overlay.rect[3]*parent.height
        color: 'transparent'; border.color: '#eeeeee'; border.width: 1
        Repeater { model: [1/3,2/3]; Rectangle { required property real modelData; x: parent.width*modelData; height: parent.height; width: 1; color: '#88ffffff' } }
        Repeater { model: [1/3,2/3]; Rectangle { required property real modelData; y: parent.height*modelData; width: parent.width; height: 1; color: '#88ffffff' } }
        Repeater {
            model: [[0,0],[.5,0],[1,0],[0,.5],[1,.5],[0,1],[.5,1],[1,1]]
            Rectangle { required property var modelData; x: modelData[0]*parent.width-4; y: modelData[1]*parent.height-4; width: 8; height: 8; color: '#eeeeee'; border.color: '#333333' }
        }
    }
    Canvas {
        id: line; anchors.fill: parent
        onPaint: { let c=getContext('2d'); c.reset(); if(overlay.horizon && mouse.pressed) {c.strokeStyle='#ffd878';c.lineWidth=2;c.beginPath();c.moveTo(mouse.startX*width,mouse.startY*height);c.lineTo(mouse.mouseX,mouse.mouseY);c.stroke()} }
    }
    MouseArea {
        id: mouse; objectName: 'cropMouse'; anchors.fill: parent; preventStealing: true
        cursorShape: overlay.horizon ? Qt.CrossCursor : Qt.SizeAllCursor
        property real startX; property real startY
        property var base
        property int edgeX; property int edgeY
        onPressed: function(event) {
            startX=event.x/width; startY=event.y/height; base=overlay.rect.slice()
            edgeX=Math.abs(event.x-base[0]*width)<12 ? -1 : Math.abs(event.x-(base[0]+base[2])*width)<12 ? 1 : 0
            edgeY=Math.abs(event.y-base[1]*height)<12 ? -1 : Math.abs(event.y-(base[1]+base[3])*height)<12 ? 1 : 0
            if(startX<base[0] || startX>base[0]+base[2] || startY<base[1] || startY>base[1]+base[3]) {base=[startX,startY,.001,.001];edgeX=1;edgeY=1}
        }
        onPositionChanged: function(event) {
            if(!pressed) return
            if(overlay.horizon) {line.requestPaint();return}
            let px=Math.max(0,Math.min(1,event.x/width)), py=Math.max(0,Math.min(1,event.y/height))
            let x=base[0],y=base[1],w=base[2],h=base[3]
            if(edgeX===0 && edgeY===0) {x=Math.max(0,Math.min(1-w,x+px-startX)); y=Math.max(0,Math.min(1-h,y+py-startY))}
            else {
                if(edgeX===-1) {x=Math.min(px,base[0]+base[2]-.005);w=base[0]+base[2]-x}
                if(edgeX===1) w=Math.max(.005,px-x)
                if(edgeY===-1) {y=Math.min(py,base[1]+base[3]-.005);h=base[1]+base[3]-y}
                if(edgeY===1) h=Math.max(.005,py-y)
                if(overlay.aspect>0) {
                    let r=overlay.aspect*height/width
                    if(edgeX!==0) h=w/r; else w=h*r
                    let factor=Math.min(1,1/w,1/h);w*=factor;h*=factor
                    x=edgeX===-1 ? base[0]+base[2]-w : edgeX===0 ? base[0]+base[2]/2-w/2 : x
                    y=edgeY===-1 ? base[1]+base[3]-h : edgeY===0 ? base[1]+base[3]/2-h/2 : y
                    x=Math.max(0,Math.min(1-w,x));y=Math.max(0,Math.min(1-h,y))
                }
            }
            editor.setCropRect(x,y,w,h)
        }
        onReleased: function(event) {
            if(overlay.horizon) {
                let dx=event.x-startX*width,dy=event.y-startY*height
                if(Math.sqrt(dx*dx+dy*dy)>12) {
                    let angle=Math.atan2(dy,dx)*180/Math.PI
                    while(angle>90)angle-=180
                    while(angle< -90)angle+=180
                    if(angle>45)angle-=90
                    if(angle< -45)angle+=90
                    editor.cropGeometry('angle',(editor.cropState.straighten || 0)-angle)
                }
                overlay.horizon=false;line.requestPaint()
            }
        }
    }
}
