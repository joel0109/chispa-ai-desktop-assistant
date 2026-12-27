"""Aro de Fuego: apertura, apunte por dirección, sub-arco y ejecución. El dibujo está en qml/Aro.qml.

Dos formas de uso. Sostenido: se pulsa el torso y se desliza; manda la dirección desde el punto pulsado y se ejecuta al soltar.
Abierto: tras un clic corto el aro se queda; manda la posición del cursor respecto al centro dibujado.
"""
import ctypes
import math
import time
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, QTimer
from PySide6.QtGui import QColor

from acciones import contexto
from acciones.registro import ICONOS, R
from aro.menus import Menus, Opcion
from idioma import tr

u32 = ctypes.WinDLL("user32")
RADIO, RADIO2, ANCHO, ALTO = 165, 330, 1060, 790
ESC, ID_ESC = 0x1B, 0x4652


def dif(a, b):
    """Diferencia entre dos ángulos en grados, de -180 a 180."""
    return (a - b + 180) % 360 - 180


class Aro(QObject):
    def __init__(self, a):
        super().__init__(a)
        self.a = a
        self.menus = Menus(Path(__file__).resolve().parents[1] / "menus.json", self)
        self.menus.fallo.connect(lambda e: a.falla(f"menus.json no se aplicó; sigue el menú anterior.\n{e}"))
        self.v, self.rec = a._ventana("Aro"), a._ventana("Receptor")
        self.rec.soltado.connect(self._clic)
        self.abierto = self.sostenido = False
        self.sector = self.hija = -1
        self.sub, self.angs, self.fijo, self.toco = [], [], False, False
        self.dist = self.ang = 0.0
        self.centro = self.origen = QPoint()
        QTimer.singleShot(2500, self.calentar)

    def calentar(self):
        """Un cuadro transparente al arrancar: compila el sombreador antes del primer uso."""
        if not self.abierto:
            self.v.setGeometry(self.a.zona().x(), self.a.zona().y(), ANCHO, ALTO)
            self.v.show()
            QTimer.singleShot(250, lambda: self.abierto or self.v.hide())

    # ---- abrir y cerrar ----
    def colores(self, claro, vivo):
        self.v.setProperty("claro", QColor(claro))
        self.v.setProperty("vivo", QColor(vivo))

    @staticmethod
    def geometria(figura, g):
        """Escala y centro del aro: lo más cerca de la figura que deja la pantalla."""
        k = min(1.0, g.height() / ALTO, g.width() / ANCHO)
        w, h = ANCHO * k / 2, ALTO * k / 2
        lim = lambda x, a, b: int(max(a, min(b, x))) if a <= b else int((a + b) / 2)
        return k, QPoint(lim(figura.x(), g.left() + w, g.right() + 1 - w), lim(figura.y(), g.top() + h, g.bottom() + 1 - h))

    def abrir(self, origen=None):
        """origen: punto pulsado si el botón sigue abajo."""
        if self.abierto:
            return
        a, g = self.a, self.a.zona()
        self.k, self.centro = self.geometria(a.centro(), g)
        self.g, self.m = g, self.menus.actual
        self.radio, self.radio2 = RADIO * self.k, RADIO2 * self.k
        self.ventana = a.objetivo()
        self.sostenido, self.origen = origen is not None, origen or self.centro
        self.sector = self.hija = -1
        self.sub, self.angs, self.fijo, self.toco = [], [], False, False
        v = self.v
        w, h = int(ANCHO * self.k), int(ALTO * self.k)
        v.setGeometry(self.centro.x() - w // 2, self.centro.y() - h // 2, w, h)
        for n, x in (("sel", -1), ("selHija", -1), ("hijas", []), ("pista", ""), ("k", self.k), ("radio", self.radio), ("radio2", self.radio2),
                     ("runas", [self._punto(s, s.angulo, self.radio) for s in self.m.sectores])):
            v.setProperty(n, x)
        self.rec.setGeometry(g)
        self.rec.show()
        v.show()
        v.raise_()
        a.c.v.raise_()
        self.abierto = True
        v.setProperty("abierto", True)
        u32.GetAsyncKeyState(ESC)                          # descarta una pulsación anterior
        u32.RegisterHotKey(None, ID_ESC, 0x4000, ESC)      # Esc cierra el aro sin llegar al programa de abajo
        a.sonido("ignicion")
        a.c.deslizar(self.centro - QPoint(a.c.v.width() // 2, a.c.v.height() // 2))

    def cerrar(self):
        if not self.abierto:
            return
        self.abierto = self.sostenido = False
        u32.UnregisterHotKey(None, ID_ESC)
        self.rec.hide()
        self.v.setProperty("abierto", False)
        self.a.c.regresar()

    def _punto(self, o, ang, r, marca=False):
        x = math.radians(ang)
        return {"a": x, "x": r * math.cos(x), "y": r * math.sin(x), "icono": o.icono, "texto": tr(o.rotulo), "marca": marca}

    # ---- apuntar ----
    def tic(self, c):
        if not self.abierto:
            return
        if u32.GetAsyncKeyState(ESC):
            return self.cerrar()
        d = c - (self.origen if self.sostenido else self.centro)
        self.apuntar(math.hypot(d.x(), d.y()), math.degrees(math.atan2(d.y(), d.x())))

    def limite(self, ang):
        """Distancia a la que se abre el sub-arco. Pegado a un borde el ratón no llega tan lejos: se acorta."""
        lim = self.m.umbral * self.radio
        if self.sostenido:
            x, y, g, o = math.cos(math.radians(ang)), math.sin(math.radians(ang)), self.g, self.origen
            b = [((g.right() if x > 0 else g.left()) - o.x()) / x if abs(x) > .01 else 9e9, ((g.bottom() if y > 0 else g.top()) - o.y()) / y if abs(y) > .01 else 9e9]
            lim = max(3 * self.m.muerta, min(lim, .75 * min(b)))
        return lim

    def apuntar(self, dist, ang):
        self.dist, self.ang = dist, ang
        s, h, lim, S = self.sector, -1, self.limite(ang), self.m.sectores
        if dist < self.m.muerta:
            s = -1
            if self.toco or not self.fijo:
                self._sub([])
        else:
            lejos = s >= 0 and abs(dif(ang, S[s].angulo)) > 62
            if self.sub and self.fijo:
                if not lejos and dist > .7 * self.radio:
                    self.toco = True
                elif self.toco and (dist < .5 * self.radio or lejos and dist < lim):
                    self._sub([])
            elif self.sub and dist < .85 * lim:
                self._sub([])
            if not self.sub:
                n = min(range(len(S)), key=lambda i: abs(dif(ang, S[i].angulo)))
                if s < 0 or abs(dif(ang, S[n].angulo)) + 3 < abs(dif(ang, S[s].angulo)):
                    s = n
                if S[s].hijos and dist > lim:
                    self._sub(S[s].hijos, s)
            if self.sub and dist > (lim if not self.fijo else self.radio * 1.22):
                j = min(range(len(self.sub)), key=lambda i: abs(dif(ang, self.angs[i])))
                if abs(dif(ang, self.angs[j])) < self.paso * .8:
                    h = j
        if s != self.sector:
            self.sector = s
            self.v.setProperty("sel", s)
            if s >= 0:
                self.a.sonido(f"runa{s % 8}")
        if h != self.hija:
            self.hija = h
            self.v.setProperty("selHija", h)
            if h >= 0:
                self.a.sonido(f"runa{(h + 2) % 8}")

    def _sub(self, ops, s=None, fijo=False, pista=""):
        """Muestra estas opciones en el sub-arco del sector; lista vacía lo quita."""
        if not ops and not self.sub:
            return
        self.hija = -1
        self.v.setProperty("selHija", -1)
        self.sub, self.fijo, self.toco = ops[:8], fijo and bool(ops), False
        self.visto = time.monotonic()
        self.v.setProperty("pista", tr(pista))
        if ops:
            base = self.m.sectores[self.sector if s is None else s]
            vertical = abs(math.cos(math.radians(base.angulo)))
            self.paso = 17.5 if vertical < .3 else 11.6
            n = len(self.sub)
            orden = 1 if math.cos(math.radians(base.angulo)) > -.01 and base.angulo < 89 else -1      # se leen de arriba abajo o de izquierda a derecha
            self.angs = [base.angulo + orden * self.paso * (i - (n - 1) / 2) for i in range(n)]
            g = contexto.grupo(self.ventana["exe"]) if base.dinamico and self.ventana and not pista else ""
            self.v.setProperty("hijas", [self._punto(o, x, self.radio2, o.id == g) for o, x in zip(self.sub, self.angs)])
        else:
            self.v.setProperty("hijas", [])

    # ---- elegir ----
    def soltar(self):
        """Se levantó el botón que abrió el aro."""
        if self.sostenido and self.dist < self.m.muerta:
            self.sostenido = False                   # volver al centro cancela el gesto; el aro queda a la vista
            return
        self._elegir()

    def _clic(self, derecho=False):
        if derecho:
            return self._sub([]) if self.fijo else self.cerrar()
        if self.dist < self.m.muerta:
            return self.cerrar()
        self._elegir()

    def _elegir(self):
        corto = self.limite(self.ang) < self.m.umbral * self.radio     # solo se acorta mientras dura el gesto
        fue, self.sostenido = self.sostenido, False
        # Pegado a un borde el sub-arco se abre antes: si no hubo tiempo de verlo, no se ejecuta nada suyo.
        ciego = fue and self.sub and time.monotonic() - self.visto < .15 and corto
        if self.hija >= 0 and not ciego:
            return self.activar(self.sub[self.hija])
        if self.sector < 0 or (not fue and self.dist > self.radio2 + 70 * self.k):
            return self.cerrar()
        s = self.m.sectores[self.sector]
        if self.sub and self.dist > self.radio * 1.22:
            return None if fue or self.fijo else self.cerrar()
        if s.accion:
            return self.activar(s)
        if s.dinamico and self.ventana:
            g = contexto.grupo(self.ventana["exe"])
            h = next((x for x in s.hijos if x.id == g), None)
            if h:
                return self.activar(h)
        self._sub(s.hijos, fijo=True)

    def activar(self, o: Opcion):
        r = R.get(o.accion)
        if o.hijos and not o.accion or r and r.lista:
            ops = o.hijos or [Opcion("", t, ICONOS[i], f=f) for t, i, f in r.lista(self.a)]
            if not ops:
                self.cerrar()
                return self.a.panel(o.rotulo, "Todavía no hay nada aquí.", dura=4000)
            return self._sub(ops, fijo=True, pista=o.rotulo)
        self.v.golpea()
        self.a.sonido("martillo")
        f = o.f or (lambda: r.f(self.a, **o.params))
        if r and r.sigue:
            return f()
        self.cerrar()
        QTimer.singleShot(170, f)                     # cuando el aro ya no está en pantalla
