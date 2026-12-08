import QtQuick

import QtQuick.Controls

import QtQuick.Layouts

import QtQuick.Window



ApplicationWindow {

    id: root

    width: 1440; height: 900; minimumWidth: 980; minimumHeight: 640

    visible: true; title: 'Localroom — ' + editor.session.filename

    color: '#202022'

    palette.window: '#29292c'; palette.windowText: '#d4d4d7'

    palette.base: '#202023'; palette.text: '#d4d4d7'

    palette.button: '#363639'; palette.buttonText: '#dedee0'

    palette.highlight: '#6b8299'; palette.highlightedText: '#ffffff'

    font.family: 'Segoe UI'; font.pixelSize: 12

    property bool fitting: true

    property bool leftOpen: true

    property real zoom: 1

    property string query: ''

    onClosing: function(close) { close.accepted = false; editor.close() }

    property bool animateZoom: false

    property real zoomFocusX: .5

    property real zoomFocusY: .5

    function positionZoom() {

        viewport.contentX = Math.max(0, Math.min(viewport.contentWidth-viewport.width, zoomFocusX*photo.width-viewport.width/2))

        viewport.contentY = Math.max(0, Math.min(viewport.contentHeight-viewport.height, zoomFocusY*photo.height-viewport.height/2))

    }

    function fit() { animateZoom = true; fitting = true; editor.setFit(true) }

    function setZoom(amount, u, v) {
        if (editor.cropState.crop !== undefined) return

        zoomFocusX = u === undefined ? (viewport.contentX + viewport.width/2-photo.x)/photo.width : u

        zoomFocusY = v === undefined ? (viewport.contentY + viewport.height/2-photo.y)/photo.height : v

        animateZoom = true; fitting = false; zoom = amount

        editor.setFit(false); regionUpdate.restart()

    }

    function actual() { setZoom(1) }

    Timer {

        id: regionUpdate; interval: 0

        onTriggered: {

            if (zoomMotion.running || root.fitting || photo.width <= 0 || photo.height <= 0) return

            editor.setZoomRegion((viewport.contentX - photo.x) / photo.width * editor.session.width,

                                 (viewport.contentY - photo.y) / photo.height * editor.session.height,

                                 viewport.width / photo.width * editor.session.width,

                                 viewport.height / photo.height * editor.session.height)

        }

    }

    Connections {

        target: editor

        function onErrorRaised(message) { errorText.text = message; errorDialog.open() }

        function onChanged() { let g=JSON.stringify(editor.session.geometry); if (root.lastPath !== editor.session.path || root.lastGeometry !== g || editor.session.activeTool === 'crop') { root.lastPath=editor.session.path;root.lastGeometry=g;root.animateZoom=false;root.fitting=true;viewport.contentX=0;viewport.contentY=0 } }

    }

    property string lastGeometry: ""
    property string lastPath: ''

    Shortcut { sequence: 'Ctrl+O'; onActivated: editor.action('open') }

    Shortcut { sequence: 'Ctrl+Z'; onActivated: editor.action('undo') }

    Shortcut { sequence: 'Ctrl+Shift+Z'; onActivated: editor.action('redo') }

    Shortcut { sequence: 'Ctrl+Shift+E'; onActivated: editor.action('export') }

    Shortcut { sequence: 'Ctrl+0'; onActivated: root.fit() }

    Shortcut { sequence: 'Ctrl+1'; onActivated: root.actual() }

    Shortcut { sequence: 'Escape'; onActivated: { if(editor.cropState.crop !== undefined)editor.cancelCrop();else if(editor.retouch.state.active)editor.retouch.done();else editor.action('cancel') } }
    Shortcut { sequence: 'Return'; enabled: editor.cropState.crop !== undefined && !(root.activeFocusItem && root.activeFocusItem.cursorPosition !== undefined); onActivated: editor.applyCrop() }

    Shortcut { sequence: '\\'; onActivated: editor.action('before') }

    menuBar: MenuBar {

        Menu { title: 'File'; Action { text: 'Open photo…'; onTriggered: editor.action('open') } Action { text: 'Export…'; enabled: editor.session.hasPhoto; onTriggered: editor.action('export') } MenuSeparator {} Action { text: 'Exit'; onTriggered: editor.close() } }

        Menu { title: 'Edit'; Action { text: 'Undo'; onTriggered: editor.action('undo') } Action { text: 'Redo'; onTriggered: editor.action('redo') } MenuSeparator {} Action { text: 'Preferences…'; onTriggered: preferences.open() } }

        Menu { title: 'Develop'; Action { text: 'Show original'; checkable: true; checked: editor.session.before; onTriggered: editor.action('before') } Action { text: 'Reset adjustments'; onTriggered: editor.action('reset') } Action { text: 'Color management…'; onTriggered: editor.action('color') } }

        Menu { title: 'View'; Action { text: 'Fit image'; onTriggered: root.fit() } Action { text: '100%'; onTriggered: root.actual() } Action { text: 'Navigator and history'; checkable: true; checked: root.leftOpen; onTriggered: root.leftOpen = !root.leftOpen } }

    }

    ColumnLayout {

        anchors.fill: parent; spacing: 0

        Rectangle {

            Layout.fillWidth: true; Layout.preferredHeight: 60; color: '#171719'

            RowLayout {

                anchors.fill: parent; anchors.leftMargin: 18; anchors.rightMargin: 18; spacing: 12

                Label { text: 'Lr'; font.pixelSize: 25; color: '#ededf0' }

                Column { Label { text: 'LOCALROOM'; font.letterSpacing: 2; font.pixelSize: 13 } Label { text: 'OFFLINE PHOTO STUDIO'; font.pixelSize: 9; color: '#77777e' } }

                Item { Layout.fillWidth: true }

                RowLayout {

                    Layout.alignment: Qt.AlignVCenter; spacing: 12

                    Repeater {

                        model: ['Library', 'Develop']

                        RowLayout {

                            required property string modelData

                            spacing: 12

                            Label { visible: modelData === 'Develop'; text: '|'; color: '#696970' }

                            ToolButton {

                                text: modelData; font.pixelSize: 17; padding: 0

                                hoverEnabled: true

                                background: Item {}

                                contentItem: Text {

                                    text: parent.text; font: parent.font

                                    color: parent.hovered || editor.session.workspace === modelData ? '#ffffff' : '#898990'

                                    verticalAlignment: Text.AlignVCenter

                                }

                                onClicked: editor.setWorkspace(modelData)

                            }

                        }

                    }

                }

            }

        }

        RowLayout {

            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 1

            Rectangle {

                visible: root.leftOpen; Layout.preferredWidth: 218; Layout.fillHeight: true; color: '#29292c'

                ColumnLayout {

                    anchors.fill: parent; anchors.margins: 12; spacing: 10

                    Label { text: 'NAVIGATOR'; font.letterSpacing: 1.4; font.pixelSize: 10 }

                    Image { Layout.fillWidth: true; Layout.preferredHeight: 140; source: editor.frame; cache: false; fillMode: Image.PreserveAspectFit; smooth: true; mipmap: true }

                    RowLayout { HoverButton { text: 'Fit'; Layout.fillWidth: true; implicitWidth: 80; onClicked: root.fit() } HoverButton { text: '100%'; Layout.fillWidth: true; implicitWidth: 80; onClicked: root.actual() } }

                    Rectangle { Layout.fillWidth: true; height: 1; color: '#414145' }

                    Label { text: 'HISTORY'; font.letterSpacing: 1.4; font.pixelSize: 10 }

                    ListView {

                        Layout.fillWidth: true; Layout.fillHeight: true; clip: true; model: editor.history.entries

                        ScrollBar.vertical: ScrollBar {}

                        delegate: ItemDelegate { required property string modelData; required property int index; width: ListView.view.width; height: 30; text: modelData; highlighted: index === editor.history.cursor; font.pixelSize: 11; background: Rectangle { color: parent.highlighted ? '#505863' : parent.hovered ? '#36363a' : 'transparent' } onClicked: editor.selectHistory(index) }

                    }

                    Label { text: 'Originals stay untouched'; color: '#888890'; font.pixelSize: 10 }

                    Button { text: 'Open photo…'; Layout.fillWidth: true; onClicked: editor.action('open') }

                }

            }

            ColumnLayout {

                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 0

                Rectangle {

                    Layout.fillWidth: true; Layout.preferredHeight: 32; color: '#303033'

                    RowLayout { anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12

                        ToolButton { text: root.leftOpen ? '‹' : '›'; onClicked: root.leftOpen = !root.leftOpen }

                        Label { text: editor.session.filename; elide: Text.ElideMiddle; Layout.fillWidth: true; font.pixelSize: 11 }

                        Label { text: editor.session.hasPhoto ? editor.session.width + ' × ' + editor.session.height : ''; color: '#96969d'; font.pixelSize: 10 }

                    }

                }

                Rectangle {

                    Layout.fillWidth: true; Layout.fillHeight: true; color: '#454548'

                    Flickable {

                        id: viewport; objectName: "photoViewport"; interactive: false; anchors.fill: parent; anchors.margins: 16

                        visible: editor.session.workspace === 'Develop'; clip: true

                        contentWidth: Math.max(width, photo.width); contentHeight: Math.max(height, photo.height)

                        boundsBehavior: Flickable.StopAtBounds

                        onContentXChanged: regionUpdate.restart()

                        onContentYChanged: regionUpdate.restart()

                        onWidthChanged: regionUpdate.restart()

                        onHeightChanged: regionUpdate.restart()

                        Image {

                            id: photo

                            property real displayPixelRatio: Screen.devicePixelRatio

                            function reportDisplay() { editor.setPreviewDisplay(width, height, displayPixelRatio); regionUpdate.restart() }

                            onWidthChanged: reportDisplay()

                            onHeightChanged: reportDisplay()

                            onDisplayPixelRatioChanged: reportDisplay()

                            Component.onCompleted: reportDisplay()

                            property real fitScale: Math.min(viewport.width / editor.session.width, viewport.height / editor.session.height)

                            property real viewScale: root.fitting ? fitScale : root.zoom / Screen.devicePixelRatio

                            Behavior on viewScale {

                                enabled: root.animateZoom && editor.session.hasPhoto

                                NumberAnimation { id: zoomMotion; duration: 180; easing.type: Easing.InOutCubic; onRunningChanged: { if (!running) { root.positionZoom(); regionUpdate.restart() } } }
                            }

                            onViewScaleChanged: if (root.animateZoom) root.positionZoom()

                            width: editor.session.width * viewScale

                            height: editor.session.height * viewScale

                            x: Math.max(0, (viewport.width - width) / 2); y: Math.max(0, (viewport.height - height) / 2)

                            source: editor.frame; cache: false; smooth: true; mipmap: true

                            Image {

                                objectName: 'nativeDetail'

                                visible: !root.fitting && !!editor.detail.url

                                source: editor.detail.url || ''

                                x: (editor.detail.x || 0) / editor.session.width * photo.width

                                y: (editor.detail.y || 0) / editor.session.height * photo.height

                                width: (editor.detail.width || 0) / editor.session.width * photo.width

                                height: (editor.detail.height || 0) / editor.session.height * photo.height

                                cache: false; smooth: true; mipmap: true

                            }

                            CropOverlay {
                                id: cropOverlay; objectName: 'cropOverlay'
                                anchors.fill: parent; z: 2
                                visible: editor.cropState.crop !== undefined
                                aspect: cropControls.aspect
                                horizon: cropControls.horizon
                                onHorizonChanged: cropControls.horizon = horizon
                            }
                            RetouchOverlay {
                                anchors.fill: parent; z: 3
                                visible: editor.retouch.state.active && !editor.session.before && !cropOverlay.visible
                            }
                            MouseArea {

                                id: imageMouse; objectName: 'imageMouse'

                                anchors.fill: parent; hoverEnabled: true; preventStealing: true

                                enabled: editor.session.hasPhoto && !editor.session.loading && !cropOverlay.visible && (!editor.retouch.state.active || editor.spaceHeld)

                                property bool panning: false

                                property bool didDrag: false

                                property bool spacePan: false

                                property point startPoint

                                property real startX

                                property real startY

                                property string cursorMode: (!root.fitting || editor.spaceHeld) ? (pressed ? 'grabbing' : 'hand') : 'zoom'

                                onCursorModeChanged: editor.setImageCursor(imageMouse, cursorMode)

                                Component.onCompleted: editor.setImageCursor(imageMouse, cursorMode)

                                onPressed: function(mouse) {

                                    panning = !root.fitting || editor.spaceHeld; spacePan = editor.spaceHeld; didDrag = false

                                    startPoint = mapToItem(viewport, mouse.x, mouse.y)

                                    startX = viewport.contentX; startY = viewport.contentY

                                }

                                onPositionChanged: function(mouse) {

                                    if (!pressed || !panning) return

                                    let p = mapToItem(viewport, mouse.x, mouse.y)

                                    if (Math.abs(p.x-startPoint.x) + Math.abs(p.y-startPoint.y) > 5) didDrag = true

                                    if (!didDrag) return

                                    viewport.contentX = Math.max(0, Math.min(viewport.contentWidth - viewport.width, startX + startPoint.x - p.x))

                                    viewport.contentY = Math.max(0, Math.min(viewport.contentHeight - viewport.height, startY + startPoint.y - p.y))

                                }

                                onClicked: function(mouse) {

                                    if (didDrag || spacePan) return

                                    if (!root.fitting) { root.fit(); return }

                                    root.setZoom(1, mouse.x/photo.width, mouse.y/photo.height)

                                }

                            }

                        }

                        ScrollBar.vertical: ScrollBar { visible: !root.fitting }
                        ScrollBar.horizontal: ScrollBar { visible: !root.fitting }

                    }

                    GridView {

                        anchors.fill: parent; anchors.margins: 16; visible: editor.session.workspace === 'Library'; clip: true

                        cellWidth: 190; cellHeight: 157

                        model: editor.photos.filter(p => p.name.toLowerCase().includes(root.query.toLowerCase()))

                        delegate: Rectangle {

                            required property var modelData; width: 182; height: 149; color: editor.session.path === modelData.path ? '#626976' : '#303033'; radius: 3

                            Image { anchors.fill: parent; anchors.margins: 9; anchors.bottomMargin: 28; source: modelData.thumbnail; fillMode: Image.PreserveAspectFit; mipmap: true }

                            Label { anchors.bottom: parent.bottom; anchors.bottomMargin: 7; x: 9; width: parent.width - 18; text: modelData.name; elide: Text.ElideMiddle; font.pixelSize: 11 }

                            MouseArea { anchors.fill: parent; onClicked: editor.openPhoto(modelData.path) }

                        }

                        ScrollBar.vertical: ScrollBar {}

                    }

                    Column { anchors.centerIn: parent; visible: !editor.session.hasPhoto && editor.photos.length === 0; spacing: 14

                        Label { text: 'Your photos. Your workspace.'; font.pixelSize: 23 }

                        Label { text: 'Open a photo to begin editing locally.'; color: '#c0c0c5' }

                        Button { text: 'Open photo…'; onClicked: editor.action('open') }

                    }

                }

                Rectangle {

                    Layout.fillWidth: true; Layout.preferredHeight: 40; color: '#303033'

                    RowLayout { anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10

                        ToolButton { text: editor.session.before ? 'Original' : 'Edited'; enabled: editor.session.hasPhoto; onClicked: editor.action('before') }

                        Item { Layout.fillWidth: true }

                        HoverButton { text: 'Fit'; onClicked: root.fit() }

                        HoverButton { text: '100%'; onClicked: root.actual() }

                        ComboBox {

                            id: zoomMenu; objectName: 'zoomMenu'; hoverEnabled: true

                            property var percentages: [6.25, 12.5, 25, 33.3, 50, 66.7, 75, 100, 125, 150, 200, 300, 400, 800]

                            model: percentages.map(p => p + '%')

                            displayText: root.fitting ? 'Fit (' + Math.round(photo.fitScale * photo.displayPixelRatio * 100) + '%)' : (Math.round(root.zoom*10000)/100) + '%'

                            currentIndex: root.fitting ? -1 : percentages.indexOf(Math.round(root.zoom*10000)/100)

                            implicitWidth: 114

                            background: Rectangle { radius: 3; color: zoomMenu.hovered || zoomMenu.popup.visible ? '#454e5b' : '#363639' }

                            onActivated: function(index) { root.setZoom(percentages[index]/100) }
                        }

                    }

                }

            }

            Rectangle {

                id: editPanel

                Layout.preferredWidth: 294; Layout.fillHeight: true; color: '#29292c'; visible: editor.session.workspace === 'Develop'

                ColumnLayout {

                    anchors.fill: parent; spacing: 0

                    Label { text: 'HISTOGRAM'; Layout.margins: 14; font.pixelSize: 10; font.letterSpacing: 1.4 }

                    Canvas {

                        id: histogram; Layout.fillWidth: true; Layout.preferredHeight: 108; Layout.leftMargin: 14; Layout.rightMargin: 14

                        property var bins: editor.histogram

                        onBinsChanged: requestPaint()

                        onWidthChanged: requestPaint()

                        onPaint: {

                            let ctx = getContext('2d'); ctx.reset(); ctx.fillStyle = '#1e1e20'; ctx.fillRect(0,0,width,height)

                            let colors = ['#d47575','#7fbc95','#779bd1']

                            for (let c=0;c<bins.length;c++) {

                                let sorted = bins[c].slice().sort((a,b)=>a-b); let max = Math.max(1, sorted[252])

                                ctx.strokeStyle=colors[c]; ctx.beginPath()

                                for (let i=0;i<256;i++) { let x=i/255*width; let y=height-Math.min(1,bins[c][i]/max)*(height-4); if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y) }

                                ctx.stroke()

                            }

                        }

                    }

                    ToolStrip { Layout.fillWidth: true; Layout.leftMargin: 10; Layout.rightMargin: 10; preferencesVisible: preferences.visible; textEditing: root.activeFocusItem !== null && root.activeFocusItem.cursorPosition !== undefined }

                    CropControls {
                        id: cropControls; objectName: 'cropControls'
                        Layout.fillWidth: true; Layout.leftMargin: 10; Layout.rightMargin: 10
                        visible: editor.cropState.crop !== undefined
                    }
                    Label { visible: ['graduated','radial','brush'].indexOf(editor.session.activeTool) >= 0; text: 'Tool selected — editing coming soon'; font.pixelSize: 10; color: '#9da9b8'; Layout.leftMargin: 14; Layout.bottomMargin: 6 }

                    Flickable {

                        Layout.fillWidth: true; Layout.fillHeight: true; clip: true

                        id: editScroll; objectName: "editScroll"

                        boundsBehavior: Flickable.StopAtBounds

                        boundsMovement: Flickable.StopAtBounds

                        contentWidth: width; contentHeight: groupColumn.height

                        ScrollBar.vertical: ScrollBar {}

                        Column {

                            id: groupColumn

                            width: parent.width

                            RetouchControls {
                                width: parent.width; visible: editor.retouch.state.active
                                onVisibleChanged: if(visible) editScroll.contentY=0
                            }

                            Repeater {

                                model: editor.groups

                                delegate: PanelGroup {

                                    required property var modelData

                                    width: parent.width

                                    title: modelData.title

                                    expanded: editor.session.expanded[modelData.key] !== false

                                    onToggled: editor.expand(modelData.key, !expanded)

                                    Repeater {

                                        model: modelData.controls

                                        Adjustment { required property var modelData; spec: modelData; width: parent.width; dragBoundary: editPanel }

                                    }

                                }

                            }

                            PanelGroup {
                                width: parent.width; title: 'TONE CURVE'
                                expanded: editor.session.expanded.tone_curve !== false
                                onToggled: editor.expand('tone_curve', !expanded)
                                ToneCurve { width: parent.width }
                            }
                            PanelGroup {
                                objectName: 'panel_hsl_color'
                                width: parent.width; title: 'HSL / COLOR'
                                expanded: editor.session.expanded.hsl_color !== false
                                onToggled: editor.expand('hsl_color', !expanded)
                                HslPanel { width: parent.width; dragBoundary: editPanel }
                            }
                            PanelGroup {
                                objectName: 'panel_color_grading'
                                width: parent.width; title: 'COLOR GRADING'
                                expanded: editor.session.expanded.color_grading !== false
                                onToggled: editor.expand('color_grading', !expanded)
                                GradingPanel { width: parent.width; dragBoundary: editPanel }
                            }
                            PanelGroup {
                                objectName: 'panel_detail'
                                width: parent.width; title: 'DETAIL'
                                expanded: editor.session.expanded.detail !== false
                                onToggled: editor.expand('detail', !expanded)
                                DetailPanel { width: parent.width; dragBoundary: editPanel }
                            }
                            Repeater {
                                model: editor.correctionPanels.filter(p => p.key !== 'calibration')
                                PanelGroup {
                                    required property var modelData
                                    objectName: 'panel_' + modelData.key
                                    width: parent.width; title: modelData.title
                                    expanded: editor.session.expanded[modelData.key] === true
                                    onToggled: editor.expand(modelData.key, !expanded)
                                    CorrectionPanel { width: parent.width; spec:modelData;dragBoundary:editPanel }
                                }
                            }
                            PanelGroup {
                                objectName:'panel_effects';width:parent.width;title:'EFFECTS'
                                expanded:editor.session.expanded.effects !== false
                                onToggled:editor.expand('effects',!expanded)
                                EffectsPanel { width:parent.width;dragBoundary:editPanel }
                            }
                            Repeater {
                                model: editor.correctionPanels.filter(p => p.key === 'calibration')
                                PanelGroup {
                                    required property var modelData
                                    objectName:'panel_'+modelData.key;width:parent.width;title:modelData.title
                                    expanded:editor.session.expanded[modelData.key] === true
                                    onToggled:editor.expand(modelData.key,!expanded)
                                    CorrectionPanel { width:parent.width;spec:modelData;dragBoundary:editPanel }
                                }
                            }
                        }

                    }

                    RowLayout { Layout.margins: 12

                        Button { text: 'Reset'; enabled: editor.session.hasPhoto; onClicked: editor.action('reset') }

                        Button { text: 'Export…'; Layout.fillWidth: true; enabled: editor.session.hasPhoto && !editor.busy; onClicked: editor.action('export') }

                    }

                }

            }

        }

        Rectangle {

            Layout.fillWidth: true; Layout.preferredHeight: 135; color: '#1e1e20'

            ColumnLayout { anchors.fill: parent; anchors.margins: 8; spacing: 4

                RowLayout { Label { text: 'FILMSTRIP'; font.pixelSize: 10; font.letterSpacing: 1 } Label { text: editor.photos.length + ' photos'; color: '#888890'; font.pixelSize: 10 } Item { Layout.fillWidth: true } TextField { objectName: 'photoFilter'; placeholderText: 'Filter photos'; implicitHeight: 26; onTextChanged: root.query = text } }

                ListView {

                    Layout.fillWidth: true; Layout.fillHeight: true; orientation: ListView.Horizontal; spacing: 5; clip: true

                    model: editor.photos.filter(p => p.name.toLowerCase().includes(root.query.toLowerCase()))

                    delegate: Rectangle {

                        required property var modelData; width: 116; height: 80; color: '#303034'; border.width: 2; border.color: editor.session.path === modelData.path ? '#c4c9d0' : '#45454a'

                        Image { anchors.fill: parent; anchors.margins: 5; source: modelData.thumbnail; fillMode: Image.PreserveAspectFit; mipmap: true }

                        MouseArea { anchors.fill: parent; onClicked: editor.openPhoto(modelData.path) }

                        ToolTip.visible: hover.hovered; ToolTip.text: modelData.name; HoverHandler { id: hover }

                    }

                    ScrollBar.horizontal: ScrollBar {}

                }

            }

        }

        RowLayout {

            Layout.fillWidth: true; Layout.preferredHeight: 25; Layout.leftMargin: 12; Layout.rightMargin: 12

            Label { text: editor.status; Layout.fillWidth: true; elide: Text.ElideRight; font.pixelSize: 10; color: '#96969d' }

            ToolButton { visible: editor.busy; text: 'Cancel'; implicitHeight: 24; onClicked: editor.action('cancel') }

            Label { text: 'LOCAL • OFFLINE'; font.pixelSize: 9; color: '#888890' }

        }

    }

    Dialog {

        id: preferences; objectName: 'preferencesDialog'; anchors.centerIn: parent; title: 'Preferences'; modal: true; standardButtons: Dialog.Close

        ColumnLayout {

            spacing: 10

            CheckBox { text: 'Mouse wheel adjusts hovered sliders'; checked: editor.session.wheel; onClicked: editor.setWheel(checked) }

            Label { text: 'Tool shortcuts'; font.bold: true }

            Label { text: 'Enter a key such as R or Shift+M. Leave blank to disable.'; color: '#a0a0a8' }

            Repeater {

                model: editor.toolDefinitions

                RowLayout {

                    required property var modelData

                    Label { text: modelData.title; Layout.preferredWidth: 165 }

                    TextField {

                        id: shortcutField; objectName: 'shortcut_' + modelData.key; Layout.preferredWidth: 140
                        text: editor.session.toolShortcuts[modelData.key]

                        selectByMouse: true

                        onEditingFinished: { editor.setToolShortcut(modelData.key, text); text = editor.session.toolShortcuts[modelData.key] }

                    }

                }

            }

        }

    }

    Dialog { id: errorDialog; anchors.centerIn: parent; title: 'Localroom'; modal: true; standardButtons: Dialog.Ok; Label { id: errorText; width: 440; wrapMode: Text.Wrap } }

}
