"""Compañero de escritorio. Opciones: --demo recorre poses y skins; --medir mide CPU y cuadros por segundo."""
import ctypes
import json
import math
import os
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "cuerpo")]
os.environ["OPENBLAS_NUM_THREADS"] = "1"      # numpy reservaba 0.5 GB para hilos que aquí no se usan
import psutil
from PySide6.QtCore import QObject, QPoint, QPointF, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QActionGroup, QCursor, QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon
import perfil
import pieza_forja
from idioma import tr
from perfil import PJ
from asistente import Asistente

os.environ.pop("OPENBLAS_NUM_THREADS")      # solo para este programa, no para los que abra

(RAIZ / "tmp").mkdir(exist_ok=True)
ESTADO = RAIZ / "estado.json"
SKINS = pieza_forja.LISTAS
MS = {"activo": 16, "quieto": 33, "duerme": 125}
LADO = {"S": 130, "M": 170, "L": 230}
IZQ, DER = 1, 2
SOSTENIDO_S = .18                       # más corto y sin moverse es un clic
u32 = ctypes.WinDLL("user32")
u32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
u32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
u32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
u32.WindowFromPoint.argtypes = [wintypes.POINT]
u32.WindowFromPoint.restype = wintypes.HWND


class Companero(QObject):
    SKINS = SKINS
    tecla_salir = Signal()

    def __init__(self, app):
        super().__init__()
        self.app = app
        try:
            self.guardado = json.loads(ESTADO.read_text(encoding="utf8"))
        except (OSError, ValueError):
            self.guardado = {}
        self.eng = QQmlApplicationEngine()
        self.eng.warnings.connect(lambda ws: [print(w.toString(), flush=True) for w in ws])
        self.eng.rootContext().setContextProperty("cuerpoUrl", QUrl.fromLocalFile(str(perfil.CARPETA / "Cuerpo.qml")))
        self.eng.load(QUrl.fromLocalFile(str(RAIZ / "qml" / "Principal.qml")))
        if not self.eng.rootObjects():
            raise SystemExit("No se pudo cargar la ventana.")
        self.v = self.eng.rootObjects()[0]
        self.r = self.v.property("robot")
        if self.r is None:
            raise SystemExit(f"No se pudo cargar {perfil.CARPETA / 'Cuerpo.qml'}: el motivo está arriba.")
        self.r.setProperty("skin", pieza_forja.valida(self.guardado.get("skin")))
        self.v.resize(*[LADO.get(self.guardado.get("escala"), LADO["M"])] * 2)
        self.v.setPosition(self._sitio())
        for s in (app.screenAdded, app.screenRemoved, app.primaryScreenChanged):
            s.connect(lambda *_: QTimer.singleShot(900, self._reacomodar))
        self.v.show()
        self.hwnd = int(self.v.winId())
        self.pasa = None
        self.clics_pasan(True)
        self.midiendo = False
        self.agarre = self.gesto = None
        self.movido = self.rueda = False    # rueda: sigue por inercia
        self.meta = self.casa = None        # adónde se desliza y de dónde salió
        self.uso = self.ultimo = time.perf_counter()
        self.vel = (0.0, 0.0)
        self.v.presionado.connect(self.presionar)
        self.v.soltado.connect(self.soltar)
        self.a = Asistente(self)
        self.sueno = self.a.cfg["minutos_sueno"] * 60
        self.v.archivoCerca.connect(self.a.archivo_cerca)
        self.v.archivos.connect(lambda r: self.a.soltar(r.toVariant() if hasattr(r, "toVariant") else r))
        self._bandeja()
        self.reloj = QTimer(self, timerType=Qt.TimerType.PreciseTimer, timeout=self.tic)
        self.reloj.start(MS["activo"])
        self.vitales = QTimer(self, interval=3000, timeout=self.leer_vitales)
        psutil.cpu_percent()
        self.vitales.start()
        self.leer_vitales()

    # ---- ventana ----
    def _sitio(self):
        """Último sitio en el monitor preferido; si no está conectado, el que tuvo en el principal o su esquina."""
        w, h, m = self.v.width(), self.v.height(), self.guardado.get("monitores", {})
        ss = {s.name(): s for s in QGuiApplication.screens()}
        s = ss.get(self.guardado.get("monitor")) or QGuiApplication.primaryScreen()
        g = s.availableGeometry()
        if s.name() in m:                             # proporción del espacio libre: vale aunque cambien resolución o escala
            x, y = m[s.name()]
            return QPoint(int(g.x() + x * (g.width() - w)), int(g.y() + y * (g.height() - h)))
        return QPoint(g.right() - w - 10, g.bottom() - h - 10)

    def _reacomodar(self):
        self.a.aro.cerrar()
        self.agarre = self.meta = self.casa = None
        self.v.setPosition(self._sitio())

    def anotar_sitio(self):
        c = self.v.geometry().center()
        s = QGuiApplication.screenAt(c) or QGuiApplication.primaryScreen()
        g = s.availableGeometry()
        f = lambda a, b: round(max(0.0, min(1.0, a / max(1, b))), 4)
        self.guardar(monitor=s.name(), monitores=self.guardado.get("monitores", {}) | {
            s.name(): [f(self.v.x() - g.x(), g.width() - self.v.width()), f(self.v.y() - g.y(), g.height() - self.v.height())]})

    def escalar(self, t):
        b = self.v.geometry()
        n = LADO[t]
        self.v.setGeometry(b.center().x() - n // 2, b.bottom() - n, n, n)
        self.guardar(escala=t)
        self.v.setPosition(self._acotado(self.v.position()))
        self.anotar_sitio()
        self.v.gesto("rebota")

    def _acotado(self, p):
        g = (QGuiApplication.screenAt(self.v.geometry().center()) or QGuiApplication.primaryScreen()).availableGeometry()
        return QPoint(max(g.left(), min(p.x(), g.right() + 1 - self.v.width())), max(g.top(), min(p.y(), g.bottom() + 1 - self.v.height())))

    def deslizar(self, p):
        """Va a p y recuerda de dónde salió."""
        if self.casa is None:
            self.casa = self.v.position()
        self.meta = p
        self.reloj.start(MS["activo"])

    def regresar(self):
        self.meta = self.casa

    def clics_pasan(self, si):
        if si == self.pasa:
            return
        self.pasa = si
        e = u32.GetWindowLongPtrW(self.hwnd, -20)
        e = e | 0x80000 | 0x08000000                 # LAYERED, NOACTIVATE
        u32.SetWindowLongPtrW(self.hwnd, -20, e | 0x20 if si else e & ~0x20)

    def zona(self, c):
        """Parte del personaje bajo el cursor: «rostro», «torso», «agarre» o vacío."""
        x = (c.x() - self.v.x()) / self.v.width()
        y = (c.y() - self.v.y()) / self.v.height()
        d = perfil.PJ.get("dormido")
        if d and self.r.property("estado") == "duerme" and y < d["hasta"]:
            y -= d["baja"]                       # dormido, la cabeza queda más abajo
        for z in perfil.PJ["zonas"]:             # la primera que contiene el punto
            a, b = abs(x - z["x"]) / z["ancho"] * 2, abs(y - z["y"]) / z["alto"] * 2
            if (a * a + b * b if z.get("forma") == "elipse" else max(a, b)) < 1:
                return z["es"]
        return ""

    def presionar(self, boton):
        c = QCursor.pos()
        zona = self.zona(c)
        self.despertar()
        if self.a.aro.abierto:
            return self.a.aro.cerrar()
        if self.agarre is not None or self.gesto:
            return
        self.rueda = False
        if boton == DER:
            self.a.abrir_aro()
        elif boton != IZQ or zona == "agarre":
            self.agarre, self.inicio, self.movido = c - self.v.position(), c, False
            self.meta = self.casa = None
        else:
            self.gesto = (zona, c, time.perf_counter())

    def soltar(self):
        g, self.gesto = self.gesto, None
        if self.agarre is not None:
            self.agarre = None
            if self.movido:
                self.rueda = True                     # termina en _rodar
        elif g:
            zona, p, t0 = g
            c = QCursor.pos()
            aro, lejos = self.a.aro, (c - p).x() ** 2 + (c - p).y() ** 2 > self.a.aro.menus.actual.muerta ** 2
            if aro.abierto:                           # gesto sostenido
                aro.tic(c)
                if aro.abierto:
                    aro.soltar()
            elif zona == "torso" and aro.menus.actual.toque == "ring":
                self.a.abrir_aro(p if lejos else None)
                if lejos:                             # latigazo más rápido que el reloj
                    aro.tic(c)
                    aro.soltar()
            elif not lejos:
                self.a.clic()

    def _gesto(self, c):
        """Torso sostenido: el aro sale a los 180 ms o en cuanto el gesto deja la zona muerta."""
        zona, p, t0 = self.gesto
        aro = self.a.aro
        if zona == "torso" and aro.menus.actual.toque == "ring" and not aro.abierto:
            d = c - p
            if time.perf_counter() - t0 > SOSTENIDO_S or d.x() ** 2 + d.y() ** 2 > aro.menus.actual.muerta ** 2:
                self.a.abrir_aro(p)

    def _rodar(self, dt):
        """Inercia con rozamiento y rebote en los bordes del monitor."""
        f = .02 ** dt
        vx, vy = (v * f for v in self.vel)
        n = QPointF(self.x + vx * dt, self.y + vy * dt)
        q = self._acotado(n.toPoint())
        if q.x() != n.toPoint().x():
            vx, n = -.45 * vx, QPointF(q.x(), n.y())
        if q.y() != n.toPoint().y():
            vy, n = -.45 * vy, QPointF(n.x(), q.y())
        self.vel, self.x, self.y = (vx, vy), n.x(), n.y()
        self.v.setPosition(n.toPoint())
        self.v.arrastrar(vx, vy)
        if vx * vx + vy * vy < 45 ** 2:
            self.rueda, self.vel = False, (0.0, 0.0)
            self.v.gesto("rebota")
            self.anotar_sitio()

    def _deslizar(self, dt):
        d = self.meta - self.v.position()
        if d.manhattanLength() < 3:
            self.v.setPosition(self.meta)
            if self.meta == self.casa and not self.a.aro.abierto:
                self.casa = None
            self.meta = None
        else:
            k = 1 - 1e-7 ** dt
            paso = lambda a: math.copysign(math.ceil(abs(a) * k), a)
            self.v.setPosition(self.v.position() + QPoint(int(paso(d.x())), int(paso(d.y()))))

    def guardar(self, **k):
        self.guardado.update(k)
        ESTADO.write_text(json.dumps(self.guardado), encoding="utf8")

    def vestir(self, k):
        self.r.setProperty("skin", k)
        self.guardar(skin=k)
        self.a.color()

    def _skins_nuevas(self, avisos):
        """Se guardó o se quitó un archivo de skins: el color ya cambió; aquí van la luz del panel y los errores."""
        if self.r.property("skin") not in SKINS:
            self.vestir(pieza_forja.INICIAL)
        self.a.color()
        if avisos:
            self.a.panel("Skin con errores", "\n".join(avisos))
            for x in avisos:
                self.a.anotar("skin " + x)

    # ---- reloj ----
    def despertar(self):
        self.uso = time.perf_counter()
        if self.r.property("estado") == "duerme":
            self.poner("quieta")
            self.v.gesto("estira")

    def poner(self, estado):
        self.r.setProperty("estado", estado)
        self.reloj.setInterval(MS["activo"])

    @Slot()
    def tic(self):
        ah = time.perf_counter()
        dt, self.ultimo = ah - self.ultimo, ah
        c = QCursor.pos()
        aro, dt = self.a.aro, min(dt, .1)
        if self.gesto:
            self._gesto(c)
        aro.tic(c)
        if self.agarre is not None:
            if (c - self.inicio).manhattanLength() > 5:
                self.movido = True
            if self.movido:
                n = c - self.agarre
                d = n - self.v.position()
                self.vel = tuple(.6 * a + .4 * b / max(dt, .001) for a, b in zip(self.vel, (d.x(), d.y())))
                self.v.setPosition(n)
                self.x, self.y = float(n.x()), float(n.y())
                self.v.arrastrar(*self.vel)
        elif self.rueda:
            self._rodar(dt)
        elif self.meta is not None:
            self._deslizar(dt)
        else:
            self.vel = (0.0, 0.0)
        mueve = self.agarre is not None or self.rueda or self.meta is not None
        if mueve and self.a.pan.isVisible():
            self.a.colocar()
        self.a.asomar(c, mueve)
        if self.agarre is not None or self.gesto:
            cerca = True
        else:
            cerca = bool(self.zona(c)) and not self.midiendo
            self.clics_pasan(not cerca or aro.abierto or self.a.pantalla.dibujando)
        if cerca or aro.abierto:
            self.despertar()
        dx = c.x() - self.v.x() - self.v.width() / 2
        dy = c.y() - self.v.y() - self.v.height() * .3
        lim = lambda a: max(-1.0, min(1.0, a / 700))
        vivo = self.v.paso(dt, lim(dx), lim(dy), cerca)
        e = self.r.property("estado")
        if e == "quieta" and not vivo and ah - self.uso > self.sueno and not (self.a.pan.isVisible() or self.a.pantalla.activa):
            self.r.setProperty("estado", e := "duerme")
        ms = MS["activo"] if vivo or mueve or aro.abierto else MS["duerme"] if e == "duerme" else MS["quieto"]
        if ms != self.reloj.interval():
            self.reloj.setInterval(ms)

    def leer_vitales(self):
        self.r.setProperty("carga", psutil.cpu_percent() / 100)
        b = psutil.sensors_battery()
        self.r.setProperty("bateria", b.percent / 100 if b else 1.0)

    # ---- bandeja ----
    def _bandeja(self):
        self.bandeja = QSystemTrayIcon(QIcon(str(RAIZ / "icono.png")), self)
        m = self.m = QMenu()
        g = QActionGroup(m)
        self.ac_marca = {}
        trajes = m.addMenu(tr("Trajes"))

        def llenar():                             # al abrirlo: las skins pueden haber cambiado
            trajes.clear()
            for k, n in SKINS.items():
                a = trajes.addAction(n, lambda k=k: self.vestir(k))
                a.setCheckable(True)
                a.setChecked(k == self.r.property("skin"))
                g.addAction(a)
            trajes.addSeparator()
            trajes.addAction(tr("Abrir la carpeta"), lambda: os.startfile(pieza_forja.CARPETA))
        trajes.aboutToShow.connect(llenar)
        pieza_forja.FUENTE.vigilar()
        pieza_forja.FUENTE.cambio.connect(self._skins_nuevas)
        for aviso in pieza_forja.AVISOS:
            self.a.anotar("skin " + aviso)
        for n, atr in (("Silenciar voz", "mudo_voz"), ("Silenciar sonidos", "mudo_son"), ("Pausar vigilancia", "pausado")):
            a = m.addAction(tr(n))
            a.setCheckable(True)
            a.setChecked(getattr(self.a, atr))
            a.toggled.connect(lambda si, atr=atr: self._marcar(atr, si))
            self.ac_marca[atr] = a
        m.addAction(tr("Demostración"), self.demo)
        m.addAction(tr("Cerrar") + "\tCtrl + |", self.app.quit)
        self.bandeja.setContextMenu(m)
        self.bandeja.setToolTip(PJ["nombre"])
        self.bandeja.show()

    def oir_tecla(self):
        """Ctrl + | cierra el programa desde cualquier ventana. Hilo aparte: la tecla llega al hilo que la registra."""
        self.tecla_salir.connect(self.app.quit)

        def espera():
            if not u32.RegisterHotKey(None, 1, 0x4002, 0xDC):      # Ctrl, sin repetición; 0xDC es la tecla |
                return self.a.anotar("Ctrl + | la tiene otro programa: no cierra el asistente")
            m = wintypes.MSG()
            while u32.GetMessageW(ctypes.byref(m), None, 0, 0) > 0:
                if m.message == 0x0312:
                    self.tecla_salir.emit()
        threading.Thread(target=espera, daemon=True).start()

    def marcar(self, atr, si):
        self.ac_marca[atr].setChecked(si)

    def _marcar(self, atr, si):
        setattr(self.a, atr, si)
        if atr != "pausado":
            self.guardar(**{atr: si})
        if atr == "mudo_voz":
            self.a.silenciar(si)

    # ---- demostración y medición ----
    def demo(self):
        antes = self.r.property("skin")
        pasos = [("quieta", antes, g) for g in ("saluda", "curioso", "revisa", "guino", "estira")]
        pasos += [(e, antes, "") for e in ("escucha", "piensa", "escanea", "trabaja", "habla", "exito", "error", "absorbe", "duerme")]
        pasos += [("quieta", s, "saluda") for s in SKINS]

        def sig():
            if not pasos:
                self.r.setProperty("skin", antes)
                return self.poner("quieta")
            e, s, g = pasos.pop(0)
            self.uso = time.perf_counter()
            self.r.setProperty("skin", s)
            self.poner(e)
            if g:
                self.v.gesto(g)
            QTimer.singleShot(2600, sig)
        sig()

    def medir(self, seg=11):
        """Mide cada modo con el programa real."""
        self.midiendo = True                      # el cursor encima no lo despierta mientras mide
        p, casos, hilos = psutil.Process(), ["quieta", "habla", "duerme"], psutil.cpu_count()
        cuadros = [0]
        self.v.frameSwapped.connect(lambda: cuadros.__setitem__(0, cuadros[0] + 1), Qt.ConnectionType.DirectConnection)

        def prueba_clics():
            q = QPoint(self.v.x() + self.v.width() // 2, self.v.y() + int(self.v.height() * .3)) * self.v.devicePixelRatio()
            pt = wintypes.POINT(q.x(), q.y())
            for si in (True, False):
                self.clics_pasan(si)
                print("clics pasan" if si else "clics al robot", "| la ventana bajo el punto es el robot:", u32.WindowFromPoint(pt) == self.hwnd, flush=True)

        def sig(i=0):
            if i == len(casos):
                for h in sorted(p.threads(), key=lambda h: -h.user_time - h.system_time)[:4]:
                    print("hilo %d: %.1f s de CPU%s" % (h.id, h.user_time + h.system_time, " (principal)" if h.id == threading.get_native_id() else ""))
                print("memoria %.0f MB" % (p.memory_info().rss / 1e6))
                return self.app.quit()
            self.poner(casos[i])
            self.r.setProperty("sigGesto", 1e12)

            def empieza():
                t0, c0 = time.perf_counter(), sum(p.cpu_times()[:2])
                cuadros[0] = 0

                def fin():
                    s = time.perf_counter() - t0
                    cpu = (sum(p.cpu_times()[:2]) - c0) / s * 100
                    fijo = self.r.property("estado") == casos[i]
                    print(f"{casos[i]}: {cuadros[0] / s:.0f} cuadros/s, CPU {cpu:.1f} % de un núcleo, {cpu / hilos:.2f} % del equipo"
                          + ("" if fijo else " (cambió de estado, no vale)"), flush=True)
                    sig(i + 1)
                QTimer.singleShot(seg * 1000, fin)
            QTimer.singleShot(2500, empieza)
        prueba_clics()
        sig()


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    c = Companero(app)
    if "--demo" in sys.argv:
        QTimer.singleShot(1200, c.demo)
    if "--medir" in sys.argv:
        QTimer.singleShot(3000, c.medir)
    if len(sys.argv) == 1:
        c.oir_tecla()
        QTimer.singleShot(900, c.a.saludar)
        c.a.alt.encender(False)                       # la voz y Whisper se cargan al tocarlo o hablarle
        QTimer.singleShot(3000, lambda: setattr(c.a, "mic_desde", 0.0))      # y abre el micrófono, salvo que el usuario lo dejara cerrado
    app.aboutToQuit.connect(c.a.cerrar)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
