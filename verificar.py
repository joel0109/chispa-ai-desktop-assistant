"""Comprueba un personaje antes de usarlo: archivos, piezas, límites de peso, contrato con el programa y fotos de cada estado.

Uso: venv/Scripts/python.exe -X utf8 verificar.py [personaje] [--skin clave]
Deja la hoja de fotos en tmp/<personaje>.png. Termina con código 0 si todo cumple y 1 si algo falla.
"""
import os
import struct
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "cuerpo")]
arg = sys.argv[1:]
skin = arg.pop(arg.index("--skin") + 1) if "--skin" in arg else None
libres = [a for a in arg if not a.startswith("--")]
if libres:
    os.environ["PERSONAJE"] = libres[0]
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
from PySide6.QtCore import QMetaObject, Q_ARG, Qt, QUrl
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication

# Límites que cumple el personaje de ejemplo, con margen.
VERTICES_PIEZA, VERTICES_TOTAL, MB_TOTAL = 45_000, 320_000, 25
PASO_MS = 2.0
LADO = 230
ESTADOS = ["quieta", "escucha", "piensa", "escanea", "trabaja", "habla", "exito", "error", "absorbe", "duerme"]
GESTOS = ["saluda", "curioso", "revisa", "guino", "estira", "rebota"]
PROPIEDADES = ["estado", "skin", "nivel", "mira", "carga", "bateria", "avance", "cerca", "vivo", "luz", "gestoActual", "sigGesto"]
FUNCIONES = {"paso": 1, "gesto": 1, "arrastrar": 2}
mal = []


def falla(t):
    mal.append(t)
    print("FALLA ", t)


def piezas(carpeta):
    total = peso = 0
    for f in sorted(carpeta.glob("*.bin")):
        b = f.read_bytes()
        nv, ni = struct.unpack_from("<II", b)
        if len(b) != 32 + nv * 48 + ni * 4:
            falla(f"{f.name}: el tamaño no corresponde a {nv} vértices y {ni} índices")
            continue
        v = np.frombuffer(b, "<f4", nv * 12, 32).reshape(-1, 12)
        idx = np.frombuffer(b, "<u4", ni, 32 + nv * 48)
        lim = np.frombuffer(b, "<f4", 6, 8)
        total, peso = total + nv, peso + len(b)
        if not np.isfinite(v).all():
            falla(f"{f.name}: hay valores que no son números")
        if ni % 3 or (ni and idx.max() >= nv):
            falla(f"{f.name}: índices fuera de rango")
        if abs(np.linalg.norm(v[:, 3:6], axis=1) - 1).max() > .02:
            falla(f"{f.name}: hay normales sin longitud 1")
        if abs(np.concatenate([v[:, :3].min(0), v[:, :3].max(0)]) - lim).max() > .01:
            falla(f"{f.name}: los límites no son los de sus vértices")
        if v[:, 6:].min() < -1e-4 or v[:, 6:].max() > 1.0001:
            falla(f"{f.name}: oclusión, metal o color fuera de 0 a 1")
        if nv > VERTICES_PIEZA:
            falla(f"{f.name}: {nv} vértices; el límite por pieza es {VERTICES_PIEZA}. Aumenta el tamaño de celda h")
    print(f"piezas: {total} vértices y {peso / 1e6:.1f} MB (límites {VERTICES_TOTAL} y {MB_TOTAL})")
    if total > VERTICES_TOTAL:
        falla(f"{total} vértices en total; el límite es {VERTICES_TOTAL}")
    if peso > MB_TOTAL * 1e6:
        falla(f"las piezas pesan {peso / 1e6:.1f} MB; el límite es {MB_TOTAL}")


def ficha(pj):
    for k in ("nombre", "escucha", "presentacion", "caracter", "agarre", "zonas"):
        if not pj.get(k):
            falla(f"personaje.json: falta «{k}»")
    hay = {z.get("es") for z in pj.get("zonas", [])}
    for z in {"rostro", "torso", "agarre"} - hay:
        falla(f"personaje.json: falta una zona «{z}»")


def alfa(im):
    im = im.convertToFormat(QImage.Format.Format_RGBA8888)
    return np.frombuffer(im.constBits(), "u1").reshape(im.height(), im.bytesPerLine())[:, 3:im.width() * 4:4].copy()


