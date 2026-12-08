import QtQuick
import QtQuick.Controls

Column {
    id: effects
    required property Item dragBoundary
    spacing: 6
    Repeater {
        model:editor.effectsGroups
        Column {
            required property var modelData
            required property int index
            width:parent.width
            Label { text:modelData.title;height:28;verticalAlignment:Text.AlignVCenter;color:'#c7c7ca';font.pixelSize:11 }
            ComboBox {
                objectName: 'vignetteStyle'; visible:index===0;width:parent.width;height:30
                model:['Highlight Priority','Color Priority','Paint Overlay']
                currentIndex:editor.values.vignette_style
                enabled:editor.session.hasPhoto && !editor.session.loading
                onActivated:editor.setVignetteStyle(currentIndex)
            }
            Repeater {
                model:modelData.controls
                Adjustment {
                    required property var modelData
                    spec:modelData;width:parent.width;dragBoundary:effects.dragBoundary
                    enabled:editor.session.hasPhoto && !editor.session.loading && (spec.key!=='effect_vignette_highlights' || (editor.values.vignette_style!==2 && editor.values.effect_vignette_amount<0))
                    opacity:enabled ? 1 : .45
                }
            }
        }
    }
    Label { width:parent.width;text:'Inspect grain at 100%. Highlights protects bright areas in a dark vignette.';wrapMode:Text.WordWrap;color:'#96969d';font.pixelSize:10 }
    Button { width:parent.width;height:28;text:'Reset Effects';enabled:editor.session.hasPhoto && !editor.session.loading;onClicked:editor.resetEffects() }
}
