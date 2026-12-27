import QtQuick
import QtQuick.Window
import QtQuick.Shapes

// Capa sobre la pantalla: haz escáner. Solo existe mientras se usa.
Window {
    id: v
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus
    title: "Compañero HUD"
    property color luz: "#4fe3ff"
    property color tinta: "#0a141c"
    property rect blanco: Qt.rect(0, 0, 0, 0)
    property point ojo: Qt.point(0, 0)
    property bool haz: false
    property string leyenda: ""
    property real barrido: 0

    NumberAnimation on barrido { running: v.haz; loops: Animation.Infinite; from: 0; to: 1; duration: 1500; easing.type: Easing.InOutSine }

    // ---- haz ----
    Item {
        anchors.fill: parent
        opacity: v.haz ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 220 } }
        readonly property real yy: v.blanco.y + v.blanco.height * v.barrido
        Shape {
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer
            ShapePath {                  // abanico del ojo a la línea de barrido
                strokeWidth: -1
                fillGradient: LinearGradient {
                    x1: v.ojo.x; y1: v.ojo.y; x2: v.blanco.x + v.blanco.width / 2; y2: v.blanco.y + v.blanco.height * v.barrido
                    GradientStop { position: 0; color: Qt.alpha(v.luz, .55) }
                    GradientStop { position: 1; color: Qt.alpha(v.luz, .05) }
                }
                startX: v.ojo.x; startY: v.ojo.y
                PathLine { x: v.blanco.x; y: v.blanco.y + v.blanco.height * v.barrido }
                PathLine { x: v.blanco.x + v.blanco.width; y: v.blanco.y + v.blanco.height * v.barrido }
                PathLine { x: v.ojo.x; y: v.ojo.y }
            }
        }
        Rectangle {                      // estela de la línea
            x: v.blanco.x; width: v.blanco.width; height: 90; y: parent.yy - 90
            visible: y >= v.blanco.y
            gradient: Gradient { GradientStop { position: 0; color: "transparent" } GradientStop { position: 1; color: Qt.alpha(v.luz, .16) } }
        }
        Rectangle { x: v.blanco.x; width: v.blanco.width; height: 2; y: parent.yy; color: v.luz; opacity: .9 }
        Repeater {                       // esquinas
            model: 4
            Item {
                required property int index
                readonly property bool der: index % 2 === 1
                readonly property bool aba: index > 1
                x: v.blanco.x + (der ? v.blanco.width - 44 : 0); y: v.blanco.y + (aba ? v.blanco.height - 44 : 0); width: 44; height: 44
                Rectangle { width: 44; height: 3; y: parent.aba ? 41 : 0; color: v.luz }
                Rectangle { width: 3; height: 44; x: parent.der ? 41 : 0; color: v.luz }
            }
        }
        Rectangle {
            x: v.blanco.x + 16; y: v.blanco.y + 14; width: ley.width + 24; height: 28; radius: 6; color: Qt.alpha(v.tinta, .82)
            Text { id: ley; anchors.centerIn: parent; text: v.leyenda; color: v.luz; font.family: "Segoe UI"; font.pixelSize: 13; elide: Text.ElideRight; width: Math.min(implicitWidth, 520) }
        }
    }
}
