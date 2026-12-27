"""Convierte en archivo lo que escribió Claude: un SVG en PNG, o un guion que da un SVG por instante en MP4.

Corre en su propio proceso: al acabar devuelve toda la memoria. Uso: pintar.py diagrama|video origen destino
El guion se ejecuta en el motor de JavaScript de Qt, que no tiene acceso a archivos, red ni programas.
"""
import json
import re
import sys
import threading
import xml.etree.ElementTree as ET
from pathlib import Path

from PySide6.QtCore import QByteArray, QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

VETADO = re.compile(r"<\s*(?:image|foreignObject|script|style|use|marker|animate\w*)\b|(?:href|src)\s*=\s*[\"'](?!#)|url\(\s*[\"']?(?!#)|<!(?:DOCTYPE|ENTITY)", re.I)
FPS, ANCHO, ALTO = 24, 1280, 720
N = "{http://www.w3.org/2000/svg}"


def abrir(svg: str, medir=True):
    """El dibujo y sus defectos: textos cortados, encimados o más anchos que su recuadro."""
    m = VETADO.search(svg)
    if m:
        raise ValueError(f"usa {m[0]!r}, que no está permitido")
    if "marker-" in svg:
        raise ValueError("usa marker; dibuja cada punta de flecha con un <polygon>")
    raiz = ET.fromstring(svg)
    if raiz.tag != N + "svg" or not raiz.get("viewBox"):
        raise ValueError("falta <svg xmlns viewBox>")
    if any(True for _ in raiz.iter(N + "tspan")):
        raise ValueError("usa <tspan>; cada línea de texto va en su propio <text>")
    textos, cajas, rectas = [], [], []
    if medir:
        for i, e in enumerate(raiz.iter()):
            if e.tag in (N + "text", N + "rect"):
                e.set("id", f"m{i}")
                (textos if e.tag == N + "text" else cajas).append((f"m{i}", (e.text or "").strip()))
            elif e.tag in (N + "line", N + "polyline"):
                e.set("id", f"m{i}")
                n = [float(e.get(k, 0)) for k in ("x1", "y1", "x2", "y2")] if e.tag == N + "line" else [float(x) for x in re.findall(r"-?[\d.]+", e.get("points", ""))]
                rectas.append((f"m{i}", [QPointF(*n[k:k + 2]) for k in range(0, len(n) - 1, 2)]))
        ET.register_namespace("", N[1:-1])
        svg = ET.tostring(raiz, encoding="unicode")
    r = QSvgRenderer(QByteArray(svg.encode("utf8")))
    if not r.isValid():
        raise ValueError("Qt no pudo leer el SVG")
    if not medir:
        return r, []
    v = r.viewBoxF()
    caja = lambda i: r.transformForElement(i).mapRect(r.boundsOnElement(i))
    t = [(x, caja(i)) for i, x in textos if x]
    c = [q for q in (caja(i) for i, _ in cajas) if q.width() < v.width() * .95]
    mal = []
    for k, (x, q) in enumerate(t):
        if not v.adjusted(-2, -2, 2, 2).contains(q):
            mal.append(f"«{x}» se sale del lienzo")
        dentro = [b for b in c if b.contains(q.center())]
        if dentro:
            b = min(dentro, key=lambda b: b.width() * b.height())
            if q.width() > b.width() + 1 or q.height() > b.height() * 1.25:
                mal.append(f"«{x}» mide {q.width():.0f} de ancho y su recuadro {b.width():.0f}")
        for y, p in t[k + 1:]:
            s = q.intersected(p)
            if s.width() > 3 and s.height() > .3 * min(q.height(), p.height()):
                mal.append(f"«{x}» y «{y}» se enciman")
    for i, pts in rectas:
        m = r.transformForElement(i)
        for a, b in zip(pts, pts[1:]):
            a, b = m.map(a), m.map(b)
            mal += [f"una línea cruza «{x}»" for x, q in t if cruza(a, b, q.adjusted(3, q.height() * .25, -3, -q.height() * .25))]
    return r, mal


def cruza(a, b, q):
    """Si el tramo ab pasa por dentro del rectángulo."""
    l = QLineF(a, b)
    lados = (QLineF(q.topLeft(), q.topRight()), QLineF(q.bottomLeft(), q.bottomRight()), QLineF(q.topLeft(), q.bottomLeft()), QLineF(q.topRight(), q.bottomRight()))
    return q.contains(a) or q.contains(b) or any(l.intersects(s)[0] == QLineF.IntersectionType.BoundedIntersection for s in lados)


def lamina(r, w, h):
    im = QImage(w, h, QImage.Format.Format_RGB888)
    im.fill(Qt.GlobalColor.white)
    p = QPainter(im)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    v = r.viewBoxF()
    e = min(w / v.width(), h / v.height())
    r.render(p, QRectF((w - v.width() * e) / 2, (h - v.height() * e) / 2, v.width() * e, v.height() * e))
    p.end()
    return im


def diagrama(origen, destino):
    r, mal = abrir(origen)
    v = r.viewBoxF()
    e = 2400 / max(v.width(), v.height())
    if not lamina(r, round(v.width() * e), round(v.height() * e)).save(destino):
        raise OSError("no se pudo escribir la imagen")
    return mal


def video(origen, destino):
    import av
    import numpy as np
    from PySide6.QtQml import QJSEngine
    js = QJSEngine()
    reloj = threading.Timer(60, lambda: js.setInterrupted(True))     # un bucle sin fin no deja el proceso colgado
    reloj.daemon = True
    reloj.start()
    x = js.evaluate(origen)
    if x.isError():
        raise ValueError(f"línea {x.property('lineNumber').toInt()}: {x.toString()}")
    f = js.globalObject().property("cuadro")
    if not f.isCallable():
        raise ValueError("falta la función cuadro(t)")
    d = js.globalObject().property("DURACION")
    dura = max(3.0, min(20.0, d.toNumber() if d.isNumber() else 8.0))

    def pide(t):
        s = f.call([js.toScriptValue(t)])
        if s.isError():
            raise ValueError(f"en t={t:.2f}: {s.toString()}")
        return s.toString()
    mal = []
    for t in (0, .25, .5, .75, 1):
        mal += [f"en t={t}: {m}" for m in abrir(pide(t))[1]]
    n = round(dura * FPS)
    with av.open(destino, "w", options={"movflags": "+faststart"}) as s:
        c = s.add_stream("libx264", rate=FPS)
        c.width, c.height, c.pix_fmt, c.options = ANCHO, ALTO, "yuv420p", {"crf": "20", "preset": "veryfast"}
        for k in range(n):
            im = lamina(abrir(pide(k / (n - 1)), medir=False)[0], ANCHO, ALTO)
            a = np.frombuffer(im.constBits(), np.uint8).reshape(ALTO, im.bytesPerLine())[:, :ANCHO * 3].reshape(ALTO, ANCHO, 3)
            s.mux(c.encode(av.VideoFrame.from_ndarray(a.copy(), format="rgb24")))
        s.mux(c.encode())
    return mal


if __name__ == "__main__":
    app = QGuiApplication(sys.argv[:1])
    tipo, origen, destino = sys.argv[1:4]
    try:
        sale = {"defectos": list(dict.fromkeys({"diagrama": diagrama, "video": video}[tipo](Path(origen).read_text(encoding="utf8"), destino)))[:8]}
    except Exception as e:
        sale = {"error": f"{e}"[:400]}
    print(json.dumps(sale))