def cuerpo(app, perfil, forja):
    avisos = []
    eng = QQmlApplicationEngine()
    eng.warnings.connect(lambda ws: avisos.extend(w.toString() for w in ws))
    eng.rootContext().setContextProperty("cuerpoUrl", QUrl.fromLocalFile(str(perfil.CARPETA / "Cuerpo.qml")))
    eng.loadData(f"""import QtQuick
import QtQuick.Window
Window {{ width: {LADO}; height: {LADO}; color: "transparent"; flags: Qt.FramelessWindowHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus; visible: true
    property alias robot: c.item
    Loader {{ id: c; anchors.fill: parent; source: cuerpoUrl }} }}""".encode(), QUrl.fromLocalFile(str(RAIZ / "qml" / "prueba.qml")))
    v = eng.rootObjects()[0] if eng.rootObjects() else None
    r = v.property("robot") if v else None
    if r is None:
        return falla("Cuerpo.qml no carga:\n       " + "\n       ".join(avisos))
    mo = r.metaObject()
    for p in PROPIEDADES:
        if mo.indexOfProperty(p) < 0:
            falla(f"Cuerpo.qml: falta la propiedad «{p}»")
    metodos = {bytes(mo.method(i).name()).decode(): mo.method(i).parameterCount() for i in range(mo.methodCount())}
    for f, n in FUNCIONES.items():
        if metodos.get(f) != n:
            falla(f"Cuerpo.qml: falta la función «{f}» con {n} parámetro(s)")
    if mal and any("Cuerpo.qml" in x for x in mal):
        return
    if skin:
        r.setProperty("skin", skin)
    tiempos = []

    def corre(s):
        for _ in range(int(s * 60)):
            t0 = time.perf_counter()
            QMetaObject.invokeMethod(r, "paso", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", 1 / 60))
            tiempos.append(time.perf_counter() - t0)
        for _ in range(3):
            app.processEvents()

    def foto():
        app.processEvents()
        return v.grabWindow()

    corre(.5)
    fotos = []
    for e in ESTADOS + GESTOS:
        r.setProperty("sigGesto", 1e12)
        r.setProperty("estado", e if e in ESTADOS else "quieta")
        corre(2.0)
        if e in GESTOS:
            QMetaObject.invokeMethod(r, "gesto", Qt.ConnectionType.DirectConnection, Q_ARG("QVariant", e))
            corre(.75)
        im = foto()
        a = alfa(im)
        fotos.append((e, im))
        n = a.shape[0]
        if (a > 40).mean() < .08:
            falla(f"«{e}»: casi no se ve nada en la ventana")
        borde = max(a[0].max(), a[-1].max(), a[:, 0].max(), a[:, -1].max())
        if borde > 150:
            falla(f"«{e}»: el personaje se corta en el borde de la ventana")
        if e == "quieta":
            for z in perfil.PJ.get("zonas", []):
                if a[min(n - 1, int(z["y"] * n)), min(n - 1, int(z["x"] * n))] < 40:
                    falla(f"la zona «{z['es']}» ({z['x']}, {z['y']}) cae fuera del personaje")
    r.setProperty("estado", "quieta")
    r.setProperty("gestoActual", "")
    r.setProperty("sigGesto", 1e12)
    corre(4)
    if r.property("vivo"):
        falla("quieto y sin gesto, «vivo» sigue en verdadero: el programa no podría bajar de 60 cuadros por segundo")
    ms = 1000 * float(np.median(tiempos))
    print(f"paso(dt): {ms:.2f} ms por cuadro (límite {PASO_MS})")
    if ms > PASO_MS:
        falla(f"paso(dt) tarda {ms:.2f} ms; el límite es {PASO_MS}")
    for x in dict.fromkeys(avisos):
        falla("aviso de QML: " + x)
    col, k = 4, fotos[0][1].width()
    hoja = QImage(col * k, -(-len(fotos) // col) * (k + 22), QImage.Format.Format_RGB32)
    hoja.fill(QColor("#3c4650"))
    q = QPainter(hoja)
    q.setPen(QColor("#ffffff"))
    for i, (e, im) in enumerate(fotos):
        x, y = i % col * k, i // col * (k + 22)
        im.setDevicePixelRatio(1)
        q.drawImage(x, y, im)
        q.drawText(x + 8, y + k + 15, e)
    q.end()
    sal = RAIZ / "tmp" / f"{perfil.CARPETA.name}{'-' + skin if skin else ''}.png"
    sal.parent.mkdir(exist_ok=True)
    hoja.save(str(sal))
    print("fotos:", sal)


def main():
    import perfil
    ficha(perfil.PJ)
    piezas(perfil.CARPETA / "piezas")
    app = QApplication(sys.argv[:1])
    import pieza_forja
    for a in pieza_forja.AVISOS:
        falla("skin " + a)
    print("skins:", ", ".join(pieza_forja.LISTAS.values()))
    if skin and skin not in pieza_forja.SKINS:
        falla(f"no existe la skin «{skin}»")
    cuerpo(app, perfil, pieza_forja)
    print("CUMPLE" if not mal else f"NO CUMPLE: {len(mal)} fallas")
    return int(bool(mal))


if __name__ == "__main__":
    sys.exit(main())
