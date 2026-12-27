"""Lazo: se rodea o se encuadra una zona de la pantalla congelada. Un clic sin arrastrar toma la ventana de trabajo."""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from idioma import tr


class Lazo(QWidget):
    listo = Signal(object)                # QPixmap recortado, o None si se canceló

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setWindowTitle("Compañero lazo")
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.foto, self.pts, self.ventana, self.rotulo = QPixmap(), [], QRectF(), ""

    def abrir(self, g, foto, ventana, rotulo, claro="#ff9e2c", vivo="#ff4d00"):
        self.setGeometry(g)
        self.foto, self.pts, self.ventana, self.rotulo = foto, [], ventana, rotulo
        self.claro, self.vivo = QColor(claro), QColor(vivo)
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus()

    def zona(self):
        r = self._via().boundingRect() if self.pts else QRectF()
        if r.width() < 12 or r.height() < 12:
            r = self.ventana if self.ventana.isValid() and (not self.pts or self.ventana.contains(self.pts[0])) else QRectF(self.rect())
        return r.intersected(QRectF(self.rect()))

    def _via(self):
        v = QPainterPath(self.pts[0])
        for q in self.pts[1:]:
            v.lineTo(q)
        return v

    def _fin(self, im):
        self.hide()
        self.foto = QPixmap()
        self.listo.emit(im)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.RightButton:
            return self._fin(None)
        self.pts = [e.position()]
        self.update()

    def mouseMoveEvent(self, e):
        if self.pts:
            self.pts.append(e.position())
            self.update()

    def mouseReleaseEvent(self, e):
        if self.pts and e.button() == Qt.MouseButton.LeftButton:
            k, r = self.foto.width() / self.width(), self.zona()
            im = self.foto.copy(int(r.x() * k), int(r.y() * k), int(r.width() * k), int(r.height() * k))
            im.setDevicePixelRatio(1)
            self._fin(im)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self._fin(None)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.drawPixmap(QRectF(self.rect()), self.foto, QRectF(self.foto.rect()))
        r = self.zona()
        fuera = QPainterPath()
        fuera.addRect(QRectF(self.rect()))
        dentro = QPainterPath()
        dentro.addRect(r)
        p.fillPath(fuera.subtracted(dentro), QColor(8, 14, 22, 120))
        for c, w in ((QColor(self.vivo.red(), self.vivo.green(), self.vivo.blue(), 80), 9), (self.vivo, 4), (self.claro, 1.6)):
            p.setPen(QPen(c, w))
            p.drawRect(r)
        if len(self.pts) > 1:
            for c, w in ((self.vivo, 5), (self.claro, 2)):
                p.strokePath(self._via(), QPen(c, w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setFont(QFont("Segoe UI Semibold", 11))
        t = tr(self.rotulo) + "  ·  " + tr("arrastra para rodear, clic para la ventana, Esc cancela")
        w = p.fontMetrics().horizontalAdvance(t) + 32
        c = QRectF((self.width() - w) / 2, 14, w, 34)
        p.setPen(QPen(QColor("#c9a66b"), 1))
        p.setBrush(QColor(15, 28, 43, 240))
        p.drawRoundedRect(c, 17, 17)
        p.setPen(QColor("#f0dcb4"))
        p.drawText(c, Qt.AlignmentFlag.AlignCenter, t)
        p.end()