import QtQuick
import QtQuick.Controls

Column {
    id: grading
    required property Item dragBoundary
    spacing: 6
    ComboBox { id: mode; objectName: 'gradingMode'; width: parent.width; height: 30; model: ['Shadows','Midtones','Highlights','Global','All'] }
    Repeater {
        model: editor.gradingGroups
        Column {
            required property var modelData
            required property int index
            width: parent.width
            visible: index===4 || mode.currentIndex===index || mode.currentIndex===4
            Label { text: modelData.title; height: 28; verticalAlignment: Text.AlignVCenter; color:'#c7c7ca';font.pixelSize:11 }
            Repeater {
                model: modelData.controls
                Adjustment {
                    required property var modelData
                    spec:modelData;width:parent.width;dragBoundary:grading.dragBoundary
                    rightColor: spec.title==='Saturation' ? '#b896bf' : '#909096'
                }
            }
        }
    }
    Label { width: parent.width; text: 'Increase Saturation to apply the selected hue.'; wrapMode: Text.WordWrap; color:'#96969d';font.pixelSize:10 }
    Button { width:parent.width;height:28;text:'Reset Color Grading';enabled:editor.session.hasPhoto && !editor.session.loading;onClicked:editor.resetGrading() }
}
