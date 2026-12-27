import QtQuick
import QtQuick.Window

// Hoja invisible y quieta bajo el aro: recibe el clic mientras está abierto para que no llegue al programa de abajo.
Window {
    id: v
    color: "#01000000"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus
    title: "Compañero receptor"
    signal soltado(bool derecho)
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; onReleased: e => v.soltado(e.button !== Qt.LeftButton) }
}