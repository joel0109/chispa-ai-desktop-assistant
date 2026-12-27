"""Dice frases en orden y publica el nivel de la voz para mover boca y reactor."""
import queue
import threading
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QTemporaryDir, QTimer, QUrl, Signal
from PySide6.QtMultimedia import QAudioBufferOutput, QAudioFormat, QAudioOutput, QAudioSink, QMediaDevices, QMediaPlayer

from idioma import tr
from voz import motor, servicio
from voz.texto import para_voz

PACIENCIA_MS = 7000                      # si la voz no llega en este plazo, la respuesta queda solo escrita
RELEVO_S = 2.5                           # espera a la voz principal antes de usar la de respaldo de voz.json
CALMA_S = 600                            # tiempo con la de respaldo, para no alternar voces en una charla
HZ = 24000                               # sonido de la voz local
PAUSA = bytes(int(HZ * .16) * 2)         # respiro entre frases de la voz local


class Flujo:
    """Frase que suena mientras se genera."""
    def __init__(self):
        self.datos, self.fin = bytearray(), False


class Altavoz(QObject):
    nivel = Signal(float)
    empieza = Signal()
    frase = Signal(int)                  # número de la frase que empieza a sonar, desde 1
    termina = Signal()
    fallo = Signal(str)
    lectura = Signal(str)                # en silencio: frase que toca leer; vacía, ninguna
    _listo = Signal(int, bytes)
    _trozo = Signal(int, bytes, int)     # turno, sonido, 0 empieza frase | 1 sigue | 2 acaba

    def __init__(self, padre=None):
        super().__init__(padre)
        self.turno, self.cola, self.pend = 0, [], 0
        self.sale = QAudioOutput(self)
        self.p = QMediaPlayer(self)
        self.p.setAudioOutput(self.sale)
        f = QAudioFormat()
        f.setSampleRate(16000)
        f.setChannelCount(1)
        f.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        self.copia = QAudioBufferOutput(f, self)
        self.copia.audioBufferReceived.connect(self._medir)
        self.p.setAudioBufferOutput(self.copia)
        self.p.mediaStatusChanged.connect(self._estado)
        self._listo.connect(self._llega)
        self._trozo.connect(self._llega_trozo)
        self.sumidero = self.boca = None     # salida directa de la voz local
        self.ritmo = QTimer(self, interval=20, timeout=self._vierte)
        self.mudo, self.leer = False, []     # respuesta que se lee: mismo orden y mismas señales, sin sonido
        self.lector = QTimer(self, singleShot=True, timeout=self._pasa)
        self.local, self.sin_local = False, -1      # la voz local está encendida; turno que se quedó con la de reserva
        # El audio pasa por archivo: con un QBuffer de Python, el lector de Qt necesita el bloqueo de Python que
        # retiene quien cambia de frase, y el programa entero se queda colgado.
        self.sitio, self.num = QTemporaryDir(), 0
        self.buf = None                      # archivo de la frase que suena
        self.sonando = False
        self.abierto = False                 # el texto de la respuesta sigue llegando
        self.va = 0                          # frase que suena
        self.activo = False                  # hay una respuesta en curso, suene ya o no
        self.vivo = True
        self.uso = self.relevo = 0.0
        self.dicho = ""                      # lo entregado para decir en esta respuesta
        self.limite = QTimer(self, singleShot=True, interval=PACIENCIA_MS, timeout=self._rendirse)
        self._obrero()

    def _obrero(self):
        """Hilo de síntesis con su propia cola."""
        self.pedidos, self.fijo = queue.Queue(), threading.Event()
        self.hilo = threading.Thread(target=self._sintetizar, args=(self.pedidos, self.fijo), daemon=True)
        self.hilo.start()

    def decir(self, texto):
        self.abrir()
        self.agregar(para_voz(tr(texto)))
        self.completar()

    def abrir(self, mudo=False):
        """Empieza una respuesta que llegará por partes."""
        self.callar()
        self.mudo = mudo
        self.abierto = self.activo = True
        self.dicho, self.va = "", 0

    def _pasa(self):
        if self.leer:
            f = self.leer.pop(0)
            self.va += 1
            f = getattr(f, "escrita", "") or f
            self.lectura.emit(f)
            self.frase.emit(self.va)
            self.lector.start(max(2200, len(f) * 60))
        elif not self.abierto and self.activo:
            self.activo = self.mudo = False
            self.lectura.emit("")
            self.termina.emit()

    def agregar(self, frases):
        if self.mudo:
            self.leer += frases
            if self.leer and not self.lector.isActive():
                self._pasa()
            return
        for f in frases:
            self.pend += 1
            self.dicho += " " + f
            self.pedidos.put((self.turno, f))
        if self.pend and self.buf is None and not self.limite.isActive():
            self.limite.start()

    def completar(self):
        """No llegarán más frases."""
        self.abierto = False
        if self.mudo:
            return None if self.lector.isActive() else self._pasa()
        if self.buf is None:
            self._siguiente()

    def calentar(self):
        """Deja la voz lista. Con Edge pide una palabra fija si hace más de 2 min que no se usa: la primera petición tarda unos 5 s."""
        m = motor.config()["motor"]
        if m == "local":
            if self.local:                   # si el proceso murió, vuelve
                if not servicio.lista() and time.time() - self.uso > 120:    # mientras carga contesta la de reserva: que no tarde
                    self.uso = time.time()
                    threading.Thread(target=self._pedir, args=("Listo.", 7), daemon=True).start()
                threading.Thread(target=servicio.encender, daemon=True).start()
        elif m != "edge":
            threading.Thread(target=motor.calentar, daemon=True).start()
        elif time.time() - self.uso > 120:
            self.uso = time.time()
            threading.Thread(target=self._pedir, args=("Listo.", 7), daemon=True).start()

    def encender(self, ya=True):
        """Permite la voz local. Con ya=False no se carga hasta que haga falta."""
        self.local = motor.config()["motor"] == "local"
        if ya:
            self.calentar()

    def dormir(self):
        """Libera la memoria de la voz local; «calentar» la despierta."""
        if self.local and servicio.viva():
            threading.Thread(target=servicio.apagar, daemon=True).start()

    def callar(self):
        """Corta y descarta lo que venía. No emite «termina»: eso queda para cuando la respuesta acaba sola."""
        self.turno += 1
        self.limite.stop()
        if self.mudo:
            self.lector.stop()
            self.mudo, self.leer = False, []
            self.lectura.emit("")
        if self.fijo.is_set():                # sigue atascado en un pedido viejo: que termine solo y no retrase al nuevo
            self.pedidos.put((None, None))
            self._obrero()
        self.cola.clear()
        self.pend = 0
        self.abierto = self.activo = self.sonando = False
        if self.buf is not None:
            self.buf = None
            self.p.stop()
            self._cierra_boca()
            self.nivel.emit(0.0)

    def _rendirse(self):
        """El servicio no respondió a tiempo: se sigue sin voz."""
        abierto = self.abierto
        self.callar()
        self.fallo.emit("sin audio a tiempo")
        if not abierto:                      # si el texto sigue llegando, quien pregunta cierra el turno
            self.termina.emit()

    def apagar(self):
        self.vivo = False
        self.callar()
        self.pedidos.put((None, None))
        self.hilo.join(2)
        if self.local:
            servicio.apagar()
        self.p.setSource(QUrl())
        self.sitio.remove()

    def _pedir(self, frase, espera=RELEVO_S) -> bytes:
        """Audio de una frase con la voz principal; si tarda o falla, con la de respaldo."""
        c = motor.config()
        r = c.get(c.get("respaldo") or "")
        if not r:
            return b"".join(motor.sintetizar(frase, c))
        if time.time() > self.relevo:
            sale = queue.Queue()

            def principal():
                try:
                    sale.put(b"".join(motor.sintetizar(frase, {**c, "respaldo": None})))
                except Exception:
                    sale.put(b"")
            threading.Thread(target=principal, daemon=True).start()
            try:
                a = sale.get(timeout=espera)
                if a:
                    return a
            except queue.Empty:
                pass
            self.relevo = time.time() + CALMA_S
        return b"".join(motor.sintetizar(frase, {"motor": r["motor"], r["motor"]: r}))

    def _en_directo(self, turno, f):
        """Dice la frase con la voz local según se genera. Falso: que la diga la de reserva, y el resto de la respuesta también."""
        c = motor.config()
        if c["motor"] != "local" or turno is None or turno == self.sin_local:
            return False
        if not servicio.lista():
            self.sin_local = turno
            return False
        sale, alto = queue.Queue(), threading.Event()

        def genera():
            g = motor.sintetizar(f, {**c, "respaldo": None})
            try:
                for b in g:
                    sale.put(b)
                    if alto.is_set():
                        break
            except Exception:
                pass
            finally:
                g.close()
                sale.put(None)
        threading.Thread(target=genera, daemon=True).start()
        n = 0
        while self.vivo and turno == self.turno:
            try:
                b = sale.get(timeout=.05 if n else RELEVO_S)
            except queue.Empty:
                if n:
                    continue
                b = None
            if b is None:
                if not n:
                    alto.set()
                    self.sin_local = turno
                    return False
                self._trozo.emit(turno, b"", 2)
                return True
            self._trozo.emit(turno, bytes(b), 1 if n else 0)
            n += 1
        alto.set()
        return True

    def _sintetizar(self, pedidos, fijo):
        while True:
            turno, f = pedidos.get()
            if not self.vivo or f is None:
                return
            if turno is not None and turno != self.turno:
                continue
            if turno is not None:
                fijo.set()
            try:
                if self._en_directo(turno, f):
                    continue
                a = self._pedir(f)
                self.uso = time.time()
                if turno is not None and self.vivo:
                    self._listo.emit(turno, a)
            except Exception as e:
                if not self.vivo:
                    return
                self.fallo.emit(str(e)[:200])
                if turno is not None:
                    self._listo.emit(turno, b"")
            finally:
                fijo.clear()

    def _llega(self, turno, mp3):
        if turno != self.turno:
            return
        self.pend -= 1
        if mp3:
            self.cola.append(mp3)
        if self.buf is None:
            self._siguiente()

    def _llega_trozo(self, turno, b, parte):
        if turno != self.turno:
            return
        if parte == 0:
            self.pend -= 1
            self.llegando = Flujo()
            self.cola.append(self.llegando)
        self.llegando.datos += PAUSA if parte == 2 else b
        self.llegando.fin = parte == 2
        if self.buf is None:
            self._siguiente()

    def _abre_boca(self):
        if self.sumidero is None:
            f = QAudioFormat()
            f.setSampleRate(HZ)
            f.setChannelCount(1)
            f.setSampleFormat(QAudioFormat.SampleFormat.Int16)
            self.sumidero = QAudioSink(QMediaDevices.defaultAudioOutput(), f, self)
            self.sumidero.setBufferSize(HZ * 2 // 5)         # 0.2 s
            self.sumidero.setVolume(self.sale.volume())
            self.boca = self.sumidero.start()
        self.ritmo.start()

    def _cierra_boca(self):
        self.ritmo.stop()
        if self.sumidero is not None:
            self.sumidero.reset()
            self.sumidero.deleteLater()
            self.sumidero = self.boca = None

    def _vierte(self):
        """Pasa sonido al altavoz desde el hilo principal, sin que Qt llame a Python desde el suyo."""
        x = self.buf
        if not isinstance(x, Flujo) or self.boca is None:
            return self.ritmo.stop()
        n = min(self.sumidero.bytesFree(), len(x.datos)) & ~1
        if n:
            n = max(0, self.boca.write(bytes(x.datos[:n])))
            a = np.frombuffer(bytes(x.datos[:n]), dtype=np.int16).astype(np.float32)
            del x.datos[:n]
            if len(a):
                self.nivel.emit(min(1.0, (float(np.sqrt(np.mean(a * a))) / 9000) ** .8))
        if x.fin and not x.datos and (self.cola or self.sumidero.bytesFree() >= self.sumidero.bufferSize() - 200):
            self._siguiente()

    def _siguiente(self):
        self.limite.stop()
        if self.cola:
            x = self.cola.pop(0)
            if isinstance(x, Flujo):
                self.buf = x
                self._abre_boca()
            else:
                self._cierra_boca()
                self._archivo(x)
            if not self.sonando:
                self.sonando = True
                self.empieza.emit()
            self.va += 1
            self.frase.emit(self.va)
        else:
            self.buf = None
            self._cierra_boca()
            if self.pend:
                self.limite.start()
            if not self.pend and not self.abierto and self.activo:
                self.sonando = self.activo = False
                self.nivel.emit(0.0)
                self.termina.emit()

    def _archivo(self, mp3):
        self.num += 1
        self.buf = Path(self.sitio.filePath(f"{self.num}.mp3"))
        self.buf.write_bytes(mp3)
        self.p.setSource(QUrl.fromLocalFile(str(self.buf)))
        self.p.play()
        for v in self.buf.parent.glob("*.mp3"):   # las ya dichas; si Qt aún tiene una abierta, cae a la siguiente
            if v != self.buf:
                try:
                    v.unlink()
                except OSError:
                    pass

    def _estado(self, e):
        if e in (QMediaPlayer.MediaStatus.EndOfMedia, QMediaPlayer.MediaStatus.InvalidMedia) and self.sonando:
            self._siguiente()

    def _medir(self, b):
        d = b.constData() if b.isValid() else None
        if d is not None and len(d) and self.sonando:
            a = np.frombuffer(bytes(d), dtype=np.int16).astype(np.float32)
            self.nivel.emit(min(1.0, (float(np.sqrt(np.mean(a * a))) / 9000) ** .8))
