import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RowLayout {
    spacing: 3
    Repeater {
        model: editor.toolDefinitions
        ToolButton {
            id: tool
            required property var modelData
            objectName: 'tool_' + modelData.key
            Layout.fillWidth: true; implicitHeight: 36
            hoverEnabled: true
            checkable: true; checked: editor.session.activeTool === modelData.key
            onClicked: editor.activateTool(modelData.key)
            Accessible.name: modelData.title
            ToolTip.visible: hovered
            ToolTip.text: modelData.title + (editor.session.toolShortcuts[modelData.key] ? ' (' + editor.session.toolShortcuts[modelData.key] + ')' : '') + (['crop','spot','red_eye'].indexOf(modelData.key) >= 0 ? '' : ' — coming soon')
            background: Rectangle { radius: 3; color: tool.checked ? '#52677e' : tool.hovered ? '#414953' : 'transparent' }
            contentItem: Canvas {
                implicitWidth: 26; implicitHeight: 26
                onPaint: {
                    let c = getContext('2d'); c.reset(); c.translate((width-26)/2,(height-26)/2)
                    c.strokeStyle='#c4c8ce'; c.fillStyle='#c4c8ce'; c.lineWidth=1.3
                    let k=tool.modelData.key
                    if(k==='crop') { c.strokeRect(5,5,16,16); c.setLineDash([2,2]); c.strokeRect(1,1,24,24); c.beginPath(); c.moveTo(10,5);c.lineTo(10,21);c.moveTo(16,5);c.lineTo(16,21);c.stroke() }
                    else if(k==='spot') { c.beginPath();c.arc(11,13,8,0,Math.PI*2);c.stroke();c.beginPath();c.moveTo(19,13);c.lineTo(26,13);c.moveTo(23,10);c.lineTo(26,13);c.lineTo(23,16);c.stroke() }
                    else if(k==='red_eye') { c.beginPath();c.ellipse(2,6,22,14);c.stroke();c.beginPath();c.arc(13,13,4,0,Math.PI*2);c.fill() }
                    else if(k==='graduated') { c.strokeRect(6,3,14,20);c.setLineDash([2,2]);c.beginPath();c.moveTo(2,3);c.lineTo(24,3);c.moveTo(2,23);c.lineTo(24,23);c.moveTo(13,3);c.lineTo(13,23);c.stroke() }
                    else if(k==='radial') { c.beginPath();c.ellipse(4,2,18,22);c.stroke();c.fillRect(12,12,2,2) }
                    else { c.setLineDash([2,2]);c.beginPath();c.arc(9,15,7,0,Math.PI*2);c.stroke();c.setLineDash([]);c.beginPath();c.moveTo(12,15);c.lineTo(24,6);c.lineTo(21,3);c.lineTo(9,12);c.closePath();c.stroke() }
                }
            }
            Shortcut {
                autoRepeat: false
                sequence: editor.session.toolShortcuts[tool.modelData.key]
                enabled: sequence !== '' && editor.session.workspace === 'Develop' && !preferencesVisible && !textEditing
                onActivated: editor.activateTool(tool.modelData.key)
            }
        }
    }
    property bool preferencesVisible: false
    property bool textEditing: false
}
