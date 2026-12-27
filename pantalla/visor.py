"""Visor propio para vídeos, imágenes y PDF. Se crea al usarlo y se destruye al cerrarlo."""
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QImageReader, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

from idioma import tr

VIDEO = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".wmv", ".mp3", ".wav", ".m4a"}
IMAGEN = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".svg"}
TODO = VIDEO | IMAGEN | {".pdf"}
ESTILO = """
QWidget#visor { background: #0f1c2b; } QLabel { color: #f0dcb4; font: 14px 'Segoe UI'; }
QPushButton { background: transparent; color: #f0dcb4; border: none; border-radius: 15px; min-width: 30px; min-height: 30px; font: 15px 'Segoe Fluent Icons'; }
QPushButton:hover { background: rgba(255,158,44,70); }
QSlider::groove:horizontal { height: 4px; background: #33475c; border-radius: 2px; } QSlider::sub-page:horizontal { background: #ff9e2c; border-radius: 2px; }
QSlider::handle:horizontal { background: #ffe9b0; width: 14px; margin: -5px 0; border-radius: 7px; }
"""


class Visor(QWidget):
    cerrado = Signal()

    def __init__(self, ruta: Path, g):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.WindowStaysOnTopHint)
        self.setObjectName("visor")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setStyleSheet(ESTILO)
        self.setWindowTitle(ruta.name)
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(8, 8, 8, 8)
        self.rep, self.foto, self.error = None, None, ""
        e = ruta.suffix.lower()
        (self._video if e in VIDEO else self._pdf if e == ".pdf" else self._imagen)(ruta)
        w, h = int(g.width() * .72), int(g.height() * .8)
        self.setGeometry(g.x() + (g.width() - w) // 2, g.y() + (g.height() - h) // 2 + 14, w, h)

    def _boton(self, l, ic, tip, f):
        b = QPushButton(ic)
        b.setToolTip(tr(tip))
        b.setAccessibleName(tr(tip))
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.clicked.connect(lambda *_: f())
        l.addWidget(b)
        return b

    def _video(self, ruta):
        from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        from PySide6.QtMultimediaWidgets import QVideoWidget
        self.pan = QVideoWidget(self)
        self.v.addWidget(self.pan, 1)
        l = QHBoxLayout()
        self.v.addLayout(l)
        self.rep, self.son = QMediaPlayer(self), QAudioOutput(self)
        self.rep.setAudioOutput(self.son)
        self.rep.setVideoOutput(self.pan)
        b = self._boton(l, "\uE769", "Pausa o sigue (espacio)", self.pausa)
        self._boton(l, "\uED3C", "Atrás 10 s", lambda: self.rep.setPosition(max(0, self.rep.position() - 10000)))
        self._boton(l, "\uED3D", "Adelante 10 s", lambda: self.rep.setPosition(self.rep.position() + 10000))
        s, t = QSlider(Qt.Orientation.Horizontal), QLabel("0:00")
        s.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        l.addWidget(s, 1)
        l.addWidget(t)
        self._boton(l, "\uE740", "Pantalla completa (F)", self.completa)
        m = lambda x: f"{x // 60000}:{x // 1000 % 60:02d}"
        self.rep.durationChanged.connect(lambda d: s.setMaximum(d))
        self.rep.positionChanged.connect(lambda p: (s.isSliderDown() or s.setValue(p), t.setText(f"{m(p)} / {m(self.rep.duration())}")))
        s.sliderMoved.connect(self.rep.setPosition)
        self.rep.playbackStateChanged.connect(lambda e: b.setText("\uE769" if e == QMediaPlayer.PlaybackState.PlayingState else "\uE768"))
        self.rep.errorOccurred.connect(lambda _, e: (setattr(self, "error", e), t.setText("No se pudo reproducir: " + e)))
        self.rep.setSource(QUrl.fromLocalFile(str(ruta)))
        self.rep.play()

    def _pdf(self, ruta):
        from PySide6.QtPdf import QPdfDocument
        from PySide6.QtPdfWidgets import QPdfView
        d = QPdfDocument(self)
        d.load(str(ruta))
        self.pan = QPdfView(self)
        self.pan.setDocument(d)
        self.pan.setPageMode(QPdfView.PageMode.MultiPage)
        self.pan.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        self.v.addWidget(self.pan, 1)
        l = QHBoxLayout()
        self.v.addLayout(l)
        n = QLabel(f"{d.pageCount()} páginas" if d.pageCount() else "No se pudo abrir el PDF")
        self.error = "" if d.pageCount() else "PDF ilegible o con contraseña"
        l.addWidget(n, 1)

        def z(f):
            k = self.pan.zoomFactor() if self.pan.zoomMode() == QPdfView.ZoomMode.Custom else 1.0
            self.pan.setZoomMode(QPdfView.ZoomMode.Custom)
            self.pan.setZoomFactor(max(.2, min(6, k * f)))
        self._boton(l, "\uE71F", "Alejar", lambda: z(1 / 1.25))
        self._boton(l, "\uE8A3", "Acercar", lambda: z(1.25))
        self._boton(l, "\uE740", "Pantalla completa (F)", self.completa)

    def _imagen(self, ruta):
        QImageReader.setAllocationLimit(1024)
        r = QImageReader(str(ruta))
        r.setAutoTransform(True)
        im = r.read()
        self.foto = QPixmap.fromImage(im)
        self.error = r.errorString() if im.isNull() else ""
        self.pan = QLabel("No se pudo abrir la imagen: " + self.error if self.error else "")
        self.pan.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pan.setMinimumSize(80, 80)
        self.v.addWidget(self.pan, 1)

    def resizeEvent(self, e):
        if self.foto and not self.foto.isNull():
            k = self.devicePixelRatioF()
            s = self.foto.scaled(self.pan.size() * k, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            s.setDevicePixelRatio(k)
            self.pan.setPixmap(s)

    def pausa(self):
        if self.rep:
            self.rep.pause() if self.rep.isPlaying() else self.rep.play()

    def completa(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key.Key_Escape:
            self.showNormal() if self.isFullScreen() else self.close()
        elif k == Qt.Key.Key_Space:
            self.pausa()
        elif k == Qt.Key.Key_F:
            self.completa()

    def closeEvent(self, e):
        if self.rep:
            self.rep.stop()
        self.cerrado.emit()
        e.accept()