import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import QtQuick.Layouts
import QtQuick.Shapes

ApplicationWindow {
    id: win
    width: 1040; height: 720; minimumWidth: 940; minimumHeight: 660
    visible: app.show
    title: "LincStation E1 Assistant"
    color: c.back
    font.family: "Inter"; font.pixelSize: 15

    readonly property bool dark: app.dark
    // One accent colour, and neutral greys for everything else.
    readonly property var c: dark ? ({
        back: "#0e1113", card: "#171b1e", raised: "#1f2529", line: "#2a3136", ink: "#f1f4f5", soft: "#a3adb3", faint: "#8b969d",
        accent: "#35d0ae", onAccent: "#04211a", tint: "#12302a", danger: "#ff8a70", dangerFill: "#d9482b", dangerTint: "#36190f", warn: "#f2b84b" }) : ({
        back: "#f4f6f6", card: "#ffffff", raised: "#eef1f1", line: "#dfe5e5", ink: "#11181a", soft: "#50605f", faint: "#647271",
        accent: "#0b7a66", onAccent: "#ffffff", tint: "#e0f2ed", danger: "#b3341a", dangerFill: "#c23b1e", dangerTint: "#fdece7", warn: "#8f5a00" })
    readonly property int quick: app.still ? 0 : 160
    readonly property int smooth: app.still ? 0 : 420
    readonly property var icons: ({
        backup: "M12 3v11m0 0l-4-4m4 4l4-4M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3",
        install: "M12 2.8l8 4.6v9.2l-8 4.6l-8-4.6V7.4zM4 7.4l8 4.6l8-4.6M12 12v9.2",
        restore: "M4 4v5h5M4.6 9A8 8 0 1 1 4 13.5",
        check: "M5 12.5l4.5 4.5L19 7.5",
        folder: "M3 7a2 2 0 0 1 2-2h4l2 2.5h8a2 2 0 0 1 2 2V17a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z",
        copy: "M9 9h10v11H9zM15 9V4H5v11h4",
        arrow: "M5 12h14m0 0l-6-6m6 6l-6 6",
        back: "M19 12H5m0 0l6-6m-6 6l6 6",
        help: "M9.2 9.2a2.9 2.9 0 1 1 4 2.7c-.8.4-1.2 1-1.2 1.9M12 17.3v.1M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18z",
        heart: "M12 20s-7.5-4.6-7.5-10a4.2 4.2 0 0 1 7.5-2.6a4.2 4.2 0 0 1 7.5 2.6c0 5.4-7.5 10-7.5 10z",
        info: "M12 11v6M12 7.4v.1M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18z",
        alert: "M12 3.5L22 20H2zM12 10v4.5M12 17.2v.1" })

    function showSupport() { giving.open() }
    onClosing: (e) => { if (app.running && !app.leaving) { e.accepted = false; app.askLeave() } }

    component Icon: Item {
        id: icon
        property string name; property color tone: win.c.ink; property real size: 22; property real weight: 1.8
        implicitWidth: size; implicitHeight: size
        Shape {
            width: 24; height: 24; scale: icon.size / 24; transformOrigin: Item.TopLeft
            preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeColor: icon.tone; strokeWidth: icon.weight; fillColor: "transparent"; capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
                PathSvg { path: win.icons[icon.name] || "" } }
        }
    }
    // Qt puts the extra line height below the text. The paddings share it between top and bottom, so text is level with the icons beside it.
    component Txt: Text { color: win.c.ink; font.family: "Inter"; font.pixelSize: 15; wrapMode: Text.Wrap; lineHeight: 1.3; textFormat: Text.PlainText
        readonly property real shift: (lineHeight - 1) * font.pixelSize * 1.21 / 2; topPadding: shift; bottomPadding: -shift }
    component Title: Txt { font.pixelSize: 30; font.weight: Font.DemiBold; font.letterSpacing: -.6; lineHeight: 1.15; Accessible.role: Accessible.Heading }
    component Btn: Button {
        id: b
        property string kind: "main"; property string glyph
        readonly property color fill: kind === "main" ? win.c.accent : kind === "danger" ? win.c.dangerFill : kind === "quiet" ? "transparent" : win.c.raised
        readonly property color ink: kind === "main" ? win.c.onAccent : kind === "danger" ? "#ffffff" : win.c.ink
        padding: 0; leftPadding: 20; rightPadding: 20; implicitHeight: 46; opacity: enabled ? 1 : .4
        font.family: "Inter"; font.pixelSize: 15; font.weight: Font.DemiBold; Accessible.name: text
        scale: down ? .975 : 1; Behavior on scale { NumberAnimation { duration: win.quick } }
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        background: Rectangle {
            radius: 12; color: b.kind === "quiet" && b.hovered ? win.c.raised : b.fill
            Rectangle { anchors.fill: parent; radius: 12; color: b.ink; opacity: b.hovered && b.kind !== "quiet" ? .09 : 0; Behavior on opacity { NumberAnimation { duration: win.quick } } }
            Rectangle { anchors.fill: parent; anchors.margins: -4; radius: 16; color: "transparent"; border.width: 2; border.color: win.c.accent; visible: b.visualFocus }
        }
        contentItem: Row { spacing: 10
            Icon { visible: b.glyph !== ""; name: b.glyph; tone: b.ink; size: 19; anchors.verticalCenter: parent.verticalCenter }
            Text { text: b.text; font: b.font; color: b.ink; anchors.verticalCenter: parent.verticalCenter } }
    }
    component Field: TextField {
        id: f
        implicitHeight: 48; leftPadding: 16; rightPadding: 16; color: win.c.ink; font.family: "Inter"; font.pixelSize: 16
        placeholderTextColor: win.c.faint; selectByMouse: true; selectionColor: win.c.accent; selectedTextColor: win.c.onAccent
        background: Rectangle { radius: 12; color: win.c.card; border.width: f.activeFocus ? 2 : 1; border.color: f.activeFocus ? win.c.accent : win.c.line }
    }
    component Meter: Rectangle {
        property real value: 0; property bool unknown: false
        implicitHeight: 8; radius: 4; color: win.c.raised; clip: true
        Accessible.role: Accessible.ProgressBar
        Rectangle { visible: !parent.unknown; height: parent.height; radius: 4; color: win.c.accent; width: Math.max(parent.value > 0 ? 8 : 0, parent.width * parent.value)
            Behavior on width { NumberAnimation { duration: win.smooth; easing.type: Easing.OutCubic } } }
        Rectangle { id: slide; visible: parent.unknown; height: parent.height; radius: 4; color: win.c.accent; width: parent.width * .28; x: parent.width * .1
            SequentialAnimation on x { running: slide.visible && !app.still; loops: Animation.Infinite
                NumberAnimation { from: -slide.width; to: slide.parent.width; duration: 1500; easing.type: Easing.InOutSine } } }
    }
    component Page: Item {
        id: p
        property string name
        readonly property bool here: app.page === name
        anchors.fill: parent; opacity: here ? 1 : 0; visible: opacity > 0; enabled: here
        transform: Translate { y: p.here ? 0 : 14; Behavior on y { NumberAnimation { duration: win.smooth; easing.type: Easing.OutCubic } } }
        Behavior on opacity { NumberAnimation { duration: p.here ? win.smooth : 0 } }
    }
    component Card: Rectangle { radius: 18; color: win.c.card; border.width: 1; border.color: win.c.line }

    // ---- top bar
    RowLayout {
        id: top; anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 44; rightMargin: 24; topMargin: 22 } height: 40; spacing: 12
        Rectangle { width: 30; height: 30; radius: 9; color: win.c.accent
            Column { anchors.centerIn: parent; spacing: 3
                Repeater { model: 3; Rectangle { width: 16; height: 3.4; radius: 1.7; color: win.c.onAccent; opacity: 1 - index * .25 } } } }
        Txt { text: "LincStation E1 Assistant"; font.weight: Font.DemiBold }
        Txt { text: app.version; color: win.c.faint; font.pixelSize: 13 }
        Item { Layout.fillWidth: true }
        Btn { kind: "quiet"; glyph: "help"; text: "Help"; onClicked: app.help() }
    }

    Item {
        id: body
        anchors { left: parent.left; right: parent.right; top: top.bottom; bottom: foot.top; leftMargin: 44; rightMargin: 44; topMargin: 22; bottomMargin: 20 }

        // ---- home
        Page { name: "home"
            Column { width: parent.width; spacing: 8
                Title { text: "What would you like to do?" }
                Txt { text: "Nothing is erased without your agreement, and the assistant never writes to your hard disks."; color: win.c.soft }
            }
            RowLayout { anchors { left: parent.left; right: parent.right; top: parent.top; topMargin: 98; bottom: safe.top; bottomMargin: 20 } spacing: 18
                Repeater { model: app.tasks
                    Card { id: card
                        required property var modelData
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1
                        border.color: area.containsMouse || activeFocus ? win.c.accent : win.c.line; activeFocusOnTab: true
                        Accessible.role: Accessible.Button; Accessible.name: modelData.title; Accessible.description: modelData.text
                        Keys.onReturnPressed: app.choose(modelData.key); Keys.onSpacePressed: app.choose(modelData.key)
                        transform: Translate { y: area.containsMouse ? -4 : 0; Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } } }
                        Behavior on border.color { ColorAnimation { duration: win.quick } }
                        ColumnLayout { anchors.fill: parent; anchors.margins: 24; spacing: 10
                            Rectangle { width: 50; height: 50; radius: 15; color: win.c.tint; Icon { anchors.centerIn: parent; name: card.modelData.key; tone: win.c.accent; size: 25 } }
                            Txt { Layout.fillWidth: true; Layout.topMargin: 10; text: card.modelData.title; font.pixelSize: 20; font.weight: Font.DemiBold; lineHeight: 1.2 }
                            Txt { Layout.fillWidth: true; text: card.modelData.text; color: win.c.soft }
                            Item { Layout.fillHeight: true }
                            RowLayout { Layout.fillWidth: true
                                Txt { Layout.fillWidth: true; text: card.modelData.time; color: win.c.faint; font.pixelSize: 14 }
                                Icon { name: "arrow"; tone: win.c.accent; size: 21; transform: Translate { x: area.containsMouse ? 4 : 0; Behavior on x { NumberAnimation { duration: 180 } } } } }
                        }
                        MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: app.choose(card.modelData.key) }
                    } }
            }
            Card { id: safe; anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 84
                RowLayout { anchors.fill: parent; anchors.leftMargin: 24; anchors.rightMargin: 18; spacing: 16
                    Icon { name: "folder"; tone: app.hasBackup && !app.lastCopy ? win.c.warn : win.c.soft }
                    ColumnLayout { Layout.fillWidth: true; spacing: 0
                        Txt { Layout.fillWidth: true; font.weight: Font.Medium; text: !app.hasBackup ? "Your backup will be kept here" : app.lastCopy ? "Backup ready, second copy made on " + app.lastCopy : "Backup ready. Make a second copy: if this PC breaks, you lose it." }
                        Txt { Layout.fillWidth: true; text: app.folder; color: win.c.faint; font.pixelSize: 13; elide: Text.ElideMiddle; wrapMode: Text.NoWrap }
                    }
                    Btn { kind: "soft"; text: "Change folder"; onClicked: pickFolder.open() }
                    Btn { visible: app.hasBackup; glyph: "copy"; kind: app.lastCopy ? "soft" : "main"; text: "Copy the backup"; onClicked: pickCopy.open() }
                } }
        }

        // ---- checklist
        Page { name: "before"
            ColumnLayout { width: Math.min(parent.width, 680); spacing: 12
                Title { text: "Before you start"; Layout.bottomMargin: -4 }
                Txt { text: "Please check these points."; color: win.c.soft; Layout.bottomMargin: 8 }
                Repeater { model: app.points
                    Card { required property string modelData; Layout.fillWidth: true; implicitHeight: line.implicitHeight + 28
                        RowLayout { id: line; anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 18 } spacing: 14
                            Rectangle { width: 26; height: 26; radius: 13; color: win.c.tint; Icon { anchors.centerIn: parent; name: "check"; tone: win.c.accent; size: 15; weight: 2.6 } }
                            Txt { text: modelData; Layout.fillWidth: true } } } }
                Row { spacing: 12; Layout.topMargin: 14
                    Btn { text: "Everything is ready"; onClicked: app.connectPage() }
                    Btn { kind: "quiet"; glyph: "back"; text: "Back"; onClicked: app.go("home") } }
            }
        }

        // ---- address and password
        Page { name: "connect"
            onHereChanged: if (here) { address.text = ""; password.text = "" }
            Connections { target: app; function onFound(ip) { if (ip && !address.text) address.text = ip } }
            ColumnLayout { width: Math.min(parent.width, 560); spacing: 8
                Title { text: "Connect to your NAS" }
                Txt { Layout.fillWidth: true; Layout.bottomMargin: 14; color: win.c.soft; text: app.needPassword ? "The assistant uses the Console password to talk to LincOS." : "The assistant already has the key. You can leave the password empty." }
                Txt { text: "Address of the NAS"; font.weight: Font.Medium }
                Field { id: address; Layout.fillWidth: true; placeholderText: "For example 192.168.1.50"; Accessible.name: "Address of the NAS" }
                Row { spacing: 10; Layout.bottomMargin: 14
                    Rectangle { width: 9; height: 9; radius: 5; anchors.verticalCenter: parent.verticalCenter; color: app.search === "found" ? win.c.accent : app.search === "none" ? win.c.warn : win.c.faint
                        SequentialAnimation on opacity { running: app.search === "looking" && !app.still; loops: Animation.Infinite; alwaysRunToEnd: true; NumberAnimation { to: .25; duration: 600 } NumberAnimation { to: 1; duration: 600 } } }
                    Txt { color: win.c.soft; font.pixelSize: 14; text: app.search === "found" ? "Your NAS was found." : app.search === "none" ? "Not found. Type the address you use in your browser." : "Looking for your NAS..." } }
                Txt { text: "Console password"; font.weight: Font.Medium }
                Field { id: password; Layout.fillWidth: true; Accessible.name: "Console password"; onAccepted: begin.clicked() }
                Txt { Layout.fillWidth: true; color: win.c.soft; font.pixelSize: 14; text: "In LincOS, open the menu at the top left, then Console, and switch on Service Status. If the password does not appear, click Reset." }
                Row { spacing: 12; Layout.topMargin: 20
                    Btn { id: begin; text: "Start"; enabled: address.text.trim() !== ""; onClicked: if (enabled) app.start(address.text, password.text) }
                    Btn { kind: "soft"; text: "Show me how"; onClicked: app.help() }
                    Btn { kind: "quiet"; glyph: "back"; text: "Back"; onClicked: app.go("before") } }
            }
        }

        // ---- progress
        Page { name: "working"
            RowLayout { anchors.fill: parent; spacing: 22
                Card { Layout.preferredWidth: 316; Layout.fillHeight: true
                    ColumnLayout { anchors.fill: parent; anchors.margins: 24; spacing: 0
                        Item { Layout.alignment: Qt.AlignHCenter; width: 164; height: 164; Layout.bottomMargin: 20
                            property real share: app.share; Behavior on share { NumberAnimation { duration: win.smooth * 1.5; easing.type: Easing.OutCubic } }
                            id: ring
                            Shape { anchors.fill: parent; preferredRendererType: Shape.CurveRenderer
                                ShapePath { strokeColor: win.c.raised; strokeWidth: 12; fillColor: "transparent"; PathAngleArc { centerX: 82; centerY: 82; radiusX: 75; radiusY: 75; startAngle: 0; sweepAngle: 360 } }
                                ShapePath { strokeColor: win.c.accent; strokeWidth: 12; fillColor: "transparent"; capStyle: ShapePath.RoundCap; PathAngleArc { centerX: 82; centerY: 82; radiusX: 75; radiusY: 75; startAngle: -90; sweepAngle: Math.max(ring.share * 360, .5) } } }
                            Column { anchors.centerIn: parent; spacing: 0
                                Txt { anchors.horizontalCenter: parent.horizontalCenter; text: Math.floor(app.share * 100) + "%"; font.pixelSize: 38; font.weight: Font.DemiBold; font.letterSpacing: -1; font.features: ({ "tnum": 1 }); lineHeight: 1 }
                                Txt { anchors.horizontalCenter: parent.horizontalCenter; text: "of the whole task"; color: win.c.faint; font.pixelSize: 12 } } }
                        Repeater { model: app.stepCount
                            RowLayout { id: step
                                required property int index
                                readonly property var it: app.steps[index] || ({ title: "", state: "todo", time: "" })
                                Layout.fillWidth: true; Layout.fillHeight: true; Layout.maximumHeight: 48; spacing: 12
                                Rectangle { width: 24; height: 24; radius: 12; color: step.it.state === "done" ? win.c.accent : step.it.state === "now" ? win.c.tint : "transparent"; border.width: step.it.state === "done" ? 0 : 2; border.color: step.it.state === "now" ? win.c.accent : win.c.line
                                    Behavior on color { ColorAnimation { duration: win.smooth } }
                                    Icon { anchors.centerIn: parent; name: "check"; tone: win.c.onAccent; size: 14; weight: 3; scale: step.it.state === "done" ? 1 : 0; Behavior on scale { NumberAnimation { duration: win.smooth; easing.type: Easing.OutBack } } }
                                    Rectangle { anchors.centerIn: parent; width: 8; height: 8; radius: 4; color: win.c.accent; visible: step.it.state === "now"
                                        SequentialAnimation on scale { running: step.it.state === "now" && !app.still; loops: Animation.Infinite; NumberAnimation { to: .5; duration: 700; easing.type: Easing.InOutSine } NumberAnimation { to: 1; duration: 700; easing.type: Easing.InOutSine } } } }
                                Txt { Layout.fillWidth: true; text: step.it.title; font.pixelSize: 14; font.weight: step.it.state === "now" ? Font.DemiBold : Font.Normal; color: step.it.state === "todo" ? win.c.faint : win.c.ink; lineHeight: 1.1 }
                                Txt { text: step.it.time; font.pixelSize: 13; color: win.c.faint; font.features: ({ "tnum": 1 }) } } }
                        Item { Layout.fillHeight: true }
                    }
                }
                // The margins put the ink of the first and last line, not their boxes, level with the card on the left.
                ColumnLayout { Layout.fillWidth: true; Layout.fillHeight: true; Layout.topMargin: -5; Layout.bottomMargin: -4; spacing: 16
                    Column { Layout.fillWidth: true; spacing: 6
                        Txt { text: app.count; color: win.c.accent; font.pixelSize: 14; font.weight: Font.DemiBold }
                        Title { width: parent.width; text: app.heading; font.pixelSize: 28 }
                        Txt { width: parent.width; text: app.note; color: win.c.soft } }
                    Column { Layout.fillWidth: true; spacing: 10
                        Meter { width: parent.width; value: app.fraction; unknown: app.fraction < 0 }
                        Txt { width: parent.width; text: app.detail; color: win.c.soft; font.pixelSize: 14; font.features: ({ "tnum": 1 }) } }
                    RowLayout { Layout.fillWidth: true; spacing: 14
                        Repeater { model: [["Time spent", app.spent], ["Time left, estimate", app.left], ["Speed now", app.speed]]
                            Card { required property var modelData; Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 82
                                Column { anchors { left: parent.left; verticalCenter: parent.verticalCenter; leftMargin: 18 } spacing: 3
                                    Txt { text: modelData[0]; color: win.c.faint; font.pixelSize: 13 }
                                    Txt { text: modelData[1]; font.pixelSize: 20; font.weight: Font.DemiBold; font.features: ({ "tnum": 1 }); lineHeight: 1.1 } } } } }
                    Card { Layout.fillWidth: true; Layout.fillHeight: true
                        Txt { id: speedTitle; anchors { left: parent.left; top: parent.top; margins: 18 } text: "Copy speed"; font.weight: Font.Medium; font.pixelSize: 14 }
                        Txt { anchors { right: parent.right; baseline: speedTitle.baseline; rightMargin: 18 } text: app.chartNote; color: win.c.faint; font.pixelSize: 13; font.features: ({ "tnum": 1 }) }
                        Txt { anchors.centerIn: parent; visible: app.chart.length < 2; text: "No large copy at the moment"; color: win.c.faint; font.pixelSize: 14 }
                        Item { id: plot; anchors { fill: parent; leftMargin: 18; rightMargin: 18; topMargin: 50; bottomMargin: 18 } visible: app.chart.length > 1
                            function points(closed) { const r = app.chart.map(q => Qt.point(q.x * width, height - q.y * (height - 4))); return closed ? [Qt.point(0, height)].concat(r, [Qt.point(width, height)]) : r }
                            Rectangle { width: parent.width; height: 1; anchors.bottom: parent.bottom; color: win.c.line }
                            Shape { anchors.fill: parent; preferredRendererType: Shape.CurveRenderer
                                ShapePath { strokeColor: "transparent"; strokeWidth: 0; fillGradient: LinearGradient { y1: 0; y2: plot.height; x1: 0; x2: 0; GradientStop { position: 0; color: Qt.alpha(win.c.accent, .32) } GradientStop { position: 1; color: Qt.alpha(win.c.accent, .02) } } PathPolyline { path: plot.points(true) } }
                                ShapePath { strokeColor: win.c.accent; strokeWidth: 2.4; fillColor: "transparent"; joinStyle: ShapePath.RoundJoin; PathPolyline { path: plot.points(false) } } } } }
                    Row { spacing: 10; Icon { name: "alert"; tone: win.c.warn; size: 19; anchors.verticalCenter: parent.verticalCenter } Txt { anchors.verticalCenter: parent.verticalCenter; text: app.warning; font.pixelSize: 14; color: win.c.soft } }
                }
            }
        }

        // ---- result
        Page { name: "result"
            RowLayout { id: head; spacing: 18; width: parent.width
                Rectangle { width: 54; height: 54; radius: 27; color: app.ok ? win.c.accent : win.c.dangerTint; scale: app.page === "result" ? 1 : .4; Behavior on scale { NumberAnimation { duration: app.still ? 0 : 600; easing.type: Easing.OutBack } }
                    Icon { anchors.centerIn: parent; name: app.ok ? "check" : "alert"; tone: app.ok ? win.c.onAccent : win.c.danger; size: 27; weight: 2.4 } }
                Column { Layout.fillWidth: true
                    Title { text: app.ok ? "Finished" : "The assistant stopped" }
                    Txt { visible: app.ok; text: "Total time: " + app.spent; color: win.c.faint; font.pixelSize: 14 } } }
            ScrollView { id: scroll; anchors { left: parent.left; right: parent.right; top: head.bottom; bottom: actions.top; topMargin: 20; bottomMargin: 20 } contentWidth: availableWidth; clip: true
                ColumnLayout { width: scroll.availableWidth; spacing: 14
                    Txt { Layout.fillWidth: true; Layout.maximumWidth: 760; text: app.message; color: win.c.soft }
                    RowLayout { Layout.fillWidth: true; spacing: 14; visible: app.values.length > 0
                        Repeater { model: app.values
                            Card { required property var modelData; Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 84
                                RowLayout { anchors.fill: parent; anchors.leftMargin: 22; anchors.rightMargin: 10
                                    Column { Layout.fillWidth: true; spacing: 2
                                        Txt { text: modelData.name; color: win.c.faint; font.pixelSize: 13 }
                                        Txt { text: modelData.value; font.pixelSize: 19; font.weight: Font.DemiBold } }
                                    Btn { kind: "quiet"; glyph: done.running ? "check" : "copy"; text: done.running ? "Copied" : "Copy"; onClicked: { app.clip(modelData.value); done.restart() } Timer { id: done; interval: 1600 } } } } } }
                    Txt { visible: app.disks.length > 0; text: "Health of your disks"; font.weight: Font.DemiBold; Layout.topMargin: 8 }
                    Repeater { model: app.disks
                        Card { required property var modelData; Layout.fillWidth: true; implicitHeight: disk.implicitHeight + 26; color: modelData.bad ? win.c.dangerTint : win.c.card
                            RowLayout { id: disk; anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 20 } spacing: 14
                                Icon { name: modelData.bad ? "alert" : "check"; tone: modelData.bad ? win.c.danger : win.c.accent; size: 21 }
                                Txt { Layout.fillWidth: true; text: modelData.text; font.pixelSize: 14 } } } }
                }
            }
            Row { id: actions; anchors.bottom: parent.bottom; spacing: 12
                Btn { visible: app.link !== ""; text: app.link; onClicked: app.openLink() }
                Btn { visible: app.ok && app.hasBackup; kind: app.link === "" ? "main" : "soft"; glyph: "copy"; text: "Copy the backup"; onClicked: pickCopy.open() }
                Btn { visible: app.ok; kind: "soft"; glyph: "folder"; text: "Open the backup folder"; onClicked: app.openFolder() }
                Btn { kind: app.ok ? "quiet" : "main"; text: "Home"; onClicked: app.go("home") }
                Btn { visible: !app.ok; kind: "soft"; glyph: "alert"; text: "Report a problem"; onClicked: app.report() }
                Btn { visible: !app.ok; kind: "quiet"; text: "Help"; onClicked: app.help() } }
        }

        // ---- credits
        Page { name: "credits"
            ColumnLayout { anchors.fill: parent; spacing: 14
                Title { text: "Credits"; Layout.bottomMargin: -6 }
                Card { Layout.fillWidth: true; Layout.topMargin: 10; implicitHeight: 148; border.color: win.c.accent
                    RowLayout { anchors.fill: parent; anchors.margins: 28; spacing: 22
                        Rectangle { width: 64; height: 64; radius: 19; color: win.c.accent
                            Column { anchors.centerIn: parent; spacing: 6
                                Repeater { model: 3; Rectangle { width: 34; height: 7; radius: 3.5; color: win.c.onAccent; opacity: 1 - index * .25 } } } }
                        Column { Layout.fillWidth: true; spacing: 4
                            Txt { text: "LincStation E1 Assistant"; font.pixelSize: 22; font.weight: Font.DemiBold; lineHeight: 1.2 }
                            Txt { width: parent.width; text: "Made by molotovah. Free, with open source code under the MIT licence."; color: win.c.soft } }
                        Btn { kind: "soft"; text: "GitHub"; onClicked: app.open(app.home) }
                        Btn { glyph: "heart"; text: "Support"; onClicked: giving.open() } } }
                Txt { text: "Built with"; font.weight: Font.Medium; color: win.c.soft; font.pixelSize: 14; Layout.topMargin: 12 }
                Card { Layout.fillWidth: true; implicitHeight: parts.implicitHeight + 28
                    Column { id: parts; anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 20; rightMargin: 20 } spacing: 8
                        Repeater { model: app.credits
                            Item { id: cr; required property var modelData; width: parent.width; height: 24; activeFocusOnTab: true
                                Accessible.role: Accessible.Link; Accessible.name: modelData.name; Keys.onReturnPressed: app.open(modelData.url)
                                Row { anchors.fill: parent
                                    Txt { width: 260; anchors.verticalCenter: parent.verticalCenter; text: cr.modelData.name; font.pixelSize: 13; font.underline: go.containsMouse || cr.activeFocus }
                                    Txt { width: parent.width - 260; anchors.verticalCenter: parent.verticalCenter; text: cr.modelData.text; color: win.c.faint; font.pixelSize: 13; elide: Text.ElideRight; wrapMode: Text.NoWrap } }
                                MouseArea { id: go; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: app.open(cr.modelData.url) } } } } }
                Txt { Layout.fillWidth: true; color: win.c.faint; font.pixelSize: 12; text: "LincStation and OpenMediaVault belong to their owners, who do not take part in this project." }
                Item { Layout.fillHeight: true }
                Row { spacing: 12
                    Btn { kind: "soft"; glyph: "back"; text: "Back"; onClicked: app.closeCredits() }
                    Btn { kind: "soft"; glyph: "alert"; text: "Report a problem"; onClicked: app.report() }
                    Btn { kind: "quiet"; text: "All licences"; onClicked: app.open(app.licences) } }
            }
        }
    }

    // ---- bottom band, on every page
    component Small: Btn { implicitHeight: 28; leftPadding: 10; rightPadding: 10; font.pixelSize: 13; font.weight: Font.Medium }
    Rectangle {
        id: foot; anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 40; color: win.c.card
        Rectangle { width: parent.width; height: 1; color: win.c.line }
        RowLayout { anchors.fill: parent; anchors.leftMargin: 44; anchors.rightMargin: 34; spacing: 4
            Txt { text: "LincStation E1 Assistant, made by molotovah"; color: win.c.soft; font.pixelSize: 13 }
            Small { kind: "quiet"; text: "Credits"; onClicked: app.go("credits") }
            Item { Layout.fillWidth: true }
            Small { id: thanks; kind: "quiet"; glyph: "heart"; text: "Support this project"; onClicked: giving.opened ? giving.close() : giving.open() }
        }
        Popup { id: giving; x: parent.width - width - 44; y: -height - 10; padding: 20; focus: true; closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent
            background: Rectangle { radius: 16; color: win.c.card; border.width: 1; border.color: win.c.line }
            contentItem: Column { spacing: 14
                Txt { width: 270; text: "This assistant is free. If it helped you, you can support its author."; color: win.c.soft; font.pixelSize: 14 }
                Row { spacing: 10
                    Repeater { model: app.support
                        Btn { required property var modelData; kind: "soft"; text: modelData.name; onClicked: { app.open(modelData.url); giving.close() } } } } }
        }
    }

    // ---- questions
    Rectangle { id: veil; anchors.fill: parent; color: "#000000"; opacity: app.question ? .5 : 0; visible: opacity > 0; Behavior on opacity { NumberAnimation { duration: win.quick } } MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: (w) => w.accepted = true } }
    FocusScope { anchors.centerIn: parent; width: 580; height: box.height; visible: opacity > 0; focus: app.question !== ""; opacity: app.question ? 1 : 0; scale: app.question ? 1 : .96
        Behavior on opacity { NumberAnimation { duration: win.quick } } Behavior on scale { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
        Connections { target: app; function onQuestionChanged() { word.text = ""; if (app.question === "erase") word.forceActiveFocus(); else no.forceActiveFocus() } }
        Keys.onEscapePressed: app.answer(false)
        Card { id: box; width: parent.width; height: inside.implicitHeight + 60; border.width: 0; radius: 22; Accessible.role: Accessible.Dialog; Accessible.name: app.questionTitle
            ColumnLayout { id: inside; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 30 } spacing: 14
                Title { Layout.fillWidth: true; text: app.questionTitle; font.pixelSize: 24 }
                Txt { Layout.fillWidth: true; text: app.questionText; color: win.c.soft }
                Txt { visible: app.question === "erase"; text: "To continue, type ERASE"; color: win.c.danger; font.weight: Font.DemiBold; Layout.topMargin: 4 }
                Field { id: word; visible: app.question === "erase"; Layout.fillWidth: true; Accessible.name: "Type ERASE to continue"; onAccepted: if (yes.enabled) app.answer(true) }
                Row { spacing: 12; Layout.topMargin: 8
                    Btn { id: yes; kind: app.question === "erase" || app.question === "leave" ? "danger" : "main"; enabled: app.question !== "erase" || word.text.trim().toUpperCase() === "ERASE"; text: app.question === "erase" ? "Erase and continue" : app.question === "retry" ? "Retry" : app.question === "leave" ? "Close anyway" : "Yes"; onClicked: app.answer(true) }
                    Btn { id: no; kind: "soft"; text: app.question === "yesno" ? "No" : app.question === "leave" ? "Keep working" : "Cancel"; onClicked: app.answer(false) } }
            } }
    }
    FolderDialog { id: pickFolder; title: "Where should the backup be kept?"; onAccepted: app.setFolder(selectedFolder) }
    FolderDialog { id: pickCopy; title: "Choose a USB disk, a network folder or a cloud folder"; onAccepted: app.copyTo(selectedFolder) }
}
