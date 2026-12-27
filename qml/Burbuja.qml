import QtQuick
import QtQuick.Window

// Panel translúcido junto al robot: respuesta completa, botones y campo para escribir.
Window {
    id: v
    width: 400
    height: Math.min(620, cab.height + (todo.height > 0 ? Math.min(400, todo.height) + 14 : 0) + (caja.visible ? caja.height + 10 : 0) + (bot.visible ? bot.height + 12 : 0) + 28)
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus
    title: "Compañero panel"
    property color luz: "#4fe3ff"
    property color tinta: "#0a141c"
    property string titulo: ""
    property string cuerpoTexto: ""
    property var botones: []
    property bool escribir: false
    property bool chat: false            // campo fijo y lo hablado encima de lo último
    property bool mudo: false
    property var historia: []            // [{yo, t}]
    property alias borrador: campo.text
    property bool libre: false           // el usuario movió la lista: no se le mueve sola
    property string ayuda: "Escribe y pulsa Enter"
    property bool encima: hov.hovered
    property bool ladoDer: true          // el robot está a la derecha del panel
    property real k: 0
    signal boton(int i); signal enviado(string t); signal cerrar(); signal voz()
    function enfocar() { campo.forceActiveFocus() }
    function acomoda() {                 // el principio de lo último queda a la vista aunque sea largo
        if (chat && !libre) lista.contentY = Math.max(0, Math.min(todo.height - lista.height, ultimo.y))
    }

    onVisibleChanged: if (visible) { k = 0; en.restart() }
    NumberAnimation { id: en; target: v; property: "k"; to: 1; duration: 200; easing.type: Easing.OutCubic }
    onHistoriaChanged: libre = false
    onEscribirChanged: { if (!chat) campo.text = ""; if (escribir) campo.forceActiveFocus() }
    onCuerpoTextoChanged: if (v.titulo === "Pensando" || v.titulo === "Thinking") lista.contentY = Math.max(0, lista.contentHeight - lista.height)

    Rectangle {
        anchors.fill: parent; anchors.margins: 4
        opacity: v.k; scale: .94 + .06 * v.k; transformOrigin: v.ladoDer ? Item.BottomRight : Item.BottomLeft
        radius: 14
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.alpha(Qt.lighter(v.tinta, 1.9), .93) }
            GradientStop { position: 1; color: Qt.alpha(v.tinta, .95) }
        }
        border.width: 1; border.color: Qt.alpha(v.luz, .65)
        HoverHandler { id: hov }

        Item {
            id: cab
            x: 14; y: 8; width: parent.width - 28; height: 24
            Rectangle { width: 7; height: 7; radius: 4; color: v.luz; anchors.verticalCenter: parent.verticalCenter }
            Text { x: 16; width: parent.width - 72; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; text: v.titulo; color: v.luz; font.family: "Segoe UI Semibold"; font.pixelSize: 13 }
            Text {
                anchors.right: parent.right; anchors.rightMargin: 30; anchors.verticalCenter: parent.verticalCenter; text: v.mudo ? "\uE74F" : "\uE767"; font.family: "Segoe Fluent Icons"; font.pixelSize: 14; color: vm.containsMouse ? "white" : v.mudo ? v.luz : "#8fb3c2"
                MouseArea { id: vm; anchors.fill: parent; anchors.margins: -7; hoverEnabled: true; onClicked: v.voz() }
            }
            Text {
                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; text: "\uE711"; font.family: "Segoe Fluent Icons"; font.pixelSize: 12; color: xm.containsMouse ? "white" : "#8fb3c2"
                MouseArea { id: xm; anchors.fill: parent; anchors.margins: -8; hoverEnabled: true; onClicked: v.cerrar() }
            }
        }
        Flickable {
            id: lista
            anchors { left: parent.left; right: parent.right; top: cab.bottom; bottom: pie.top; leftMargin: 14; rightMargin: 14; topMargin: 6; bottomMargin: 6 }
            contentHeight: todo.height; clip: true; boundsBehavior: Flickable.StopAtBounds
            onContentHeightChanged: v.acomoda()
            onHeightChanged: v.acomoda()
            onMovementStarted: v.libre = true
            Rectangle {                  // guía: hay más texto arriba o abajo
                x: lista.width - 3; width: 3; radius: 2; color: Qt.alpha(v.luz, .55); visible: lista.visibleArea.heightRatio < .999; z: 2
                y: lista.contentY + lista.visibleArea.yPosition * lista.height; height: lista.visibleArea.heightRatio * lista.height
            }
            Column {
                id: todo
                width: lista.width; spacing: 10
                Repeater {
                    id: rep
                    model: v.chat ? v.historia : []
                    Item {
                        id: fila
                        required property var modelData
                        width: lista.width; height: glo.height
                        Rectangle {
                            id: glo
                            x: fila.modelData.yo ? fila.width - width : 0
                            width: fila.modelData.yo ? Math.min(lista.width - 44, med.implicitWidth + 24) : lista.width
                            height: dicho.contentHeight + (fila.modelData.yo ? 14 : 0); radius: 11
                            color: fila.modelData.yo ? Qt.alpha(v.luz, .2) : "transparent"
                            Text { id: med; visible: false; text: fila.modelData.t; font: dicho.font }
                            TextEdit {
                                id: dicho
                                x: fila.modelData.yo ? 11 : 0; y: fila.modelData.yo ? 7 : 0; width: glo.width - 2 * x
                                text: fila.modelData.t; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText
                                color: fila.modelData.yo ? "white" : "#c4d6de"; selectionColor: Qt.alpha(v.luz, .4); font.family: "Segoe UI"; font.pixelSize: 15
                            }
                        }
                    }
                }
                Item {
                id: ultimo
                width: lista.width; height: texto.contentHeight; visible: v.cuerpoTexto !== ""
                TextEdit {
                    id: texto
                    width: parent.width; text: v.cuerpoTexto; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText
                    color: "#eaf6fb"; selectionColor: Qt.alpha(v.luz, .4); font.family: "Segoe UI"; font.pixelSize: 15; tabStopDistance: 120
                }
                }
            }
        }
        Column {
            id: pie
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 12 }
            spacing: 8
            Rectangle {
                id: caja
                width: parent.width; height: Math.max(36, Math.min(110, campo.contentHeight + 16)); radius: 9; visible: v.escribir || v.chat; color: Qt.alpha("#000000", .35); border.width: 1; border.color: Qt.alpha(v.luz, campo.activeFocus ? .9 : .4)
                Flickable {
                id: rollo
                anchors.fill: parent; anchors.leftMargin: 11; anchors.rightMargin: 11; anchors.topMargin: 7; anchors.bottomMargin: 7
                contentHeight: campo.height; clip: true; boundsBehavior: Flickable.StopAtBounds
                TextEdit {
                    id: campo
                    objectName: "campo"
                    width: rollo.width; height: Math.max(rollo.height, contentHeight); verticalAlignment: TextEdit.AlignVCenter
                    wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText; selectByMouse: true
                    onCursorRectangleChanged: rollo.contentY = Math.max(0, Math.min(Math.max(rollo.contentY, cursorRectangle.y + cursorRectangle.height - rollo.height), cursorRectangle.y))
                    function manda(e) {            // Mayús+Enter baja de línea
                        if (e.modifiers & Qt.ShiftModifier) { e.accepted = false; return }
                        const t = text.trim()
                        if (t !== "") { text = ""; v.enviado(t) }
                    }
                    Keys.onReturnPressed: e => manda(e)
                    Keys.onEnterPressed: e => manda(e)
                    color: "white"; selectionColor: Qt.alpha(v.luz, .5); font.family: "Segoe UI"; font.pixelSize: 15
                    Keys.onEscapePressed: v.cerrar()
                    Text { anchors.fill: parent; verticalAlignment: Text.AlignVCenter; visible: campo.text === ""; text: v.ayuda; color: "#7fa0ae"; font: campo.font }
                }
                }
            }
            Flow {
                id: bot
                width: parent.width; spacing: 8; visible: v.botones.length > 0
                Repeater {
                    model: v.botones
                    Rectangle {
                        required property int index
                        required property string modelData
                        width: bt.implicitWidth + 24; height: 30; radius: 15
                        color: bm.containsMouse ? Qt.alpha(v.luz, .35) : Qt.alpha(v.luz, .12); border.width: 1; border.color: Qt.alpha(v.luz, .6)
                        Text { id: bt; anchors.centerIn: parent; text: parent.modelData; color: "white"; font.family: "Segoe UI"; font.pixelSize: 13 }
                        MouseArea { id: bm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: v.boton(parent.index) }
                    }
                }
            }
        }
    }
}
