import QtQuick
import QtQuick.Window

// Ventana del personaje: carga personajes/<el elegido>/Cuerpo.qml. El reloj, el arrastre y el paso de clics los lleva main.py.
Window {
    id: v
    width: 170; height: 170
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus
    title: "Compañero"
    readonly property Item robot: cargador.item
    property int microfono: 0            // 0 cerrado, 1 abierto a la espera de su nombre, 2 atento
    signal presionado(int boton); signal soltado()
    signal archivoCerca(bool si); signal archivos(var rutas)

    Loader { id: cargador; anchors.fill: parent; source: cuerpoUrl }
    Rectangle {
        visible: v.microfono > 0; opacity: v.microfono === 2 ? 1 : .55
        width: 18; height: 18; radius: 9; color: "#d90a141c"; border.width: 1; border.color: v.microfono === 2 ? "#ff8a3d" : "#8fa3ad"
        anchors { right: parent.right; bottom: parent.bottom; rightMargin: parent.width * .2; bottomMargin: parent.height * .06 }
        Text { anchors.centerIn: parent; text: "\uE720"; font.family: "Segoe Fluent Icons"; font.pixelSize: 10; color: parent.border.color }
    }
    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
        onPressed: e => v.presionado(e.button)
        onReleased: e => v.soltado()
        onCanceled: v.soltado()
    }
    DropArea {
        anchors.fill: parent
        onEntered: e => { if (e.hasUrls) { e.accept(Qt.CopyAction); v.archivoCerca(true) } }
        onExited: v.archivoCerca(false)
        onDropped: e => { if (e.hasUrls) { e.accept(Qt.CopyAction); v.archivos(e.urls.map(u => u.toString())) } }
    }
    function paso(dt, mx, my, cerca) { robot.mira = Qt.vector2d(mx, my); robot.cerca = cerca; robot.paso(dt); return robot.vivo }
    function gesto(n) { robot.gesto(n) }
    function arrastrar(vx, vy) { robot.arrastrar(vx, vy) }
}
