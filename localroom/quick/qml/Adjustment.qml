import QtQuick

import QtQuick.Controls

import QtQuick.Layouts



RowLayout {

    id: control

    required property var spec

    required property Item dragBoundary

    property real value: editor.values[spec.key]

    property color leftColor: spec.key === 'temperature' ? '#537bce' : spec.key === 'tint' ? '#66965d' : '#4b4b4d'

    property color rightColor: spec.key === 'temperature' ? '#c5b64f' : spec.key === 'tint' ? '#aa639f' : '#909096'

    property bool rainbow: spec.key === 'vibrance' || spec.key === 'saturation'

    function blend(t) { return Qt.rgba(leftColor.r*(1-t)+rightColor.r*t, leftColor.g*(1-t)+rightColor.g*t, leftColor.b*(1-t)+rightColor.b*t, 1) }

    spacing: 8

    height: 34

    enabled: editor.session.hasPhoto && !editor.session.loading

    Label { text: spec.title; Layout.preferredWidth: 76; color: '#b6b6b8'; font.pixelSize: 11 }

    Item {

        objectName: 'track_' + spec.key

        Layout.fillWidth: true

        Layout.preferredHeight: 34

        property real position: (control.value - spec.low) / (spec.high - spec.low)

        Rectangle {

            anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: control.rainbow ? 4 : 3

            gradient: Gradient {

                orientation: Gradient.Horizontal

                GradientStop { position: 0; color: control.leftColor }

                GradientStop { position: .5; color: control.rainbow ? '#85827b' : control.blend(.5) }

                GradientStop { position: .68; color: control.rainbow ? '#47c885' : control.blend(.68) }

                GradientStop { position: .82; color: control.rainbow ? '#637cff' : control.blend(.82) }

                GradientStop { position: 1; color: control.rainbow ? '#ef619f' : control.rightColor }

            }

        }

        Rectangle {

            anchors.verticalCenter: parent.verticalCenter

            property real origin: (Math.max(spec.low, Math.min(spec.high, spec.default === undefined ? 0 : spec.default))-spec.low)/(spec.high-spec.low)
            x: Math.min(origin * parent.width, parent.position * parent.width)
            width: Math.abs(parent.position - origin) * parent.width
            height: 2; color: '#dddde0'; opacity: ['temperature', 'tint', 'vibrance', 'saturation'].indexOf(spec.key) >= 0 ? .35 : 1

        }

        Rectangle { x: parent.position * parent.width - 4; anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: 4; color: '#303033'; border.color: '#dedee0'; border.width: 2 }

        MouseArea {

            id: dragArea

            anchors.fill: parent

            preventStealing: true

            property bool adjusting: false

            function finish() { if (adjusting) { adjusting = false; editor.dragging(spec.key, false) } }

            function updateValue(mouse) { editor.adjust(spec.key, spec.low + Math.max(0, Math.min(1, mouse.x / width)) * (spec.high - spec.low)) }

            onPressed: function(mouse) { adjusting = true; editor.dragging(spec.key, true); updateValue(mouse) }

            onPositionChanged: function(mouse) {

                if (!adjusting) return

                let p = mapToItem(control.dragBoundary, mouse.x, mouse.y)

                if (p.x < 0 || p.y < 0 || p.x >= control.dragBoundary.width || p.y >= control.dragBoundary.height) finish()

                else updateValue(mouse)

            }

            onReleased: finish()

            onCanceled: finish()

            onDoubleClicked: editor.adjust(spec.key, spec.default === undefined ? 0 : spec.default)
            onWheel: function(wheel) {

                if (editor.session.wheel) { editor.adjust(spec.key, control.value + (wheel.angleDelta.y > 0 ? spec.step : -spec.step)); wheel.accepted = true }

                else wheel.accepted = false

            }

        }

    }

    TextField {

        Layout.preferredWidth: 47

        horizontalAlignment: TextInput.AlignRight

        text: (control.value > 0 ? '+' : '') + control.value.toFixed(spec.decimals === undefined ? (spec.key === 'exposure' ? 2 : 0) : spec.decimals)
        font.pixelSize: 11; color: '#e0e0e2'; selectByMouse: true

        background: Rectangle { color: parent.activeFocus ? '#434348' : 'transparent'; radius: 3 }

        validator: DoubleValidator { bottom: spec.low; top: spec.high; locale: 'C' }

        onEditingFinished: {

            if (acceptableInput) editor.adjust(spec.key, Number(text))

            focus = false

        }

        Keys.onUpPressed: editor.adjust(spec.key, control.value + spec.step)

        Keys.onDownPressed: editor.adjust(spec.key, control.value - spec.step)

        HoverHandler { }

    }

}
