import QtQuick
import QtQuick.Controls

Column {
    id: mixer
    required property Item dragBoundary
    spacing: 6
    ComboBox {
        id: mode; objectName: 'hslMode'; width: parent.width; height: 30
        model: ['Hue','Saturation','Luminance','All']; currentIndex: 0
    }
    Repeater {
        model: editor.hslGroups
        Column {
            required property var modelData
            required property int index
            width: parent.width
            visible: mode.currentIndex===index || mode.currentIndex===3
            Label { visible: mode.currentIndex===3; text: modelData.title; height: 28; verticalAlignment: Text.AlignVCenter; color: '#c7c7ca'; font.pixelSize: 11 }
            Repeater {
                model: modelData.controls
                Adjustment {
                    required property var modelData
                    required property int index
                    spec: modelData; width: parent.width; dragBoundary: mixer.dragBoundary
                    rightColor: ['#d96a65','#da9251','#cab959','#78b778','#62b8bd','#7196d6','#a285cd','#cd7aa9'][index]
                }
            }
        }
    }
    Button { text: 'Reset HSL'; height: 28; width: parent.width; enabled: editor.session.hasPhoto && !editor.session.loading; onClicked: editor.resetHsl() }
}
