import QtQuick
import QtQuick.Window

// Lo que diría en voz alta, escrito, mientras señala sobre la ventana con la voz silenciada. No recibe clics.
Window {
    id: v
    width: Math.min(760, medida.implicitWidth + 48); height: t.contentHeight + 28
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
    title: "Compañero leyenda"
    property color luz: "#4fe3ff"
    property color tinta: "#0a141c"
    property string texto: ""
    Text { id: medida; visible: false; text: v.texto; font: t.font }
    Rectangle {
        anchors.fill: parent; radius: 12; color: Qt.alpha(v.tinta, .94); border.width: 1; border.color: Qt.alpha(v.luz, .65)
        Text {
            id: t
            anchors { left: parent.left; right: parent.right; margins: 22; verticalCenter: parent.verticalCenter }
            horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; text: v.texto; textFormat: Text.PlainText
            color: "#eaf6fb"; font.family: "Segoe UI"; font.pixelSize: 18
        }
    }
}
