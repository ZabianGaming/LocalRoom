import QtQuick
import QtQuick.Controls

Column {
    id: detailPanel
    required property Item dragBoundary
    spacing: 6
    Label { width:parent.width; text:'Inspect at 100% to judge detail and noise.';wrapMode:Text.WordWrap;color:'#96969d';font.pixelSize:10 }
    Repeater {
        model: editor.detailGroups
        Column {
            required property var modelData
            width:parent.width
            Label { text:modelData.title;height:28;verticalAlignment:Text.AlignVCenter;color:'#c7c7ca';font.pixelSize:11 }
            Repeater {
                model:modelData.controls
                Adjustment { required property var modelData;spec:modelData;width:parent.width;dragBoundary:detailPanel.dragBoundary }
            }
        }
    }
    Button { width:parent.width;height:28;text:'Reset Detail';enabled:editor.session.hasPhoto && !editor.session.loading;onClicked:editor.resetDetail() }
}
