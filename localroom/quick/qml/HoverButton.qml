import QtQuick
import QtQuick.Controls

ToolButton {
    id: button
    hoverEnabled: true
    background: Rectangle {
        radius: 3
        color: button.down ? '#586575' : button.hovered ? '#454e5b' : 'transparent'
    }
}
