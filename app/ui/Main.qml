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
    readonly property bool low: height < 700 // a small laptop screen: leave out what is not needed
    // One accent colour, and neutral greys for everything else.
    readonly property var c: dark ? ({
        back: "#0e1113", card: "#171b1e", raised: "#1f2529", line: "#2a3136", ink: "#f1f4f5", soft: "#a3adb3", faint: "#8b969d",
        accent: "#35d0ae", onAccent: "#04211a", tint: "#12302a", danger: "#ff8a70", dangerFill: "#d9482b", dangerTint: "#36190f", warn: "#f2b84b" }) : ({
        back: "#f4f6f6", card: "#ffffff", raised: "#eef1f1", line: "#dfe5e5", ink: "#11181a", soft: "#50605f", faint: "#647271",
        accent: "#0b7a66", onAccent: "#ffffff", tint: "#e0f2ed", danger: "#b3341a", dangerFill: "#c23b1e", dangerTint: "#fdece7", warn: "#8f5a00" })
    readonly property int quick: app.still ? 0 : 160
    readonly property int smooth: app.still ? 0 : 420
    readonly property var icons: ({
        screen: "M4 5h16v11H4zM9 20h6M12 16v4",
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

    // ---- picture of the inside of the NAS
    readonly property var systems: ({
        stock: { name: "LincOS", role: "The original system" }, recovery: { name: "Rescue system", role: "Runs in memory, for copies" },
        installed: { name: "OpenMediaVault", role: "Your new system" }, unknown: { name: "Not ready", role: "Will be written again" } })
    component Slot: Rectangle { id: slot
        property string letter; property var info: ({}); property bool mirrored: false
        readonly property var system: win.systems[info.holds || "unknown"]
        readonly property bool lit: !!(info.running || info.busy || (info.next && app.nasMap.power === "restarting"))
        Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true; radius: 12; clip: true
        color: win.c.raised; border.width: 1; border.color: lit ? win.c.accent : win.c.line; Behavior on border.color { ColorAnimation { duration: win.smooth } }
        Accessible.role: Accessible.StaticText; Accessible.name: "Slot " + letter + ": " + system.name + ", " + state.text
        Rectangle { anchors.fill: parent; anchors.margins: 1; radius: 11; opacity: slot.lit ? 1 : 0; Behavior on opacity { NumberAnimation { duration: win.smooth } }
            gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: slot.mirrored ? 1 : 0; color: Qt.alpha(win.c.accent, 0) } GradientStop { position: slot.mirrored ? 0 : 1; color: Qt.alpha(win.c.accent, .16) } } }
        // A light that sweeps over the slot while it is written.
        Rectangle { id: sweep; visible: !!slot.info.busy; width: 70; height: parent.height; x: parent.width * .4
            gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Qt.alpha(win.c.accent, 0) } GradientStop { position: .9; color: Qt.alpha(win.c.accent, .28) } GradientStop { position: 1; color: win.c.accent } }
            NumberAnimation on x { running: sweep.visible && !app.still; loops: Animation.Infinite; from: -70; to: slot.width; duration: 1400 } }
        ColumnLayout { anchors.fill: parent; anchors.margins: 12; spacing: 2
            RowLayout { Layout.fillWidth: true
                Txt { text: "SLOT " + slot.letter; font.pixelSize: 11; font.weight: Font.DemiBold; font.letterSpacing: 1.6; color: slot.lit ? win.c.accent : win.c.faint; Layout.fillWidth: true }
                Rectangle { width: 6; height: 6; radius: 3; color: slot.lit ? win.c.accent : win.c.faint
                    SequentialAnimation on opacity { running: slot.lit && !app.still; loops: Animation.Infinite; alwaysRunToEnd: true; NumberAnimation { to: .3; duration: 700 } NumberAnimation { to: 1; duration: 700 } } }
                Txt { id: state; font.pixelSize: 11; color: slot.lit ? win.c.accent : win.c.faint; text: slot.info.busy ? "Writing" : slot.info.running ? "Running" : slot.info.next ? (app.nasMap.power === "restarting" ? "Starting" : "Starts next") : slot.info.holds === "unknown" ? "Empty" : "Standby" } }
            Txt { Layout.fillWidth: true; text: slot.system.name; font.pixelSize: 16; font.weight: Font.DemiBold; lineHeight: 1.15; elide: Text.ElideRight; wrapMode: Text.NoWrap }
            Txt { Layout.fillWidth: true; text: slot.system.role; font.pixelSize: 12; color: win.c.soft; elide: Text.ElideRight; wrapMode: Text.NoWrap }
            Item { Layout.fillHeight: true }
            // Up to sixteen cells, fewer in a small window: the part of the slot that is used.
            Row { id: gauge; spacing: 2; readonly property int cells: Math.max(5, Math.min(16, Math.floor((slot.width - 112) / 7))); visible: (slot.info.used || 0) > 0
                Repeater { model: gauge.cells; Rectangle { required property int index; width: 5; height: 5; radius: 1; anchors.verticalCenter: parent.verticalCenter; color: index < Math.round(gauge.cells * slot.info.used / slot.info.size) ? win.c.accent : win.c.line } }
                Item { width: 6; height: 1 }
                Txt { anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 11; color: win.c.faint; lineHeight: 1; text: slot.info.used ? Math.round(slot.info.used / 1e6) + " of " + Math.round(slot.info.size / 1e6) + " MB" : "" } }
        } }
    component Stream: Row { id: flow; spacing: 7 // where the data comes from and where it goes
        readonly property var ends: app.flow === "in" ? ["NAS", "This PC"] : app.flow === "web" ? ["Internet", "This PC"] : ["This PC", "NAS"]
        Txt { text: flow.ends[0]; font.pixelSize: 12; color: win.c.soft; anchors.verticalCenter: parent.verticalCenter }
        Row { spacing: 4; anchors.verticalCenter: parent.verticalCenter
            Repeater { model: 6
                Rectangle { id: packet; required property int index; width: 5; height: 5; radius: 1.5; color: win.c.accent; opacity: app.still ? .25 + index * .15 : .2
                    SequentialAnimation on opacity { running: flow.visible && !app.still; loops: Animation.Infinite
                        PauseAnimation { duration: packet.index * 110 } NumberAnimation { to: 1; duration: 110 } NumberAnimation { to: .2; duration: 420 } PauseAnimation { duration: (5 - packet.index) * 110 + 160 } } } } }
        Txt { text: flow.ends[1]; font.pixelSize: 12; color: win.c.soft; anchors.verticalCenter: parent.verticalCenter } }
    component Trace: Item { // the line between the middle and a slot; a spark runs along it towards the slot that starts
        id: trace; property bool lit; property bool moving; property bool backwards
        Layout.preferredWidth: 26; Layout.fillHeight: true
        Rectangle { width: parent.width; height: 2; anchors.verticalCenter: parent.verticalCenter; color: trace.lit ? win.c.accent : win.c.line; Behavior on color { ColorAnimation { duration: win.smooth } } }
        Rectangle { id: spark; visible: trace.moving; width: 8; height: 8; radius: 4; color: win.c.accent; anchors.verticalCenter: parent.verticalCenter; x: 9
            NumberAnimation on x { running: spark.visible && !app.still; loops: Animation.Infinite; from: trace.backwards ? 26 : -8; to: trace.backwards ? -8 : 26; duration: 700 } } }
    component Hub: RowLayout { id: hub; spacing: 0; Layout.fillHeight: true
        readonly property bool restarting: app.nasMap.power === "restarting"
        readonly property var a: app.nasMap.a || ({}); readonly property var b: app.nasMap.b || ({})
        Trace { lit: hub.restarting ? !!hub.a.next : !!hub.a.running; moving: hub.restarting && !!hub.a.next; backwards: true }
        Item { implicitWidth: 76; implicitHeight: 76; Layout.alignment: Qt.AlignVCenter
            // Two arcs turn against each other while the NAS restarts, and close to a circle when it runs.
            Shape { id: outer; anchors.fill: parent; preferredRendererType: Shape.CurveRenderer
                ShapePath { strokeColor: win.c.line; strokeWidth: 3; fillColor: "transparent"; PathAngleArc { centerX: 38; centerY: 38; radiusX: 35; radiusY: 35; startAngle: 0; sweepAngle: 360 } }
                ShapePath { strokeColor: win.c.accent; strokeWidth: 3; fillColor: "transparent"; capStyle: ShapePath.RoundCap
                    PathAngleArc { centerX: 38; centerY: 38; radiusX: 35; radiusY: 35; startAngle: -90; sweepAngle: hub.restarting ? 100 : 360; Behavior on sweepAngle { NumberAnimation { duration: win.smooth * 2; easing.type: Easing.OutCubic } } } }
                RotationAnimation on rotation { running: hub.restarting && !app.still; loops: Animation.Infinite; from: 0; to: 360; duration: 1300; onStopped: outer.rotation = 0 } }
            Shape { id: inner; anchors.fill: parent; visible: hub.restarting; preferredRendererType: Shape.CurveRenderer
                ShapePath { strokeColor: Qt.alpha(win.c.accent, .5); strokeWidth: 2; fillColor: "transparent"; capStyle: ShapePath.RoundCap; PathAngleArc { centerX: 38; centerY: 38; radiusX: 28; radiusY: 28; startAngle: 60; sweepAngle: 150 } }
                RotationAnimation on rotation { running: inner.visible && !app.still; loops: Animation.Infinite; from: 360; to: 0; duration: 2100 } }
            Column { anchors.centerIn: parent; spacing: 2
                Repeater { model: 3
                    Rectangle { id: led; required property int index; anchors.horizontalCenter: parent.horizontalCenter; width: 24; height: 5; radius: 2.5; color: win.c.accent; opacity: hub.restarting ? .25 : 1 - index * .25
                        // The three bars of the logo light up one after the other.
                        SequentialAnimation on opacity { running: hub.restarting && !app.still; loops: Animation.Infinite; onStopped: led.opacity = Qt.binding(() => hub.restarting ? .25 : 1 - led.index * .25)
                            PauseAnimation { duration: (2 - led.index) * 220 } NumberAnimation { to: 1; duration: 220 } PauseAnimation { duration: 260 } NumberAnimation { to: .2; duration: 320 } PauseAnimation { duration: led.index * 220 } } } }
                Txt { anchors.horizontalCenter: parent.horizontalCenter; text: hub.restarting ? "RESTART" : "E1"; font.pixelSize: 9; font.weight: Font.DemiBold; font.letterSpacing: 1; color: win.c.soft; lineHeight: 1 } } }
        Trace { lit: hub.restarting ? !!hub.b.next : !!hub.b.running; moving: hub.restarting && !!hub.b.next } }
    component Memory: Rectangle { id: memory; implicitHeight: 44; radius: 12; color: win.c.raised; border.width: 1; border.color: app.nasMap.mainBusy ? win.c.accent : win.c.line; clip: true
        Rectangle { id: wave; visible: !!app.nasMap.mainBusy; width: 120; height: parent.height; x: parent.width * .4
            gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Qt.alpha(win.c.accent, 0) } GradientStop { position: 1; color: Qt.alpha(win.c.accent, .4) } }
            NumberAnimation on x { running: wave.visible && !app.still; loops: Animation.Infinite; from: -120; to: memory.width; duration: 1800 } }
        Rectangle { visible: !!app.nasMap.mainBusy && app.fraction >= 0; width: parent.width * Math.max(app.fraction, 0); height: 3; anchors.bottom: parent.bottom; color: win.c.accent; Behavior on width { NumberAnimation { duration: win.smooth } } }
        RowLayout { anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12; spacing: 12
            Txt { text: "INTERNAL MEMORY"; font.pixelSize: 11; font.weight: Font.DemiBold; font.letterSpacing: 1.6; color: app.nasMap.mainBusy ? win.c.accent : win.c.faint }
            Txt { Layout.fillWidth: true; font.pixelSize: 13; font.weight: Font.DemiBold; text: { const m = app.nasMap.main; return !m || m === "unknown" ? "Being replaced" : win.systems[m].name + (app.nasMap.mainBusy ? ", being written" : "") } }
            Txt { font.pixelSize: 12; color: win.c.faint; text: app.nasMap.size ? (app.nasMap.size / 1e9).toFixed(1) + " GB" : "" } } }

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
                        required property int index
                        property real arrive: 1; opacity: arrive
                        transform: [Translate { y: area.containsMouse ? -4 : 0; Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } } }, Translate { y: (1 - card.arrive) * 26 }]
                        SequentialAnimation { running: app.page === "home" && !app.still; PropertyAction { target: card; property: "arrive"; value: 0 } PauseAnimation { duration: 60 + card.index * 90 }
                            NumberAnimation { target: card; property: "arrive"; to: 1; duration: 420; easing.type: Easing.OutCubic } }
                        Behavior on border.color { ColorAnimation { duration: win.quick } }
                        ColumnLayout { anchors.fill: parent; anchors.margins: 24; spacing: 10
                            Rectangle { width: 50; height: 50; radius: 15; color: win.c.tint; 
                                Icon { id: sign; anchors.centerIn: parent; name: card.modelData.key; tone: win.c.accent; size: 25; property real swing: 0
                                    anchors.verticalCenterOffset: card.modelData.key === "backup" ? swing * 3 : 0; scale: card.modelData.key === "install" ? 1 + swing * .14 : 1
                                    SequentialAnimation on swing { running: area.containsMouse && card.modelData.key !== "restore" && !app.still; loops: Animation.Infinite; alwaysRunToEnd: true
                                        NumberAnimation { to: 1; duration: 420; easing.type: Easing.InOutSine } NumberAnimation { to: 0; duration: 420; easing.type: Easing.InOutSine } }
                                    RotationAnimation on rotation { running: area.containsMouse && card.modelData.key === "restore" && !app.still; from: 0; to: -360; duration: 900; easing.type: Easing.InOutCubic; onStopped: sign.rotation = 0 } } }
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
                    Card { id: point; required property string modelData; required property int index; property real arrive: 1; Layout.fillWidth: true; implicitHeight: line.implicitHeight + 28
                        SequentialAnimation { running: app.page === "before" && !app.still; PropertyAction { target: point; property: "arrive"; value: 0 } PauseAnimation { duration: 260 + point.index * 150 }
                            NumberAnimation { target: point; property: "arrive"; to: 1; duration: 380; easing.type: Easing.OutBack } }
                        RowLayout { id: line; anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 18 } spacing: 14
                            Rectangle { width: 26; height: 26; radius: 13; color: win.c.tint; Icon { scale: point.arrive; anchors.centerIn: parent; name: "check"; tone: win.c.accent; size: 15; weight: 2.6 } }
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
            ColumnLayout { width: Math.min(parent.width - 372, 560); spacing: 8
                Title { text: "Connect to your NAS" }
                Txt { Layout.fillWidth: true; Layout.bottomMargin: 14; color: win.c.soft; text: app.needPassword ? "The assistant uses the Console password to talk to LincOS." : "The assistant already has the key. You can leave the password empty." }
                Txt { text: "Address of the NAS"; font.weight: Font.Medium }
                Field { id: address; Layout.fillWidth: true; placeholderText: "For example 192.168.1.50"; Accessible.name: "Address of the NAS" }
                Item { height: 6 }
                Txt { text: "Console password"; font.weight: Font.Medium }
                Field { id: password; Layout.fillWidth: true; Accessible.name: "Console password"; onAccepted: begin.clicked() }
                Txt { Layout.fillWidth: true; color: win.c.soft; font.pixelSize: 14; text: "In LincOS, open the menu at the top left, then Console, and switch on Service Status. If the password does not appear, click Reset." }
                Row { spacing: 12; Layout.topMargin: 20
                    Btn { id: begin; text: "Start"; enabled: address.text.trim() !== ""; onClicked: if (enabled) app.start(address.text, password.text) }
                    Btn { kind: "soft"; text: "Show me how"; onClicked: app.help() }
                    Btn { kind: "quiet"; glyph: "back"; text: "Back"; onClicked: app.go("before") } }
            }
            // The search, drawn as a radar: this PC in the middle, the NAS where it answers.
            Card { id: radar; anchors { right: parent.right; top: parent.top; topMargin: 8 } width: 340; height: 424
                readonly property bool looking: app.search === "looking"; readonly property bool there: app.search === "found"; readonly property color tone: app.search === "none" ? win.c.warn : win.c.accent
                Accessible.role: Accessible.StaticText; Accessible.name: told.text + ". " + app.searchNote
                Item { id: dish; anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 26 } width: 252; height: 252
                    Repeater { model: 3; Rectangle { required property int index; anchors.centerIn: parent; width: 252 - index * 74; height: width; radius: width / 2; color: "transparent"; border.width: 1; border.color: Qt.alpha(radar.tone, radar.looking ? .5 - index * .1 : .3); Behavior on border.color { ColorAnimation { duration: win.smooth } } } }
                    Rectangle { anchors.centerIn: parent; width: 252; height: 1; color: win.c.line } Rectangle { anchors.centerIn: parent; width: 1; height: 252; color: win.c.line }
                    // How much of the network is searched: the outer circle closes.
                    Shape { anchors.fill: parent; visible: radar.looking; preferredRendererType: Shape.CurveRenderer
                        ShapePath { strokeColor: win.c.accent; strokeWidth: 3; fillColor: "transparent"; capStyle: ShapePath.RoundCap; PathAngleArc { centerX: 126; centerY: 126; radiusX: 124.5; radiusY: 124.5; startAngle: -90; sweepAngle: Math.max(app.searchShare * 360, .5) } } }
                    Shape { id: beam; anchors.fill: parent; opacity: radar.looking ? 1 : 0; Behavior on opacity { NumberAnimation { duration: win.smooth } } preferredRendererType: Shape.CurveRenderer
                        ShapePath { strokeColor: "transparent"; strokeWidth: 0
                            fillGradient: ConicalGradient { centerX: 126; centerY: 126; angle: 0; GradientStop { position: 0; color: Qt.alpha(win.c.accent, .5) } GradientStop { position: .22; color: Qt.alpha(win.c.accent, 0) } GradientStop { position: 1; color: Qt.alpha(win.c.accent, 0) } }
                            PathAngleArc { centerX: 126; centerY: 126; radiusX: 121; radiusY: 121; startAngle: 0; sweepAngle: 360 } }
                        RotationAnimation on rotation { running: radar.looking && radar.visible && !app.still; loops: Animation.Infinite; from: 0; to: 360; duration: 2200 } }
                    Repeater { model: 2 // waves that leave the PC
                        Rectangle { id: ping; required property int index; anchors.centerIn: parent; width: 252; height: 252; radius: 126; color: "transparent"; border.width: 1.5; border.color: win.c.accent; scale: .2; opacity: 0
                            SequentialAnimation { running: radar.looking && radar.visible && !app.still; loops: Animation.Infinite; onStopped: ping.opacity = 0; PauseAnimation { duration: ping.index * 1100 }
                                ParallelAnimation { NumberAnimation { target: ping; property: "scale"; from: .2; to: 1; duration: 2000 } NumberAnimation { target: ping; property: "opacity"; from: .6; to: 0; duration: 2000 } } PauseAnimation { duration: (1 - ping.index) * 1100 } } } }
                    // The line to the NAS, drawn when it answers.
                    Rectangle { x: 126; y: 125; width: radar.there ? 88 : 0; height: 2; color: win.c.accent; transformOrigin: Item.Left; rotation: -42; Behavior on width { NumberAnimation { duration: win.smooth; easing.type: Easing.OutCubic } } }
                    Rectangle { anchors.centerIn: parent; width: 44; height: 44; radius: 22; color: win.c.card; border.width: 2; border.color: radar.tone
                        Icon { anchors.centerIn: parent; name: "screen"; tone: radar.tone; size: 21 } }
                    Rectangle { x: 126 + 88 * Math.cos(42 * Math.PI / 180) - 24; y: 126 - 88 * Math.sin(42 * Math.PI / 180) - 24; width: 48; height: 48; radius: 14; color: win.c.accent; scale: radar.there ? 1 : 0
                        Behavior on scale { SequentialAnimation { PauseAnimation { duration: radar.there ? win.smooth * .7 : 0 } NumberAnimation { duration: win.smooth; easing.type: Easing.OutBack } } }
                        Column { anchors.centerIn: parent; spacing: 4; Repeater { model: 3; Rectangle { required property int index; width: 24; height: 5; radius: 2.5; color: win.c.onAccent; opacity: 1 - index * .25 } } } } }
                Column { anchors { left: parent.left; right: parent.right; top: dish.bottom; margins: 22 } spacing: 4
                    Txt { id: told; width: parent.width; horizontalAlignment: Text.AlignHCenter; font.weight: Font.DemiBold
                        text: radar.looking ? "Looking for your NAS" : !radar.there ? "No NAS found" : app.foundSystem === "stock" ? "NAS found, it runs LincOS" : app.foundSystem === "installed" ? "NAS found, it runs OpenMediaVault" : app.foundSystem === "recovery" ? "NAS found, it runs the rescue system" : "NAS found" }
                    Txt { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: app.searchNote; color: win.c.soft; font.pixelSize: 13; font.features: ({ "tnum": 1 }) }
                    Btn { anchors.horizontalCenter: parent.horizontalCenter; visible: app.search === "none"; kind: "quiet"; implicitHeight: 34; text: "Search again"; onClicked: app.searchAgain() } } }
        }

        // ---- progress
        Page { name: "working"
            RowLayout { anchors.fill: parent; spacing: 22
                Card { Layout.preferredWidth: 316; Layout.fillHeight: true
                    ColumnLayout { anchors.fill: parent; anchors.margins: 24; anchors.leftMargin: 20; anchors.rightMargin: 20; spacing: 0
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
                ColumnLayout { Layout.fillWidth: true; Layout.fillHeight: true; Layout.topMargin: -5; Layout.bottomMargin: -4; spacing: win.low ? 11 : 16
                    Column { Layout.fillWidth: true; spacing: 6
                        Txt { text: app.count; color: win.c.accent; font.pixelSize: 14; font.weight: Font.DemiBold }
                        Title { width: parent.width; text: app.heading; font.pixelSize: 28 }
                        Txt { width: parent.width; text: app.note; color: win.c.soft } }
                    Column { Layout.fillWidth: true; spacing: 10
                        Meter { width: parent.width; value: app.fraction; unknown: app.fraction < 0 }
                        Txt { width: parent.width; text: app.detail; color: win.c.soft; font.pixelSize: 14; font.features: ({ "tnum": 1 }) } }
                    RowLayout { Layout.fillWidth: true; spacing: 14
                        Repeater { model: [["Time spent", app.spent], ["Time left, estimate", app.left], ["Speed now", app.speed]]
                            Card { required property var modelData; Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: win.low ? 62 : 82
                                Column { anchors { left: parent.left; verticalCenter: parent.verticalCenter; leftMargin: 18 } spacing: 3
                                    Txt { text: modelData[0]; color: win.c.faint; font.pixelSize: 13 }
                                    Txt { text: modelData[1]; font.pixelSize: 20; font.weight: Font.DemiBold; font.features: ({ "tnum": 1 }); lineHeight: 1.1 } } } } }
                    Card { id: board
                        readonly property bool known: app.nasMap.a !== undefined
                        readonly property bool large: app.chart.length < 2
                        visible: known; Layout.fillWidth: true; Layout.fillHeight: large; Layout.preferredHeight: large ? 200 : 134
                        ColumnLayout { anchors.fill: parent; anchors.margins: 14; spacing: 12
                            RowLayout { Layout.fillWidth: true; Layout.preferredHeight: 106; Layout.maximumHeight: board.large ? 120 : 106; Layout.fillHeight: true; spacing: 0
                                Slot { letter: "A"; info: app.nasMap.a || ({}) }
                                Hub { }
                                Slot { letter: "B"; info: app.nasMap.b || ({}); mirrored: true } }
                            Memory { visible: board.large; Layout.fillWidth: true }
                            Txt { visible: board.large && !win.low; Layout.fillWidth: true; color: win.c.faint; font.pixelSize: 12; maximumLineCount: 2; elide: Text.ElideRight
                                text: "The NAS has two start-up slots. While one is written, the other one still starts: an interruption never leaves the NAS without a system." } } }
                    Card { visible: app.chart.length > 1 || !board.known; Layout.fillWidth: true; Layout.fillHeight: true
                        Txt { id: speedTitle; anchors { left: parent.left; top: parent.top; margins: 18 } text: app.flow === "check" ? "Reading speed" : "Copy speed"; font.weight: Font.Medium; font.pixelSize: 14 }
                        Stream { visible: app.chart.length > 1 && (app.flow === "in" || app.flow === "out" || app.flow === "web"); anchors { left: speedTitle.right; leftMargin: 18; verticalCenter: speedTitle.verticalCenter } }
                        Txt { anchors { right: parent.right; baseline: speedTitle.baseline; rightMargin: 18 } text: app.chartNote; color: win.c.faint; font.pixelSize: 13; font.features: ({ "tnum": 1 }) }
                        Txt { anchors.centerIn: parent; visible: app.chart.length < 2; text: "No large copy at the moment"; color: win.c.faint; font.pixelSize: 14 }
                        Item { id: plot; anchors { fill: parent; leftMargin: 18; rightMargin: 18; topMargin: 44; bottomMargin: 14 } visible: app.chart.length > 1
                            function points(closed) { const r = app.chart.map(q => Qt.point(q.x * width, height - q.y * (height - 4))); return closed ? [Qt.point(0, height)].concat(r, [Qt.point(width, height)]) : r }
                            Rectangle { width: parent.width; height: 1; anchors.bottom: parent.bottom; color: win.c.line }
                            Shape { anchors.fill: parent; preferredRendererType: Shape.CurveRenderer
                                ShapePath { strokeColor: "transparent"; strokeWidth: 0; fillGradient: LinearGradient { y1: 0; y2: plot.height; x1: 0; x2: 0; GradientStop { position: 0; color: Qt.alpha(win.c.accent, .32) } GradientStop { position: 1; color: Qt.alpha(win.c.accent, .02) } } PathPolyline { path: plot.points(true) } }
                                ShapePath { strokeColor: win.c.accent; strokeWidth: 2.4; fillColor: "transparent"; joinStyle: ShapePath.RoundJoin; PathPolyline { path: plot.points(false) } } }
                            Rectangle { id: tip; readonly property point last: plot.visible ? plot.points(false)[app.chart.length - 1] : Qt.point(0, 0); width: 8; height: 8; radius: 4; color: win.c.accent; x: last.x - 4; y: last.y - 4
                                Rectangle { id: halo; anchors.centerIn: parent; width: 8; height: 8; radius: 4; color: "transparent"; border.width: 1.5; border.color: win.c.accent; opacity: 0
                                    ParallelAnimation { running: plot.visible && app.running && !app.still; loops: Animation.Infinite; NumberAnimation { target: halo; property: "scale"; from: 1; to: 3.4; duration: 1400; easing.type: Easing.OutCubic } NumberAnimation { target: halo; property: "opacity"; from: .8; to: 0; duration: 1400 } } } } } }
                    Row { spacing: 10; Icon { name: "alert"; tone: win.c.warn; size: 19; anchors.verticalCenter: parent.verticalCenter } Txt { anchors.verticalCenter: parent.verticalCenter; text: app.warning; font.pixelSize: 14; color: win.c.soft } }
                }
            }
        }

        // ---- result
        Page { name: "result"
            RowLayout { id: head; spacing: 18; width: parent.width
                Rectangle { width: 54; height: 54; radius: 27; color: app.ok ? win.c.accent : win.c.dangerTint; scale: app.page === "result" ? 1 : .4; Behavior on scale { NumberAnimation { duration: app.still ? 0 : 600; easing.type: Easing.OutBack } }
                    Repeater { model: app.ok ? 2 : 0 // two waves leave the check mark, once
                        Rectangle { id: ripple; required property int index; anchors.fill: parent; radius: 27; color: "transparent"; border.width: 2; border.color: win.c.accent; opacity: 0
                            SequentialAnimation { running: app.page === "result" && !app.still; PauseAnimation { duration: 260 + ripple.index * 240 }
                                ParallelAnimation { NumberAnimation { target: ripple; property: "scale"; from: 1; to: 1.8; duration: 900; easing.type: Easing.OutCubic } NumberAnimation { target: ripple; property: "opacity"; from: .7; to: 0; duration: 900 } } } } }
                    Icon { id: verdict; anchors.centerIn: parent; name: app.ok ? "check" : "alert"; tone: app.ok ? win.c.onAccent : win.c.danger; size: 27; weight: 2.4
                        SequentialAnimation { running: app.page === "result" && !app.ok && !app.still; PauseAnimation { duration: 450 }
                            SequentialAnimation { loops: 3; NumberAnimation { target: verdict; property: "rotation"; to: 11; duration: 70 } NumberAnimation { target: verdict; property: "rotation"; to: -11; duration: 110 } } NumberAnimation { target: verdict; property: "rotation"; to: 0; duration: 70 } } } }
                Column { Layout.fillWidth: true
                    Title { text: app.ok ? "Finished" : "The assistant stopped" }
                    Txt { visible: app.ok; text: "Total time: " + app.spent; color: win.c.faint; font.pixelSize: 14 } } }
            ScrollView { id: scroll; anchors { left: parent.left; right: parent.right; top: head.bottom; bottom: actions.top; topMargin: 16; bottomMargin: 16 } contentWidth: availableWidth; clip: true
                ColumnLayout { width: scroll.availableWidth; spacing: 12
                    Txt { Layout.fillWidth: true; text: app.message; color: win.c.soft }
                    Repeater { model: app.notes.filter(n => n.bad)
                        Card { required property var modelData; Layout.fillWidth: true; implicitHeight: alarm.implicitHeight + 26; color: win.c.dangerTint
                            RowLayout { id: alarm; anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 20 } spacing: 14
                                Icon { name: "alert"; tone: win.c.danger; size: 21 }
                                Txt { Layout.fillWidth: true; text: modelData.text; font.pixelSize: 14 } } } }
                    RowLayout { Layout.fillWidth: true; spacing: 14; visible: app.values.length > 0
                        Repeater { model: app.values
                            Card { required property var modelData; Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 74
                                RowLayout { anchors.fill: parent; anchors.leftMargin: 22; anchors.rightMargin: 10
                                    Column { Layout.fillWidth: true; spacing: 2
                                        Txt { text: modelData.name; color: win.c.faint; font.pixelSize: 13 }
                                        Txt { text: modelData.value; font.pixelSize: 19; font.weight: Font.DemiBold } }
                                    Btn { kind: "quiet"; glyph: done.running ? "check" : "copy"; text: done.running ? "Copied" : "Copy"; onClicked: { app.clip(modelData.value); done.restart() } Timer { id: done; interval: 1600 } } } } } }
                    Txt { visible: app.disks.length > 0; text: "Health of your disks"; font.weight: Font.DemiBold; Layout.topMargin: 4 }
                    Repeater { model: app.disks
                        Card { required property var modelData; Layout.fillWidth: true; implicitHeight: disk.implicitHeight + 20; color: modelData.bad ? win.c.dangerTint : win.c.card
                            RowLayout { id: disk; anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 20 } spacing: 14
                                Icon { name: modelData.bad ? "alert" : "check"; tone: modelData.bad ? win.c.danger : win.c.accent; size: 21 }
                                Txt { Layout.fillWidth: true; text: modelData.text; font.pixelSize: 14 } } } }
                    ColumnLayout { Layout.fillWidth: true; Layout.topMargin: 4; spacing: 4
                        Repeater { model: app.notes.filter(n => !n.bad)
                            RowLayout { required property var modelData; Layout.fillWidth: true; spacing: 10
                                Rectangle { width: 5; height: 5; radius: 2.5; color: win.c.accent; Layout.alignment: Qt.AlignTop; Layout.topMargin: 9 }
                                Txt { Layout.fillWidth: true; text: modelData.text; font.pixelSize: 14; color: win.c.soft } } } }
                }
            }
            // More text below: fade the edge, so that it does not look cut.
            Rectangle { anchors { left: scroll.left; right: scroll.right; bottom: scroll.bottom } height: 44; visible: scroll.contentHeight - scroll.contentItem.contentY > scroll.height + 2
                gradient: Gradient { GradientStop { position: 0; color: Qt.alpha(win.c.back, 0) } GradientStop { position: 1; color: win.c.back } } }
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
