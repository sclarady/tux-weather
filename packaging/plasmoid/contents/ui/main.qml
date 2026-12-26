// The Tux Weather icon for KDE's panel. Plasma does not tell programs when the mouse is over their
// tray icon, so this applet does. It holds no weather itself.
import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.plasma.workspace.dbus as DBus

PlasmoidItem {
    id: root
    property bool hiding: false
    property string warning: ""

    function ask(member, done) {
        const reply = DBus.SessionBus.asyncCall({
            service: "io.github.sclarady.TuxWeather", path: "/", iface: "io.github.sclarady.TuxWeather", member: member, arguments: []
        })
        reply.finished.connect(() => {
            if (done)
                done(reply.isError ? "" : String(reply.value))
            reply.destroy()
        })
    }

    function refresh() {
        ask("State", text => {
            const state = text ? JSON.parse(text) : {hide: false, warning: ""}
            root.hiding = state.hide
            root.warning = state.warning
        })
    }

    // shown only while Tux Weather is running and set to hide
    Plasmoid.status: hiding ? PlasmaCore.Types.ActiveStatus : PlasmaCore.Types.HiddenStatus
    Plasmoid.icon: "tux-weather"
    toolTipMainText: ""
    toolTipSubText: ""
    preferredRepresentation: compactRepresentation

    Timer {
        interval: 3000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: root.refresh()
    }

    compactRepresentation: MouseArea {
        hoverEnabled: true
        onEntered: root.ask("Point")
        onClicked: root.ask("Click")

        Kirigami.Icon {
            anchors.fill: parent
            source: "tux-weather"
            active: parent.containsMouse
        }
        Rectangle {
            visible: root.warning !== ""
            anchors { right: parent.right; bottom: parent.bottom }
            width: Math.round(Math.min(parent.width, parent.height) * 0.55)
            height: width
            radius: width / 2
            color: "#e0203c"
            border { color: "white"; width: 1 }
            Text {
                anchors.centerIn: parent
                text: "!"
                color: "white"
                font { bold: true; pixelSize: Math.max(6, Math.round(parent.height * 0.8)) }
            }
        }
    }
    fullRepresentation: Item {}
}
