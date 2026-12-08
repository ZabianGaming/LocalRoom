import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Column {
    id: content
    required property var sections
    spacing: 10
    Label {
        width: parent.width; text: 'Coming soon · Controls are not active yet'
        wrapMode: Text.WordWrap; font.pixelSize: 10; color: '#9ba8b8'
    }
    Repeater {
        model: content.sections
        Column {
            required property var modelData
            width: content.width; spacing: 4
            Rectangle { width: parent.width; height: 1; color: '#414145' }
            Label { text: modelData.title; height: 28; verticalAlignment: Text.AlignVCenter; font.pixelSize: 11; color: '#c7c7ca' }
            Repeater {
                model: modelData.controls
                Loader {
                    required property var modelData
                    property var spec: modelData
                    width: parent.width
                    sourceComponent: spec.kind === 'choice' ? selectRow : spec.kind === 'check' ? checkRow : sliderRow
                    Component {
                        id: selectRow
                        Column {
                            spacing: 3
                            Label { text: spec.title; font.pixelSize: 10; color: '#96969d' }
                            ComboBox { width: parent.width; height: 28; model: spec.options; enabled: false }
                        }
                    }
                    Component {
                        id: checkRow
                        CheckBox { text: spec.title; enabled: false; font.pixelSize: 10; height: 32 }
                    }
                    Component {
                        id: sliderRow
                        RowLayout {
                            height: 30; spacing: 8
                            Label { text: spec.title; Layout.preferredWidth: 80; font.pixelSize: 11; color: '#96969d' }
                            Item {
                                Layout.fillWidth: true; Layout.preferredHeight: 30
                                property real position: (spec.value-spec.low)/(spec.high-spec.low)
                                Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 3; color: '#56565b' }
                                Rectangle { x: parent.position*(parent.width-8); anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: 4; color: '#303033'; border.color: '#99999f'; border.width: 1.5 }
                                Accessible.role: Accessible.Slider
                                Accessible.name: spec.title + ' (coming soon)'
                            }
                            Label { text: spec.value; Layout.preferredWidth: 30; horizontalAlignment: Text.AlignRight; font.pixelSize: 11; color: '#96969d' }
                        }
                    }
                }
            }
        }
    }
}
