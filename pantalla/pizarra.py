"""Pizarra del compañero: vidrio sobre la pantalla viva, foto congelada con zoom o pizarra oscura. Dibuja el usuario y también el compañero."""
import math

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QPushButton, QWidget

from idioma import tr

COLORES = {"fuego": "#ff8a1f", "rojo": "#ff3b30", "amarillo": "#ffd60a", "verde": "#34c759", "azul": "#3fa9ff", "blanco": "#ffffff"}
HERR = [("mano", "\uE7C9", "Mover / ver"), ("lapiz", "\uEE56", "Lápiz"), ("resaltador", "\uE7E6", "Resaltador"), ("flecha", "\uE8AD", "Flecha"), ("linea", "\uE738", "Línea"),
        ("caja", "\uE739", "Caja"), ("circulo", "\uEA3A", "Círculo"), ("texto", "\uE8D2", "Texto"), ("borrador", "\uE75C", "Borrador")]
TIPOS = ("trazo", "resaltador", "flecha", "linea", "caja", "circulo", "texto")
FONDOS = ("vidrio", "foto", "pizarra")
ESTILO = """
QWidget#barra { background: rgba(15,28,43,240); border: 1px solid #c9a66b; border-radius: 22px; }
QPushButton { background: transparent; color: #f0dcb4; border: none; border-radius: 16px; min-width: 32px; min-height: 32px; font-family: 'Segoe Fluent Icons'; font-size: 16px; }
QPushButton:hover { background: rgba(255,158,44,70); }
QPushButton:checked { background: rgba(255,77,0,150); color: white; }
QToolTip { background: #0f1c2b; color: #f0dcb4; border: 1px solid #c9a66b; }
"""


