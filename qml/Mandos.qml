import QtQuick
import QtQuick.Window

// Botones junto a la figura: voz, chat y cerrar el programa. Salen al acercar el cursor; silenciado, el altavoz se queda a la vista.
Window {
    id: v
    width: 32; height: 105
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus
    title: "Compañero mandos"
    property color luz: "#4fe3ff"
    property color tinta: "#0a141c"
    property bool cerca: false
    property bool mudo: false
    property bool chat: false
    signal pulsado(string que); signal sobre(string que)
    Column {
        spacing: 6
        Repeater {
            model: ["voz", "chat", "salir"]
            Rectangle {
                id: b
                required property string modelData
                readonly property bool activo: modelData === "voz" ? v.mudo : modelData === "chat" && v.chat
                readonly property color tono: modelData === "salir" ? "#ff6b5e" : v.luz
                width: 31; height: 31; radius: 16
                opacity: v.cerca ? 1 : activo && modelData === "voz" ? .75 : 0
                Behavior on opacity { NumberAnimation { duration: 140 } }
                color: m.containsMouse ? Qt.tint(v.tinta, Qt.alpha(b.tono, .4)) : activo ? Qt.tint(v.tinta, Qt.alpha(v.luz, .25)) : v.tinta
                border.width: 1; border.color: Qt.alpha(b.tono, activo ? .95 : .55)
                Text {
                    anchors.centerIn: parent; font.family: "Segoe Fluent Icons"; font.pixelSize: 14; color: b.activo ? v.luz : "white"
                    text: b.modelData === "salir" ? "\uE7E8" : b.modelData === "chat" ? "\uE8BD" : v.mudo ? "\uE74F" : "\uE767"
                }
                MouseArea {
                    id: m
                    anchors.fill: parent; enabled: b.opacity > .3; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: v.pulsado(b.modelData); onEntered: v.sobre(b.modelData); onExited: v.sobre("")
                }
            }
        }
    }
}
