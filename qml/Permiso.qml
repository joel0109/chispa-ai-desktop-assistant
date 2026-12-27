import QtQuick
import QtQuick.Window

// Permiso o pregunta de Claude Code. Texto completo; los botones se activan al terminar de verlo.
Window {
    id: v
    width: 520
    height: Math.min(560, 40 + 22 + Math.min(330, texto.contentHeight + 20) + 14 + aviso.height + bot.height + 40)
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus
    title: "Compañero permiso"
    property color luz: "#ff9a3c"
    property color tinta: "#0a141c"
    property bool ingles: false
    property string titulo: ""
    property string cuerpo: ""
    property string donde: ""
    property string ident: ""
    property var opciones: []
    property int restan: 0
    property int cola: 0
    property bool leido: false
    property bool lista: leido && !pausa.running
    signal decide(string i, int que)

    function mira() { if (caja.contentY + caja.height >= caja.contentHeight - 4) leido = true }
    onIdentChanged: { leido = false; caja.contentY = 0; if (ident !== "") { pausa.restart(); mide.restart() } }
    Timer { id: pausa; interval: 800 }
    Timer { id: mide; interval: 120; onTriggered: v.mira() }     // cuando el texto ya tiene su alto

    component Boton: Rectangle {
        property string texto: ""
        property color tono: v.luz
        property bool vivo: v.lista
        signal pulsado()
        width: Math.min(bt.implicitWidth + 28, 480); height: 32; radius: 16; opacity: vivo ? 1 : .38
        color: bm.containsMouse && vivo ? Qt.alpha(tono, .42) : Qt.alpha(tono, .15); border.width: 1; border.color: Qt.alpha(tono, .75)
        Text { id: bt; anchors.centerIn: parent; text: parent.texto; textFormat: Text.PlainText; color: "white"; font.family: "Segoe UI Semibold"; font.pixelSize: 13 }
        MouseArea { id: bm; anchors.fill: parent; hoverEnabled: true; enabled: parent.vivo; cursorShape: Qt.PointingHandCursor; onClicked: parent.pulsado() }
    }

    Rectangle {
        anchors.fill: parent; anchors.margins: 4; radius: 14
        color: Qt.alpha(v.tinta, .97); border.width: 1.5; border.color: v.luz
        Text { id: tit; x: 16; y: 11; width: parent.width - 90; elide: Text.ElideRight; textFormat: Text.PlainText; text: v.titulo; color: v.luz; font.family: "Segoe UI Semibold"; font.pixelSize: 14 }
        Text { anchors.right: parent.right; anchors.rightMargin: 16; y: 12; text: (v.cola > 0 ? "+" + v.cola + "  " : "") + v.restan + " s"; color: "#8fb3c2"; font.family: "Segoe UI"; font.pixelSize: 12 }
        Text { id: sitio; x: 16; y: 34; width: parent.width - 32; elide: Text.ElideMiddle; textFormat: Text.PlainText; text: v.donde; color: "#8fb3c2"; font.family: "Segoe UI"; font.pixelSize: 12 }
        Rectangle {
            id: marco
            anchors { left: parent.left; right: parent.right; top: sitio.bottom; bottom: aviso.top; leftMargin: 12; rightMargin: 12; topMargin: 8; bottomMargin: 6 }
            radius: 8; color: Qt.alpha("#000000", .4)
            Flickable {
                id: caja
                anchors.fill: parent; anchors.margins: 10; clip: true; contentHeight: texto.contentHeight; boundsBehavior: Flickable.StopAtBounds
                onContentYChanged: if (!mide.running) v.mira()
                TextEdit {
                    id: texto
                    width: caja.width - 8; text: v.cuerpo; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText
                    color: "#eaf6fb"; selectionColor: Qt.alpha(v.luz, .4); font.family: v.opciones.length ? "Segoe UI" : "Consolas"; font.pixelSize: 14
                }
            }
            Rectangle {
                visible: caja.contentHeight > caja.height; anchors.right: parent.right; anchors.rightMargin: 3; width: 4; radius: 2; color: Qt.alpha(v.luz, .7)
                height: Math.max(24, marco.height * caja.height / caja.contentHeight); y: (marco.height - height) * caja.contentY / Math.max(1, caja.contentHeight - caja.height)
            }
        }
        Text { id: aviso; anchors { left: parent.left; bottom: bot.top; leftMargin: 16; bottomMargin: 6 } height: v.leido ? 0 : 18; visible: !v.leido; text: v.ingles ? "Scroll to the end to enable the buttons" : "Baja hasta el final para activar los botones"; color: "#ffcf8a"; font.family: "Segoe UI"; font.pixelSize: 12 }
        Flow {
            id: bot
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 12 }
            spacing: 8
            Boton { visible: v.opciones.length === 0; texto: v.ingles ? "Allow this time" : "Permitir esta vez"; tono: "#5fd08a"; onPulsado: v.decide(v.ident, 0) }
            Boton { visible: v.opciones.length === 0; texto: v.ingles ? "Deny" : "Negar"; tono: "#ff6b5e"; onPulsado: v.decide(v.ident, -1) }
            Repeater {
                model: v.opciones
                Boton { required property int index; required property string modelData; texto: modelData; onPulsado: v.decide(v.ident, index + 1) }
            }
            Boton { texto: v.ingles ? "Answer in Claude" : "Contestar en Claude"; tono: "#8fb3c2"; vivo: true; onPulsado: v.decide(v.ident, -2) }
        }
    }
}
