import QtQuick
import QtQuick.Window

// Aro de Fuego. Solo dibuja: el apunte y las acciones los lleva aro.py. Cerrado no tiene ventana visible ni animaciones.
Window {
    id: v
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
    title: "Compañero aro"
    property color claro: "#ff9e2c"
    property color vivo: "#ff4d00"
    readonly property color noche: "#0f1c2b"
    readonly property color oro: "#c9a66b"
    readonly property color crema: "#f0dcb4"
    property real k: 1                   // escala si la pantalla es baja
    property real radio: 165
    property real radio2: 330
    property var runas: []               // {a, x, y, icono, texto}
    property var hijas: []               // {a, x, y, icono, texto, marca}
    property int sel: -1
    property int selHija: -1
    property bool abierto: false
    property string pista: ""            // nombre del nivel abierto o ayuda
    property bool animado: true          // las fotos de prueba lo apagan
    property alias t: f.t
    property alias abre: f.abre
    readonly property bool sinEfecto: f.status === ShaderEffect.Error

    onAbiertoChanged: { ap.stop(); ap.to = abierto ? 1 : 0; ap.duration = abierto ? 300 : 140; if (abierto) f.abre = 0; ap.start() }
    NumberAnimation { id: ap; target: f; property: "abre"; easing.type: v.abierto ? Easing.OutCubic : Easing.InQuad; onFinished: if (!v.abierto) v.hide() }
    onSelChanged: { if (sel >= 0) f.hazAng = runas[sel].a; f.haz = sel >= 0 ? 1 : 0 }
    onHijasChanged: { if (hijas.length) { f.subAng = (hijas[0].a + hijas[hijas.length - 1].a) / 2; f.subAncho = Math.abs(hijas[hijas.length - 1].a - hijas[0].a) / 2 + .10 } f.sub = hijas.length ? 1 : 0 }
    onSelHijaChanged: { if (selHija >= 0) f.hija = Qt.vector2d(hijas[selHija].x, hijas[selHija].y); f.haz2 = selHija >= 0 ? 1 : 0 }
    function golpea() { gol.restart() }
    Timer { property double u: 0; interval: 16; repeat: true; running: v.visible && v.animado; onTriggered: { const n = Date.now(); f.t += Math.min((n - u) / 1000, .05); u = n } }   // 60 Hz aunque el monitor vaya a más

    ShaderEffect {
        id: f
        anchors.fill: parent
        blending: true
        fragmentShader: "../aro/sombras/aro.frag.qsb"
        property real t: 0
        property real abre: 0
        property real haz: 0
        property real hazAng: 0
        property real sub: 0
        property real subAng: 0
        property real subAncho: 0
        property real haz2: 0
        property real golpe: 0
        property real cerca: v.radio
        property real lejos: v.radio2
        property vector2d tam: Qt.vector2d(width, height)
        property vector2d hija: Qt.vector2d(0, 0)
        property color claro: v.claro
        property color vivo: v.vivo
        Behavior on haz { NumberAnimation { duration: 110; easing.type: Easing.OutCubic } }
        Behavior on sub { NumberAnimation { duration: 140 } }
        Behavior on haz2 { NumberAnimation { duration: 90; easing.type: Easing.OutCubic } }
        SequentialAnimation { id: gol; NumberAnimation { target: f; property: "golpe"; to: 1; duration: 40 } NumberAnimation { target: f; property: "golpe"; to: 0; duration: 260 } }
    }
    Rectangle {                          // sin tarjeta gráfica que lo dibuje: aro fijo
        visible: v.sinEfecto; anchors.centerIn: parent; width: v.radio * 2; height: width; radius: width / 2
        color: Qt.alpha(v.noche, .6); border.width: 5; border.color: v.claro; opacity: f.abre
    }

    component Runa: Item {
        id: o
        property real lado: 54
        property var d
        property bool on: false
        property bool marca: false
        property real cx: v.width / 2 + d.x
        property real cy: v.height / 2 + d.y
        readonly property real co: Math.cos(d.a)
        readonly property real si: Math.sin(d.a)
        property bool lateral: true      // píldora pegada al disco, como en la lámina
        x: cx; y: cy
        Rectangle {
            id: pil
            height: 30 * v.k; radius: height / 2; width: (o.lateral ? o.lado * .5 + 10 : 20) * 1 + tx.width + 12
            x: o.lateral ? (o.co > 0 ? 0 : -width) : o.co * (o.lado * .5 + 6) + (o.co - 1) * width / 2
            y: o.lateral ? -height / 2 : o.si * (o.lado * .5 + height * .5 + 3) - height / 2
            color: o.on ? Qt.tint(v.noche, Qt.alpha(v.vivo, .35)) : Qt.alpha(v.noche, .93)
            border.width: 1.5; border.color: o.on ? v.claro : Qt.alpha(v.oro, .75)
            Text {
                id: tx
                x: o.lateral && o.co > 0 ? o.lado * .5 + 10 : 12; anchors.verticalCenter: parent.verticalCenter
                width: Math.min(implicitWidth, 150); elide: Text.ElideRight; textFormat: Text.PlainText
                text: o.d.texto; color: o.on ? "white" : v.crema; font.family: "Segoe UI Semibold"; font.pixelSize: 13 * Math.max(.92, v.k); font.letterSpacing: o.lado > 50 * v.k ? .5 : 0
            }
        }
        Rectangle {
            width: o.lado; height: o.lado; radius: o.lado / 2; x: -o.lado / 2; y: -o.lado / 2
            scale: o.on ? 1.13 : 1; Behavior on scale { NumberAnimation { duration: 90 } }
            color: o.on ? Qt.tint(v.noche, Qt.alpha(v.vivo, .45)) : v.noche
            border.width: o.on || o.marca ? 3 : 2; border.color: o.on ? "#ffe9b0" : o.marca ? v.claro : v.oro
            Rectangle { anchors.centerIn: parent; width: parent.width - 9; height: width; radius: width / 2; color: "transparent"; border.width: 1; border.color: Qt.alpha(v.oro, .4) }
            Text { anchors.centerIn: parent; text: o.d.icono; font.family: "Segoe Fluent Icons"; font.pixelSize: o.lado * .43; color: o.on ? "white" : v.crema }
        }
    }
    Repeater {
        model: v.runas
        Runa {
            required property int index
            required property var modelData
            readonly property real e: Math.max(0, Math.min(1, f.abre * 1.6 - .6 * Math.abs(Math.atan2(Math.sin(modelData.a + Math.PI / 2), Math.cos(modelData.a + Math.PI / 2))) / Math.PI))
            d: modelData; lado: 54 * v.k; on: index === v.sel; lateral: Math.abs(co) > .3
            opacity: e * (v.sel >= 0 && !on && v.hijas.length ? .62 : 1); scale: .6 + .4 * e; z: on ? 2 : 1
        }
    }
    Repeater {
        model: v.hijas
        Runa {
            required property int index
            required property var modelData
            d: modelData; lado: 44 * v.k; on: index === v.selHija; marca: modelData.marca; lateral: false; opacity: f.sub * f.abre; z: on ? 4 : 3
        }
    }
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter; y: v.height / 2 + v.radio * .74; width: pt.implicitWidth + 18; height: 22; radius: 11
        visible: v.pista !== ""; color: Qt.alpha(v.noche, .9); opacity: f.abre
        Text { id: pt; anchors.centerIn: parent; text: v.pista; color: v.crema; font.family: "Segoe UI"; font.pixelSize: 12 }
    }
}