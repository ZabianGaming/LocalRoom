import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: panel
    property var state: editor.retouch.state
    implicitHeight: visible ? body.implicitHeight + 24 : 0
    color: '#292d33'
    ColumnLayout {
        id: body
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
        spacing: 8
        RowLayout {
            Layout.fillWidth: true
            Label { text: panel.state.mode === 'red_eye' ? 'Red-eye correction' : 'Spot removal'; color: '#eeeeee'; Layout.fillWidth: true }
            Button { text: 'Done'; onClicked: editor.retouch.done() }
        }
        ComboBox {
            visible: panel.state.mode !== 'red_eye'
            model: ['Heal', 'Clone']; currentIndex: panel.state.mode === 'clone' ? 1 : 0
            Layout.fillWidth: true
            onActivated: editor.retouch.setMode(currentIndex === 1 ? 'clone' : 'heal')
        }
        Repeater {
            model: [{key:'size',title:'Size (px)',min:1,max:500},{key:'feather',title:'Feather',min:0,max:100},{key:'opacity',title:'Opacity',min:0,max:100}]
            delegate: ColumnLayout {
                required property var modelData
                Layout.fillWidth: true; spacing: 0
                RowLayout {
                    Layout.fillWidth: true
                    Label { text: modelData.title; color: '#b9c0ca'; Layout.fillWidth: true }
                    Label { text: Math.round(panel.state[modelData.key] || 0); color: '#eeeeee' }
                }
                Slider {
                    id: control
                    objectName: 'retouch_' + modelData.key
                    Layout.fillWidth: true; from: modelData.min; to: Math.max(modelData.max, panel.state[modelData.key] || 0)
                    value: panel.state[modelData.key] || 0; enabled: panel.state.ready
                    onMoved: editor.retouch.configure(modelData.key,value,false)
                    onPressedChanged: if (!pressed) editor.retouch.configure(modelData.key,value,true)
                    wheelEnabled: false
                    background: Rectangle {
                        x: control.leftPadding; y: control.topPadding + control.availableHeight/2 - 1
                        width: control.availableWidth; height: 2; color: '#626871'
                        Rectangle { width: control.visualPosition * parent.width; height: parent.height; color: '#a9bdce' }
                    }
                    handle: Rectangle {
                        x: control.leftPadding + control.visualPosition*(control.availableWidth-width)
                        y: control.topPadding + control.availableHeight/2-height/2
                        implicitWidth: 9; implicitHeight: 9; radius: 5
                        color: control.pressed ? '#a6d9f6' : '#30353c'; border.color: '#d1d8df'; border.width: 2
                    }
                }
            }
        }
        Label {
            Layout.fillWidth: true; wrapMode: Text.WordWrap; color: '#aeb8c6'; font.pixelSize: 11
            text: panel.state.mode === 'red_eye' ? 'Click a pupil center and drag to set its radius.' : (panel.state.mode === 'clone' ? 'Alt-click a source, then click or drag to clone.' : 'Click or drag to heal. A source is chosen automatically; Alt-click to choose your own.')
        }
        Label { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: 'Drag pins to move a correction or its source. Hold Space to pan.'; color: '#939dab'; font.pixelSize: 11 }
        Label { Layout.fillWidth: true; wrapMode: Text.WordWrap; visible: text.length > 0; text: panel.state.message || ''; color: '#e8ba79' }
        RowLayout {
            Layout.fillWidth: true
            Button { text: 'New'; implicitWidth: 60; Layout.fillWidth: true; enabled: panel.state.ready; onClicked: editor.retouch.newStroke() }
            Button { text: 'Delete'; implicitWidth: 60; Layout.fillWidth: true; enabled: panel.state.ready && panel.state.selected >= 0; onClicked: editor.retouch.deleteSelected() }
            Button { text: 'Auto source'; implicitWidth: 84; Layout.fillWidth: true; visible: panel.state.mode === 'heal'; onClicked: editor.retouch.clearSource() }
        }
        RowLayout {
            CheckBox { text: 'Show pins'; checked: panel.state.showPins || false; onToggled: editor.retouch.showPins(checked) }
            Button { text: 'Clear all'; enabled: panel.state.ready && panel.state.count > 0; onClicked: editor.retouch.clear() }
        }
    }
}
