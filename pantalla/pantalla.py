"""Lo que el compañero pone en pantalla: pizarra, zoom, lazo, capturas y visor."""
import ctypes
import os
import re
import time
from ctypes import wintypes
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QCursor, QGuiApplication

from acciones.sistema import CASA, simple
from idioma import tr
from pantalla.lazo import Lazo
from pantalla.mini import Mini
from pantalla.pizarra import Pizarra
from pantalla.visor import IMAGEN, TODO, VIDEO, Visor

u32 = ctypes.WinDLL("user32")
CAPTURAS = CASA / "Pictures" / tr("Capturas del asistente")
LUGARES = [CASA / n for n in ("Videos", "Pictures", "Downloads", "Desktop", "Documents")]
RUIDO = set("el la los las un una de del en mi mis me que con video videos imagen imagenes foto fotos pdf plano lamina archivo documento captura capturas ultimo ultima ultimos ultimas por favor".split())


def png(pm, lado=1800) -> bytes:
    if max(pm.width(), pm.height()) > lado:
        pm = pm.scaled(lado, lado, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    d = QByteArray()
    b = QBuffer(d)
    b.open(QIODevice.OpenModeFlag.WriteOnly)
    pm.save(b, "PNG")
    return bytes(d)


def buscar(t: str, lugares=LUGARES, tope_s=8.0) -> list[Path]:
    """Archivos que se pueden proyectar y contienen lo dicho en su nombre, el más reciente primero."""
    p = Path(os.path.expandvars(t.strip('" ')))
    if p.is_absolute() and not str(p).startswith("\\\\") and p.is_file():
        return [p] if p.suffix.lower() in TODO else []
    s = simple(t)
    ext = VIDEO if "video" in s else {".pdf"} if re.search(r"\bpdf\b", s) else IMAGEN if re.search(r"\b(?:imagen|imagenes|fotos?|capturas?)\b", s) else TODO
    w = [x for x in re.findall(r"\w+", s) if x not in RUIDO]
    if not w and "ultim" not in s and ext is TODO:
        return []
    if "captura" in s and not w:
        lugares = [CAPTURAS, CASA / "Pictures/Screenshots"]
    fin, sale, cola = time.monotonic() + tope_s, [], [(d, 0) for d in lugares if d.is_dir()]
    while cola and time.monotonic() < fin:
        d, n = cola.pop(0)                  # por niveles: lo cercano aparece antes de que se acabe el tiempo
        try:
            for e in os.scandir(d):
                if e.is_dir(follow_symlinks=False):
                    if n < 7 and not e.name.startswith((".", "_", "node_modules", "venv")):
                        cola.append((e.path, n + 1))
                elif os.path.splitext(e.name)[1].lower() in ext and all(x in simple(e.name) for x in w):
                    sale.append((e.stat().st_mtime, Path(e.path)))
        except OSError:
            pass
    return [p for _, p in sorted(sale, reverse=True)]


class Pantalla(QObject):
    def __init__(self, a):
        super().__init__(a)
        self.va = 0                          # frase cuyo punto señala la figura
        self.quita = QTimer(self, singleShot=True, timeout=lambda: self.recorriendo and self._p.cerrar())
        self.a, self._p, self._l, self._m, self.visores = a, None, None, None, []

    # ---- piezas, creadas al primer uso ----
    @property
    def p(self):
        if not self._p:
            self._p = Pizarra()
            self._p.pide.connect(self._pide)
            self._p.cerrada.connect(self._cerrada)
        return self._p

    @property
    def m(self):
        if not self._m:
            self._m = Mini()
            self._m.ampliar.connect(self._ampliar)
        return self._m

    @property
    def activa(self):
        return bool(self._m and self._m.isVisible() or self._p and self._p.isVisible() or self._l and self._l.isVisible())

    @property
    def dibujando(self):
        return bool(self._p and self._p.isVisible() and not self._p.solo_ver)

    def monitor(self):
        return QGuiApplication.screenAt(self.a.centro()) or QGuiApplication.primaryScreen()

    def foto(self, usar):
        """Foto del monitor sin el compañero ni su pizarra; las notas sí salen."""
        s, mias = self.monitor(), [self.a.c.v, self.a.pan, self.a.aro.v, self.a.mandos, self.a.ley] + [x for x in (self._p, self._m) if x]
        hs = [int(v.winId()) for v in mias]
        for h in hs:
            u32.SetWindowDisplayAffinity(wintypes.HWND(h), 0x11)

        def toma():
            im = s.grabWindow(0)
            for h in hs:
                u32.SetWindowDisplayAffinity(wintypes.HWND(h), 0)
            self.a.falla("Windows no entregó la imagen de la pantalla.") if im.isNull() else usar(im)
        QTimer.singleShot(130, toma)

    # ---- mini dibujo ----
    def mini(self, formas, nuevo):
        """formas ya comprobadas que se suman al dibujo de esta respuesta. nuevo: empieza otro."""
        if nuevo:
            self.m.empezar()
        self.m.agregar(formas)
        self.colocar_mini()
        if not self.m.isVisible():
            self.m.show()

    def colocar_mini(self):
        if self._m:
            self._m.colocar(self.a.zona(), self.a.c.v.geometry(), self.a.pan.geometry() if self.a.pan.isVisible() else None)

    # ---- recorrido sobre la ventana ----
    def recorrer(self, formas, rect, nuevo, paso):
        """Marca encima de lo que el usuario tiene abierto. La figura va a cada punto cuando lo nombra."""
        g = self.monitor().geometry()
        if nuevo:
            if self._m:
                self._m.hide()
            self.p.formas, self.p.cola = [], []
            self.p.abrir(g, "vidrio", solo_ver=True)
            self.quita.stop()
            self.va = 0
        self.p.explicar(formas, QRectF(rect.translated(-g.topLeft())), paso)
        self._arriba()
        self.ritmo(paso)

    @property
    def recorriendo(self):
        return bool(self._p and self._p.isVisible() and self._p.solo_ver and self._p.paso is not None)

    def _ir(self, n):
        r = self.p.zona_de(n)
        if r is None or self.va == n:
            return
        self.va = n
        v, z, o = self.a.c.v, self.a.zona(), self.p.pos()
        w, h = v.width(), v.height()
        b = r.toRect().translated(o)
        marcas = [f.caja().toRect().translated(o) for f in self.p.formas + self.p.cola if getattr(f, "n", 0) in (n, n + 1)]
        # el dibujo de la figura ocupa el centro de su ventana: se arrima un poco sobre el margen vacío
        m = int(w * .16)
        sitios = [QPoint(b.right() - m + 6, b.center().y() - h // 2), QPoint(b.left() - w + m - 6, b.center().y() - h // 2),
                  QPoint(b.center().x() - w // 2, b.bottom() + 6), QPoint(b.center().x() - w // 2, b.top() - h - 6)]

        def costo(p):
            q = QRect(max(z.left(), min(p.x(), z.right() - w)), max(z.top(), min(p.y(), z.bottom() - h)), w, h)
            t = q.adjusted(m, 0, -m, 0)
            c = sum(t.intersected(k).width() * t.intersected(k).height() for k in marcas if t.intersects(k))
            return c, q.topLeft()
        self.a.c.deslizar(min((costo(p) for p in sitios), key=lambda x: x[0])[1])

    def acaba_recorrido(self, dura=15000):
        """Queda todo marcado un rato y la figura vuelve a su sitio."""
        self.p.hasta(99)
        self.quita.start(dura)
        self.a.c.regresar()

    def ritmo(self, n):
        if self.recorriendo and self.p.paso != 99:
            self.p.hasta(n)
            self._ir(n)
        if self._m and self._m.isVisible():
            self._m.hasta(n)

    def acaba_mini(self):
        """Terminó de hablar: aparece lo que falte y empieza la cuenta para quitarlo."""
        if self._m and self._m.isVisible():
            self._m.hasta(99)
            self._m.fin.start()

    def _ampliar(self):
        f = self._m.specs
        self._m.hide()
        self.explicar(f, None)

    # ---- pizarra y zoom ----
    def _cerrada(self):
        self.a.descansar()
        self.a.c.regresar()

    def _arriba(self):
        self.a.c.v.raise_()
        if self.a.pan.isVisible():
            self.a.pan.raise_()

    def pizarra(self, fondo="vidrio"):
        if self.dibujando:
            self.p.fondo = fondo
            self.p.update()
            return
        self.p.abrir(self.monitor().geometry(), fondo)
        self._arriba()

    def zoom(self, pct=200):
        c, g = QCursor.pos(), self.monitor().geometry()
        en = QPointF(c - g.topLeft()) if g.contains(c) else QPointF(g.width() / 2, g.height() / 2)

        def abre(im):
            self.p.abrir(g, "foto", im, "mano", pct / 100, en)
            self._arriba()
        self.foto(abre)

    def explicar(self, formas, rect: QRect | None):
        """rect: zona de pantalla señalada; sin ella, la pizarra oscura."""
        g = self.monitor().geometry()
        if rect:
            r = QRectF(rect.translated(-g.topLeft()))
            self.p.formas, self.p.cola = [], []
            self.quita.stop()
            self.p.abrir(g, "vidrio", solo_ver=True)
        else:
            r = QRectF(g.width() * .06, 70, g.width() * .72, g.height() * .82)
            if self.dibujando:
                self.p.limpiar()
            else:
                self.p.abrir(g, "pizarra")
            z, v = self.a.zona(), self.a.c.v
            self.a.c.deslizar(QPoint(z.right() + 1 - v.width(), z.bottom() + 1 - v.height()))      # deja libre el dibujo
        self._arriba()
        self.p.explicar(formas, r)

    def cerrar_pizarra(self):
        if self._m:
            self._m.hide()
        if self._p and self._p.isVisible():
            self._p.cerrar()

    def lamina(self, usar):
        """La pizarra como imagen; sobre vidrio, con lo que hay debajo."""
        self.foto(lambda im: usar(self.p.imagen(im))) if self.p.fondo == "vidrio" else usar(self.p.imagen())

    def _pide(self, que):
        if que == "foto":
            def pon(im):
                self.p.foto, self.p.fondo = im, "foto"
                self.p.update()
            return self.foto(pon)
        if que == "preguntar":
            return self.lamina(lambda im: self.a.escribir("¿Qué quieres saber de lo dibujado?", lambda t: self.a.preguntar(t, "Pizarra del usuario en la imagen.", png(im))))

        def con(im):
            if que == "copiar":
                QGuiApplication.clipboard().setPixmap(im)
                return self.a.exito("Pizarra copiada.", voz=False)
            f = self.guardar(im, "Pizarra")
            self.a.panel("Guardada", str(f), self.botones(f), dura=9000)
        self.lamina(con)

    # ---- capturas ----
    def guardar(self, im, que="Captura") -> Path:
        CAPTURAS.mkdir(parents=True, exist_ok=True)
        f, n = CAPTURAS / f"{que} {time.strftime('%Y-%m-%d %H.%M.%S')}.png", 2
        while f.exists():
            f, n = f.with_stem(f"{f.stem} {n}"), n + 1
        if not im.save(str(f)):
            raise OSError(f"no se pudo escribir {f}")
        return f

    def botones(self, f):
        return [("Proyectar", lambda: self.ver(f)), ("Carpeta", lambda: os.startfile(f.parent))]

    def lazo(self, rotulo, usar):
        v = self.a.objetivo()

        def abre(im):
            if not self._l:
                self._l = Lazo()
                self._l.listo.connect(lambda im: self.a.descansar() if im is None else self._usar(im))
            l, g, r = self._l, self.monitor().geometry(), QRectF()
            if v:
                k = self.monitor().devicePixelRatio()
                x0, y0, x1, y1 = (n / k for n in v["rect"])
                r = QRectF(x0 - g.x(), y0 - g.y(), x1 - x0, y1 - y0).intersected(QRectF(0, 0, g.width(), g.height()))
            self._usar = usar
            l.abrir(g, im, r, rotulo, *self.a.fuego())
            self.a.c.v.raise_()
        self.foto(abre)

    # ---- visor ----
    def ver(self, f: Path):
        v = Visor(f, self.monitor().availableGeometry())
        self.visores.append(v)
        v.cerrado.connect(lambda: v in self.visores and self.visores.remove(v))
        v.show()
        v.activateWindow()
        self.a.descansar()
        return v

    def cerrar(self):
        for v in [*self.visores, self._p, self._l]:
            if v:
                v.close()