class Forma:
    def __init__(self, tipo, pts, color="fuego", grosor=4.0, texto="", prog=1.0):
        self.tipo, self.pts, self.color, self.grosor, self.texto, self.prog = tipo, pts, color, grosor, texto, prog

    def lineas(self):
        """La forma como quebradas; así todas se trazan poco a poco igual."""
        p = self.pts
        if self.tipo in ("trazo", "resaltador"):
            return [p]
        if self.tipo == "texto" or len(p) < 2:
            return []
        a, b = p[0], p[-1]
        if self.tipo == "linea":
            return [[a, b]]
        if self.tipo == "flecha":
            t = math.atan2(b.y() - a.y(), b.x() - a.x())
            n = min(12 + self.grosor * 2.6, math.hypot(b.x() - a.x(), b.y() - a.y()) * .6)
            return [[a, b], [b - QPointF(math.cos(t + s * .45), math.sin(t + s * .45)) * n for s in (1,)] + [b] + [b - QPointF(math.cos(t - .45), math.sin(t - .45)) * n]]
        if self.tipo == "caja":
            return [[a, QPointF(b.x(), a.y()), b, QPointF(a.x(), b.y()), a]]
        c, rx, ry = (a + b) / 2, abs(b.x() - a.x()) / 2, abs(b.y() - a.y()) / 2
        return [[c + QPointF(rx * math.cos(i * math.pi / 32 - 1.9), ry * math.sin(i * math.pi / 32 - 1.9)) for i in range(65)]]

    def caja(self):
        r = QRectF(self.pts[0], self.pts[0])
        for q in self.pts[1:]:
            r = r.united(QRectF(q, q).adjusted(-.1, -.1, .1, .1))
        if self.tipo == "texto":
            r = QRectF(self.pts[0].x(), self.pts[0].y() - self.grosor * 5, max(20, len(self.texto) * self.grosor * 2.8), self.grosor * 7)
        return r

    def toca(self, q, m=9):
        if self.tipo == "texto":
            return self.caja().contains(q)
        for l in self.lineas():
            for a, b in zip(l, l[1:]):
                d = b - a
                n = d.x() ** 2 + d.y() ** 2
                t = 0 if n == 0 else max(0, min(1, QPointF.dotProduct(q - a, d) / n))
                e = q - (a + d * t)
                if math.hypot(e.x(), e.y()) < m + self.grosor / 2:
                    return True
        return False

    def pinta(self, p):
        c = QColor(COLORES.get(self.color, COLORES["fuego"]))
        if self.tipo == "texto":
            t = self.texto[:max(0, math.ceil(len(self.texto) * self.prog))]
            f = QFont("Segoe UI Semibold")
            f.setPixelSize(int(8 + self.grosor * 4))
            via = QPainterPath()
            for i, l in enumerate(t.split("\n")):
                via.addText(self.pts[0] + QPointF(0, i * f.pixelSize() * 1.25), f, l)
            p.strokePath(via, QPen(QColor(8, 14, 22, 220), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            return p.fillPath(via, c)
        ls = self.lineas()
        if not ls:
            return
        largo = [sum(math.hypot(b.x() - a.x(), b.y() - a.y()) for a, b in zip(l, l[1:])) for l in ls]
        queda = sum(largo) * self.prog
        via = QPainterPath()
        for l, n in zip(ls, largo):
            if queda <= 0 and self.prog < 1:
                break
            via.moveTo(l[0])
            if len(l) == 1:
                via.lineTo(l[0] + QPointF(.1, .1))
            for a, b in zip(l, l[1:]):
                s = math.hypot(b.x() - a.x(), b.y() - a.y())
                if self.prog < 1 and s > queda:
                    via.lineTo(a + (b - a) * max(0, queda / s))
                    queda = 0
                    break
                via.lineTo(b)
                queda -= s
        pluma = lambda col, w: QPen(col, w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        if self.tipo == "resaltador":
            c.setAlpha(95)
            return p.strokePath(via, pluma(c, self.grosor * 5))
        p.strokePath(via, pluma(QColor(8, 14, 22, 150), self.grosor + 3.5))      # reborde: se lee sobre claro y sobre oscuro
        p.strokePath(via, pluma(c, self.grosor))


class Pizarra(QWidget):
    pide = Signal(str)                    # guardar, copiar, preguntar, foto
    cerrada = Signal()

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setWindowTitle("Compañero pizarra")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.fondo, self.foto = "vidrio", QPixmap()
        self.formas, self.rehace, self.actual = [], [], None
        self.herr, self.color, self.grosor = "lapiz", "fuego", 4.0
        self.z, self.desp, self.solo_ver = 1.0, QPointF(), False
        self.cola, self.paso = [], None      # paso: frase que suena; None, sin esperar a la voz
        self.anima = QTimer(self, interval=16, timeout=self._avanza)
        self.anima.setTimerType(Qt.TimerType.PreciseTimer)
        self._barra()
        self.campo = QLineEdit(self)
        self.campo.setStyleSheet("background: rgba(15,28,43,235); color: white; border: 1px solid #c9a66b; border-radius: 6px; padding: 4px; font: 16px 'Segoe UI';")
        self.campo.hide()
        self.campo.returnPressed.connect(self._escrito)
        self.campo.installEventFilter(self)

    def _barra(self):
        b = self.barra = QWidget(self)
        b.setObjectName("barra")
        b.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        b.setStyleSheet(ESTILO)
        l = QHBoxLayout(b)
        l.setContentsMargins(10, 5, 10, 5)
        l.setSpacing(3)

        def boton(ic, tip, f, marca=False):
            x = QPushButton(ic, b)
            x.setToolTip(tr(tip))
            x.setAccessibleName(tr(tip))
            x.setCheckable(marca)
            x.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            x.clicked.connect(lambda *_: f())
            l.addWidget(x)
            return x
        self.b_herr = {h: boton(ic, f"{t} ({i + 1})", lambda h=h: self.usar(h), True) for i, (h, ic, t) in enumerate(HERR)}
        l.addSpacing(8)
        self.b_col = {}
        for n, c in COLORES.items():
            x = self.b_col[n] = boton("", n.capitalize(), lambda n=n: self.tintar(n), True)
            x.setStyleSheet(f"QPushButton {{ background: {c}; min-width: 18px; max-width: 18px; min-height: 18px; max-height: 18px; border-radius: 9px; border: 2px solid transparent; }} QPushButton:checked {{ background: {c}; border: 3px solid #0f1c2b; outline: none; min-width: 24px; max-width: 24px; min-height: 24px; max-height: 24px; border-radius: 12px; }}")
        l.addSpacing(8)
        boton("\uE738", "Más fino ([)", lambda: self.engrosar(-1))
        boton("\uE710", "Más grueso (])", lambda: self.engrosar(1))
        boton("\uE7A7", "Deshacer (Ctrl+Z)", self.deshacer)
        boton("\uE7A6", "Rehacer (Ctrl+Y)", self.rehacer)
        boton("\uE74D", "Borrar todo", self.limpiar)
        l.addSpacing(8)
        self.b_fondo = boton("\uE8B9", "Cambiar fondo: vidrio, foto con zoom, pizarra (F)", self.otro_fondo)
        boton("\uE74E", "Guardar imagen (Ctrl+S)", lambda: self.pide.emit("guardar"))
        boton("\uE8C8", "Copiar imagen (Ctrl+C)", lambda: self.pide.emit("copiar"))
        boton("\uE8BD", "Preguntar sobre lo dibujado", lambda: self.pide.emit("preguntar"))
        boton("\uE711", "Cerrar (Esc)", self.cerrar)
        self.usar("lapiz")
        self.tintar("fuego")

    # ---- abrir ----
    def abrir(self, g, fondo="vidrio", foto=None, herr="lapiz", zoom=1.0, raton=None, solo_ver=False):
        self.solo_ver = solo_ver
        self.setGeometry(g)
        self.fondo, self.foto = fondo, foto or QPixmap()
        self.z, self.desp = 1.0, QPointF()
        self.barra.setVisible(not solo_ver)
        self.barra.adjustSize()
        self.barra.move((g.width() - self.barra.width()) // 2, 10)
        self.usar(herr)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, solo_ver)
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, solo_ver)
        self.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus, solo_ver)
        self.show()
        self.raise_()
        if not solo_ver:
            self.activateWindow()
            self.setFocus()
        if zoom != 1:
            self.acercar(zoom, raton or QPointF(self.rect().center()))

    def cerrar(self):
        self.anima.stop()
        self.cola, self.formas, self.rehace, self.actual = [], [], [], None
        self.campo.hide()
        self.foto = QPixmap()
        self.hide()
        self.cerrada.emit()

    # ---- herramientas ----
    def usar(self, h):
        self.herr = h
        for k, b in self.b_herr.items():
            b.setChecked(k == h)
        self.setCursor({"mano": Qt.CursorShape.OpenHandCursor, "texto": Qt.CursorShape.IBeamCursor, "borrador": Qt.CursorShape.PointingHandCursor}.get(h, Qt.CursorShape.CrossCursor))

    def tintar(self, c):
        self.color = c
        for k, b in self.b_col.items():
            b.setChecked(k == c)

    def engrosar(self, s):
        self.grosor = max(2.0, min(16.0, self.grosor + 2 * s))

    def deshacer(self):
        if self.formas:
            self.rehace.append(self.formas.pop())
            self.update()

    def rehacer(self):
        if self.rehace:
            self.formas.append(self.rehace.pop())
            self.update()

    def limpiar(self):
        self.cola, self.formas = [], []
        self.update()

    def otro_fondo(self):
        n = FONDOS[(FONDOS.index(self.fondo) + 1) % 3]
        self.z, self.desp = 1.0, QPointF()
        if n == "foto" and self.foto.isNull():
            return self.pide.emit("foto")
        self.fondo = n
        self.update()

    def acercar(self, z, en):
        """Zoom con el punto bajo el cursor quieto."""
        if self.fondo == "vidrio":
            return
        z = max(1.0, min(8.0, z))
        e = self.a_escena(en)
        self.z = z
        self._mover(e * z - en)
        self.update()

    def _mover(self, d):
        self.desp = QPointF(max(0, min(d.x(), self.width() * (self.z - 1))), max(0, min(d.y(), self.height() * (self.z - 1))))

    def a_escena(self, p):
        return (p + self.desp) / self.z

    # ---- dibuja el compañero ----
    def explicar(self, formas, rect, paso=None):
        """formas ya comprobadas, en milésimas de rect. Se trazan una tras otra; con paso, cada una espera a su frase."""
        self.paso = paso
        q = lambda x, y: QPointF(rect.x() + x * rect.width() / 1000, rect.y() + y * rect.height() / 1000)
        for f in formas:
            x = Forma(f["tipo"], [q(*p) for p in f["pts"]], f["color"], 4.0 if paso is None else 3.0, f["texto"], 0.0)
            x.n = f.get("n", 1)
            self.cola.append(x)
        self.anima.start()

    def hasta(self, n):
        self.paso = n
        self.update()
        self.anima.start()

    def zona_de(self, n):
        """Rectángulo de lo que se señala en la frase n; None si esa frase no marca nada."""
        r = None
        for f in self.formas + self.cola:
            if getattr(f, "n", 0) == n:
                r = f.caja() if r is None else r.united(f.caja())
        return r

    def _avanza(self):
        f = next((x for x in self.formas if x.prog < 1), None)
        if f is None:
            i = next((i for i, x in enumerate(self.cola) if self.paso is None or x.n <= self.paso), None)
            if i is None:
                return self.anima.stop()
            f = self.cola.pop(i)
            self.formas.append(f)
        f.prog = min(1.0, f.prog + .016 / (.55 if f.tipo != "texto" else max(.25, len(f.texto) * .022)))
        self.update()

    # ---- eventos ----
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.RightButton:
            return self.deshacer()
        if self.campo.isVisible():
            self._escrito()
        q = self.a_escena(e.position())
        self.previa = e.position()
        if self.herr == "texto":
            self.donde = q
            self.campo.setGeometry(int(e.position().x()), int(e.position().y()) - 18, 320, 36)
            self.campo.clear()
            self.campo.show()
            self.campo.setFocus()
        elif self.herr == "borrador":
            self._borra(q)
        elif self.herr != "mano":
            self.actual = Forma("trazo" if self.herr == "lapiz" else self.herr, [q], self.color, self.grosor / math.sqrt(self.z))
        self.update()

    def mouseMoveEvent(self, e):
        q = self.a_escena(e.position())
        if self.actual:
            if self.actual.tipo in ("trazo", "resaltador"):
                u = self.actual.pts[-1]
                if math.hypot(q.x() - u.x(), q.y() - u.y()) * self.z > 1.5:
                    self.actual.pts.append(q)
            else:
                if e.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    q = self._recto(self.actual.pts[0], q)
                self.actual.pts[1:] = [q]
            self.update()
        elif e.buttons() & Qt.MouseButton.LeftButton and self.herr == "borrador":
            self._borra(q)
        elif self.herr == "mano" and self.z > 1:
            if e.buttons() & Qt.MouseButton.LeftButton:
                self._mover(self.desp + self.previa - e.position())
                self.previa = e.position()
            elif not self.barra.geometry().contains(e.position().toPoint()):      # la lupa sigue al cursor
                self._mover(e.position() * (self.z - 1))
            self.update()

    def _recto(self, a, q):
        d = q - a
        if self.herr in ("caja", "circulo"):
            n = max(abs(d.x()), abs(d.y()))
            return a + QPointF(math.copysign(n, d.x()), math.copysign(n, d.y()))
        t, n = round(math.atan2(d.y(), d.x()) / (math.pi / 12)) * math.pi / 12, math.hypot(d.x(), d.y())
        return a + QPointF(math.cos(t), math.sin(t)) * n

    def mouseReleaseEvent(self, e):
        if self.actual:
            if self.actual.tipo in ("trazo", "resaltador") or len(self.actual.pts) > 1:
                self.formas.append(self.actual)
                self.rehace = []
            self.actual = None
            self.update()

    def _borra(self, q):
        for f in reversed(self.formas):
            if f.toca(q, 9 / self.z):
                self.formas.remove(f)
                self.rehace.append(f)
                return self.update()

    def wheelEvent(self, e):
        self.acercar(self.z * 1.2 ** (e.angleDelta().y() / 120), e.position())

    def _escrito(self):
        t = self.campo.text().strip()
        self.campo.hide()
        if t:
            self.formas.append(Forma("texto", [self.donde], self.color, max(3.0, self.grosor) / math.sqrt(self.z), t))
        self.setFocus()
        self.update()

    def eventFilter(self, o, e):
        if o is self.campo and e.type() == QEvent.Type.KeyPress and e.key() == Qt.Key.Key_Escape:
            self.campo.clear()
            self._escrito()
            return True
        return False

    def keyPressEvent(self, e):
        k, ctrl = e.key(), e.modifiers() & Qt.KeyboardModifier.ControlModifier
        if k == Qt.Key.Key_Escape:
            self.cerrar()
        elif ctrl and k in (Qt.Key.Key_Z, Qt.Key.Key_Y):
            self.deshacer() if k == Qt.Key.Key_Z else self.rehacer()
        elif ctrl and k in (Qt.Key.Key_S, Qt.Key.Key_C):
            self.pide.emit("guardar" if k == Qt.Key.Key_S else "copiar")
        elif Qt.Key.Key_1 <= k <= Qt.Key.Key_9:
            self.usar(HERR[k - Qt.Key.Key_1][0])
        elif k == Qt.Key.Key_F:
            self.otro_fondo()
        elif e.text() in "[]" and e.text():
            self.engrosar(1 if e.text() == "]" else -1)

    # ---- pintar ----
    def _pinta(self, p, base=None):
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        if self.fondo == "pizarra":
            p.fillRect(self.rect(), QColor(17, 27, 38))
            p.save()
            p.translate(-self.desp)
            p.scale(self.z, self.z)
            p.setPen(QPen(QColor(120, 160, 190, 26), 0))
            for x in range(0, self.width() + 1, 32):
                p.drawLine(x, 0, x, self.height())
            for y in range(0, self.height() + 1, 32):
                p.drawLine(0, y, self.width(), y)
            p.restore()
        elif self.fondo == "foto" or base:
            p.drawPixmap(QRectF(self.rect()), base or self.foto, QRectF((base or self.foto).rect()) if self.z == 1 else self._recorte())
        elif not self.solo_ver:
            p.fillRect(self.rect(), QColor(0, 0, 0, 1))        # casi nada: lo justo para que Windows le dé los clics
        p.translate(-self.desp)
        p.scale(self.z, self.z)
        for f in self.formas + ([self.actual] if self.actual else []):
            vieja = self.solo_ver and self.paso is not None and getattr(f, "n", 0) < self.paso < 99
            p.setOpacity(.38 if vieja else 1.0)          # lo ya explicado queda tenue: la vista va a lo que nombra
            f.pinta(p)
        p.setOpacity(1.0)

    def _recorte(self):
        k = self.foto.width() / self.width()
        return QRectF(self.desp.x() / self.z * k, self.desp.y() / self.z * k, self.width() / self.z * k, self.height() / self.z * k)

    def paintEvent(self, _):
        p = QPainter(self)
        self._pinta(p)
        if not self.solo_ver:
            p.resetTransform()
            p.setPen(QPen(QColor("#c9a66b"), 2))
            p.drawRect(self.rect().adjusted(1, 1, -1, -1))
        p.end()

    def imagen(self, base=None):
        """Lo que se ve, sin la barra. base: foto de la pantalla para el fondo de vidrio."""
        k = self.devicePixelRatioF()
        im = QPixmap(int(self.width() * k), int(self.height() * k))
        im.setDevicePixelRatio(k)
        im.fill(QColor(17, 27, 38))
        p = QPainter(im)
        self._pinta(p, base if self.fondo == "vidrio" else None)
        p.end()
        return im


def comprobar(d):
    """Dibujo propuesto por Claude a formas válidas. Lo que no encaja se descarta: solo hay trazos, nunca órdenes."""
    if not isinstance(d, dict) or not isinstance(d.get("formas"), list):
        return None
    sale = []
    for f in d["formas"][:40]:
        if not isinstance(f, dict) or f.get("tipo") not in TIPOS:
            continue
        pts = f.get("pts")
        if not isinstance(pts, list) or not 1 <= len(pts) <= 200:
            continue
        ok = all(isinstance(p, list) and len(p) == 2 and all(isinstance(n, (int, float)) and not isinstance(n, bool) and -50 <= n <= 1050 for n in p) for p in pts)
        if not ok or f["tipo"] != "texto" and len(pts) < 2 or f["tipo"] == "texto" and not str(f.get("texto", "")).strip():
            continue
        n = f.get("n")
        sale.append({"n": n if isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 40 else 1, "tipo": f["tipo"], "pts": pts, "color": f.get("color") if f.get("color") in COLORES else "fuego", "texto": str(f.get("texto", ""))[:120]})
    return (d.get("en") if d.get("en") in ("ventana", "pizarra") else "mini", sale) if sale else None