import QtQuick
import QtQuick.Controls

Column {
    id: group
    required property string title
    property bool expanded: true
    default property alias contents: body.data
    signal toggled()
    data: [ItemDelegate {
        id: header
        objectName: 'group_' + group.title
        width: parent.width; height: 44
        text: '     ' + group.title
        font.pixelSize: 10; font.letterSpacing: 1.2
        hoverEnabled: true
        onClicked: group.toggled()
        background: Rectangle { color: header.down ? '#505b69' : header.hovered ? '#3c4551' : 'transparent' }
        Canvas {
            x: 12; y: 19; width: 8; height: 8
            property bool expanded: group.expanded
            onExpandedChanged: requestPaint()
            onPaint: {
                let c=getContext('2d'); c.reset(); c.strokeStyle='#b8bcc3'; c.lineWidth=1.4; c.beginPath()
                if(expanded) { c.moveTo(0,1); c.lineTo(3,4); c.lineTo(6,1) }
                else { c.moveTo(1,0); c.lineTo(4,3); c.lineTo(1,6) }
                c.stroke()
            }
        }
    }
    , Column { id: body; visible: group.expanded; width: parent.width - 28; x: 14; bottomPadding: 14 }
    , Rectangle { width: parent.width; height: 1; color: '#1d1d20' }]
}
