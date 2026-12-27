"""Dibujo pequeño junto a la figura: se traza por partes, al ritmo de lo que va diciendo."""
from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QWidget

from idioma import tr
from pantalla.pizarra import Forma

ANCHO, ALTO, M = 440, 330, 14             # tarjeta 4:3; M: margen interior
GROSOR = 2.0
DURA_MS = 25000                           # tras acabar de hablar


class Mini(QWidget):
    ampliar = Signal()

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setWindowTitle("Compañero dibujo")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tr("Clic: verlo en grande. Clic derecho: cerrar."))
        self.resize(ANCHO, ALTO)
        self.specs, self.formas, self.espera, self.cajas, self.paso = [], [], [], [], 0
        self.anima = QTimer(self, interval=16, timeout=self._avanza)
        self.fin = QTimer(self, singleShot=True, interval=DURA_MS, timeout=self._caduca)

    def empezar(self):
        self.fin.stop()
        self.specs, self.formas, self.espera, self.cajas, self.paso = [], [], [], [], 0
        self.update()

    def agregar(self, specs):
        """specs ya comprobadas, en milésimas de la tarjeta; «n» es la frase en la que aparece cada una."""
        w, h = self.width() - 2 * M, self.height() - 2 * M
        for f in specs:
            pts = [QPointF(M + min(1000, max(0, x)) * w / 1000, M + min(1000, max(0, y)) * h / 1000) for x, y in f["pts"]]
            q = Forma(f["tipo"], pts, f["color"], GROSOR, f["texto"], 0.0)
            if q.tipo == "texto":
                self._acomodar(q)
            self.specs.append(f)
            self.espera.append((f.get("n", 1), q))
        self._mover()

    def _acomodar(self, q):
        """Deja el rótulo dentro de la tarjeta y sin pisar otro."""
        f = QFont("Segoe UI Semibold")
        f.setPixelSize(int(8 + q.grosor * 4))
        m = QFontMetricsF(f)
        ls = q.texto.split("\n")
        w, h, sube = max(m.horizontalAdvance(l) for l in ls), m.height() * len(ls), m.ascent()
        x = max(M / 2, min(q.pts[0].x(), self.width() - M / 2 - w))
        y0 = max(M / 2, min(q.pts[0].y() - sube, self.height() - M / 2 - h))
        for d in (0, 1, -1, 2, -2, 3, -3):
            r = QRectF(x, y0 + d * h * .55, w, h)
            if r.top() >= 2 and r.bottom() <= self.height() - 2 and not any(r.intersects(c) for c in self.cajas):
                break
        else:
            r = QRectF(x, y0, w, h)
        self.cajas.append(r)
        q.pts = [QPointF(r.x(), r.y() + sube)]

    def hasta(self, n):
        """Suelta lo que corresponde a la frase n y anteriores."""
        self.paso = max(self.paso, n)
        self._mover()

    def _mover(self):
        if any(n <= self.paso for n, _ in self.espera) and not self.anima.isActive():
            self.anima.start()

    def _avanza(self):
        f = next((x for x in self.formas if x.prog < 1), None)
        if f is None:
            i = next((i for i, (n, _) in enumerate(self.espera) if n <= self.paso), None)
            if i is None:
                return self.anima.stop()
            f = self.espera.pop(i)[1]
            self.formas.append(f)
        f.prog = min(1.0, f.prog + .016 / (.4 if f.tipo != "texto" else max(.2, len(f.texto) * .018)))
        self.update()

    def cortar(self):
        """El usuario interrumpió: lo que no se llegó a explicar no aparece."""
        self.espera = []
        if self.isVisible():
            self.fin.start()

    def _caduca(self):
        self.fin.start() if self.underMouse() else self.hide()

    def colocar(self, zona: QRect, figura: QRect, panel: QRect | None):
        """Encima del panel; si no cabe, al otro lado o debajo. Nunca tapa la figura."""
        w, h = self.width(), self.height()
        r = panel or figura
        der = figura.center().x() > zona.center().x()
        x = (r.right() - w if der else r.left()) if panel else (figura.left() - w - 8 if der else figura.right() + 8)
        y = r.top() - h - 8 if panel else figura.bottom() - h
        sitios = [(x, y), (r.left() - w - 8 if der else r.right() + 8, r.bottom() - h), (x, r.bottom() + 8), (figura.center().x() - w // 2, figura.top() - h - 8)]
        for x, y in sitios:
            q = QRect(int(x), int(y), w, h)
            if zona.contains(q) and not q.intersects(figura) and not (panel and q.intersects(panel)):
                break
        else:
            q = QRect(int(max(zona.left() + 4, min(sitios[1][0], zona.right() - w - 4))), int(max(zona.top() + 4, min(sitios[1][1], zona.bottom() - h - 4))), w, h)
        if q.topLeft() != self.pos():
            self.move(q.topLeft())

    def mousePressEvent(self, e):
        self.ampliar.emit() if e.button() == Qt.MouseButton.LeftButton else self.hide()

    def hideEvent(self, _):
        self.fin.stop()
        self.anima.stop()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor("#c9a66b"), 1.2))
        p.setBrush(QColor(15, 28, 43, 244))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 14, 14)
        for f in sorted(self.formas, key=lambda f: f.tipo == "texto"):      # los rótulos, encima de los trazos
            f.pinta(p)
        p.end()
