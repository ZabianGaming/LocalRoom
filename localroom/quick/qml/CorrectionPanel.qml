import QtQuick
import QtQuick.Controls

Column {
    id: correction
    required property var spec
    required property Item dragBoundary
    spacing:6
    Repeater {
        model:correction.spec.sections
        Column {
            required property var modelData
            width:parent.width
            Label { text:modelData.title;height:28;verticalAlignment:Text.AlignVCenter;color:'#c7c7ca';font.pixelSize:11 }
            Repeater {
                model:modelData.controls
                Adjustment { required property var modelData;spec:modelData;width:parent.width;dragBoundary:correction.dragBoundary }
            }
        }
    }
    CheckBox {
        visible:correction.spec.field!=='calibration'
        text:'Constrain Crop';checked:editor.values.constrain_crop
        enabled:editor.session.hasPhoto && !editor.session.loading
        onClicked:editor.setConstrainCrop(checked)
    }
    Label { width:parent.width;text:correction.spec.note;wrapMode:Text.WordWrap;color:'#96969d';font.pixelSize:10 }
    Button { width:parent.width;height:28;text:'Reset '+correction.spec.title;enabled:editor.session.hasPhoto && !editor.session.loading;onClicked:editor.resetCorrection(correction.spec.field) }
}
