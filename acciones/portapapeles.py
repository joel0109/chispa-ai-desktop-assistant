"""Historial del portapapeles: solo texto, solo en memoria y nunca lo que parezca una credencial."""
from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QGuiApplication

from acciones import secretos

RESERVADO = ("ExcludeClipboardContentFromMonitorProcessing", "Clipboard Viewer Ignore", "CanIncludeInClipboardHistory")   # lo ponen los gestores de claves


class Porta(QObject):
    def __init__(self, a):
        super().__init__(a)
        self.a, self.h = a, []
        self.espera = QTimer(self, singleShot=True, interval=150, timeout=self.anotar)
        QGuiApplication.clipboard().dataChanged.connect(self.espera.start)

    def anotar(self):
        m = QGuiApplication.clipboard().mimeData()
        if m is None or any(r in f for f in m.formats() for r in RESERVADO) or not m.hasText():
            return
        self.agregar(m.text())

    def agregar(self, t):
        if not t.strip() or len(t) > 200_000 or secretos.tiene(t):
            return
        self.h = [t] + [x for x in self.h if x != t][:7]

    def opciones(self):
        return [(" ".join(t.split())[:26], "text", lambda t=t: self.a.pegar(t)) for t in self.h]

    def fragmentos(self):
        return [(r, "snippet", lambda t=t: self.a.pegar(t)) for r, t in self.a.aro.menus.actual.fragmentos]