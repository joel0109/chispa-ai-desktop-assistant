import QtQuick
import QtQuick.Window

// Nota flotante. Se mueve por la franja superior; el texto se guarda al escribir.
Window {
    id: v
    width: 240; height: Math.max(120, Math.min(420, t.contentHeight + 52))
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
    title: "Nota"
    property color luz: "#4fe3ff"
    property alias contenido: t.text
    signal cambio(); signal quitar()
    Rectangle {
        anchors.fill: parent; anchors.margins: 3; radius: 12; color: Qt.alpha("#0f1d27", .94); border.width: 1; border.color: Qt.alpha(v.luz, .6)
        Rectangle { x: 12; y: 13; width: parent.width - 56; height: 2; color: Qt.alpha(v.luz, .5) }
        MouseArea { width: parent.width - 34; height: 28; cursorShape: Qt.SizeAllCursor; onPressed: v.startSystemMove(); onReleased: v.cambio() }
        Text {
            anchors { right: parent.right; top: parent.top; margins: 8 }
            text: "\uE711"; font.family: "Segoe Fluent Icons"; font.pixelSize: 11; color: "#9cc0ce"
            MouseArea { anchors.fill: parent; anchors.margins: -6; onClicked: v.quitar() }
        }
        TextEdit {
            id: t
            anchors { fill: parent; margins: 12; topMargin: 28 }
            wrapMode: TextEdit.Wrap; color: "#eef8fc"; font.family: "Segoe UI"; font.pixelSize: 15; selectByMouse: true; clip: true
            onTextChanged: v.cambio()
        }
    }
    onXChanged: v.cambio()
    onYChanged: v.cambio()
}
