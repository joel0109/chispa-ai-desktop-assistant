"""Oído del asistente: graba el micrófono en memoria y transcribe en la PC con faster-whisper small.

Lo inicia asistente.py con el Python de «python_oido» en config, o con el del programa. Recibe órdenes por stdin y responde líneas JSON:
«conversar id» deja el micrófono abierto y entrega cada frase; «sordo 1|0» lo ignora mientras suena la voz, si no hay cancelación de eco;
«despertar» carga Whisper por adelantado; si no, se carga al oír voz y se descarga tras «--sueno segundos» sin uso.
«escuchar id segundos pausa» toma una sola frase; «parar» la da por terminada y «cancelar» cierra el micrófono.
El audio no se guarda; solo pasa, en memoria, al proceso hijo «--modelo», que tiene Whisper. Así el micrófono abierto ocupa 0.04 GB y no 2. Para pruebas, «--simular audio.wav» sustituye al micrófono.
"""
from __future__ import annotations
import ctypes
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from ctypes import wintypes
from pathlib import Path

for d in (Path(sys.prefix) / "Lib/site-packages/nvidia").glob("*/bin"):
    os.environ["PATH"] = f"{d};{os.environ['PATH']}"  # CUDA del propio entorno
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # sin esto numpy reserva 0.5 GB para hilos que aquí no se usan
import numpy as np

HZ = 16000
BLOQUE = HZ // 10
PAUSA_FINAL_S, ESPERA_VOZ_S, MAXIMO_S = 1.3, 7, 40
CUADRO = 512                         # muestras por decisión de voz (32 ms)
ADELANTO_S = .15                     # silencio para empezar a transcribir; si la voz sigue, se descarta
CANDIDATA_S, INACABADA_S = .30, 1.6  # silencio para entregar la frase, y el que se espera si quedó a medias
GANANCIA = 4                         # al restar el ruido la voz queda baja
PARCIAL_S = .9                       # cada cuánto se transcribe lo que va dicho
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import idioma
import perfil
VOCABULARIO = ", ".join(x for x in (perfil.PJ["nombre"], perfil.CFG["vocabulario"]) if x)     # palabras que ayudan a transcribir
wm = ctypes.WinDLL("winmm")
parar = threading.Event()
sordo = threading.Event()
turno = {"id": 0}                    # la última petición; lo grabado para otra se descarta


class WAVEFORMATEX(ctypes.Structure):
    _fields_ = [("tag", wintypes.WORD), ("canales", wintypes.WORD), ("hz", wintypes.DWORD), ("bps", wintypes.DWORD),
                ("alin", wintypes.WORD), ("bits", wintypes.WORD), ("cb", wintypes.WORD)]


class WAVEHDR(ctypes.Structure):
    _fields_ = [("datos", ctypes.c_void_p), ("largo", wintypes.DWORD), ("grabado", wintypes.DWORD),
                ("usuario", ctypes.c_size_t), ("estado", wintypes.DWORD), ("lazos", wintypes.DWORD),
                ("sig", ctypes.c_void_p), ("res", ctypes.c_size_t)]


def decir(**d) -> None:
    print(json.dumps(d, ensure_ascii=False), flush=True)


def bloques():
    """Entrega bloques de 0.1 s del micrófono predeterminado y lo cierra al salir."""
    h, f = wintypes.HANDLE(), WAVEFORMATEX(1, 1, HZ, HZ * 2, 2, 16, 0)
    e = wm.waveInOpen(ctypes.byref(h), wintypes.UINT(0xFFFFFFFF), ctypes.byref(f), 0, 0, 0)
    if e:
        raise RuntimeError(f"no se pudo abrir el micrófono (código {e}). Revise Configuración > Privacidad > Micrófono")
    memoria = [ctypes.create_string_buffer(BLOQUE * 2) for _ in range(8)]
    cab = [WAVEHDR(ctypes.cast(m, ctypes.c_void_p), BLOQUE * 2) for m in memoria]
    t = ctypes.sizeof(WAVEHDR)
    try:
        for c in cab:
            wm.waveInPrepareHeader(h, ctypes.byref(c), t)
            wm.waveInAddBuffer(h, ctypes.byref(c), t)
        wm.waveInStart(h)
        i, ultimo = 0, time.time()
        while True:
            if cab[i].estado & 1:
                yield np.frombuffer(memoria[i].raw, dtype=np.int16).copy()
                cab[i].estado &= ~1
                wm.waveInAddBuffer(h, ctypes.byref(cab[i]), t)
                i, ultimo = (i + 1) % len(cab), time.time()
            elif time.time() - ultimo > 3:
                raise RuntimeError("el micrófono no entrega audio")
            else:
                time.sleep(0.01)
    finally:
        wm.waveInReset(h)
        for c in cab:
            wm.waveInUnprepareHeader(h, ctypes.byref(c), t)
        wm.waveInClose(h)


def nivel(b) -> float:
    return float(np.sqrt(np.mean(b.astype(np.float32) ** 2)))


def grabar(idn, espera, pausa=PAUSA_FINAL_S):
    """Graba hasta que la persona calla. Devuelve None si no habló o si se canceló."""
    partes, ruido, voz, callado = [], [], 0, 0.0
    for n, b in enumerate(bloques()):
        if turno["id"] != idn:
            return None
        v = nivel(b)
        partes.append(b)
        decir(tipo="nivel", id=idn, v=round(min(1.0, v / 2600) ** .6, 2))
        # El umbral sigue al ruido del cuarto: percentil bajo de los últimos 3 s.
        ruido = (ruido + [v])[-30:]
        habla = v > max(2.5 * float(np.percentile(ruido, 20)), 40)
        voz += habla
        if habla and voz == 3:
            decir(tipo="voz", id=idn)
        callado = 0.0 if habla else callado + 0.1
        s = (n + 1) / 10
        if parar.is_set() or s >= MAXIMO_S or (voz >= 3 and callado >= pausa) or (voz < 3 and s >= espera):
            break
    return np.concatenate(partes).astype(np.float32) / 32768 if voz >= 3 else None


def cargar():
    from faster_whisper import WhisperModel
    # Con un ventilador tan fuerte como la voz, el grande entendió el 100 % de las palabras y el pequeño el 82 %.
    for nombre, equipo, tipo in (("large-v3-turbo", "cuda", "int8_float16"), ("small", "cuda", "int8_float16"), ("small", "cpu", "int8")):
        try:
            m = WhisperModel(nombre, device=equipo, compute_type=tipo, local_files_only=True)
            transcribir(m, np.zeros(HZ, dtype=np.float32), vad=False)  # la primera pasada en GPU tarda 2.5 s
            return m, equipo
        except Exception as e:
            error = e
    raise RuntimeError(f"Whisper no cargó: {error}")


def recitado(t) -> bool:
    """Sobre ruido, Whisper repite una palabra o recita el vocabulario que se le dio."""
    p = re.findall(r"\w+", t.lower())
    v = set(re.findall(r"\w+", VOCABULARIO.lower()))
    return len(p) >= 4 and (len(set(p)) <= len(p) / 2.5 or sum(x in v for x in p) / len(p) > .75)


def transcribir(m, audio, vad=True, haz=5) -> str:
    seg, _ = m.transcribe(audio, language=idioma.ID, beam_size=haz, vad_filter=vad, hotwords=VOCABULARIO, temperature=0,
                          condition_on_previous_text=False)
    t = " ".join(s.text.strip() for s in seg if s.no_speech_prob < 0.8 and s.compression_ratio < 2.4 and s.avg_logprob > -1.0).strip()
    if recitado(t):
        return ""
    return re.sub(r"\b(kilo|mega)[ -](?=newton|pascal|gramo)", r"\1", t, flags=re.I)


def servir():
    """Proceso hijo: carga Whisper, avisa y transcribe lo que llega por stdin hasta que se cierre."""
    entra = sys.stdin.buffer
    try:
        m, equipo = cargar()
    except Exception as e:
        return decir(error=str(e))
    # Devuelve a Windows la RAM que solo sirvió para cargar; lo que haga falta vuelve solo.
    ctypes.windll.kernel32.SetProcessWorkingSetSize(wintypes.HANDLE(-1), ctypes.c_size_t(-1), ctypes.c_size_t(-1))
    decir(equipo=equipo)
    while l := entra.readline():
        o = json.loads(l)
        audio = np.frombuffer(entra.read(o["n"]), np.float32)
        try:
            decir(texto=transcribir(m, audio, o["vad"], o["haz"]))
        except Exception as e:
            decir(error=str(e))


class Modelo:
    """Whisper en un proceso aparte: al dormir devuelve toda su memoria, que dentro del mismo proceso no se libera."""
    def __init__(self, sueno):
        self.p, self.equipo, self.uso, self.sueno, self.llave = None, "", 0.0, sueno, threading.Lock()
        threading.Thread(target=self._vigila, daemon=True).start()

    def _cierra(self):
        if self.p:
            self.p.stdin.close()
            try:
                self.p.wait(1)
            except subprocess.TimeoutExpired:
                self.p.kill()
            self.p = None

    def _vigila(self):
        while True:
            time.sleep(min(5, self.sueno / 4))
            if self.p and time.time() - self.uso > self.sueno and self.llave.acquire(blocking=False):
                try:
                    self._cierra()
                    decir(tipo="dormido", id=turno["id"])
                finally:
                    self.llave.release()

    def _despierta(self):
        self.uso = time.time()
        if self.p and self.p.poll() is None:
            return
        decir(tipo="despertando", id=turno["id"])
        self.p = subprocess.Popen([sys.executable, "-X", "utf8", __file__, "--modelo"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        self.equipo = self._lee()["equipo"]
        self.uso = time.time()
        decir(tipo="despierto", id=turno["id"])

    def _lee(self):
        l = self.p.stdout.readline()
        d = json.loads(l) if l else {"error": "se cerró Whisper"}
        if "error" in d:
            self.p.kill()
            self.p = None
            raise RuntimeError(d["error"])
        return d

    def despertar(self):
        with self.llave:
            try:
                self._despierta()
            except Exception:
                pass                     # el aviso sale al transcribir

    def __call__(self, audio, haz=5, vad=False):
        with self.llave:
            self._despierta()
            b = np.asarray(audio, np.float32).tobytes()
            try:
                self.p.stdin.write(json.dumps({"n": len(b), "vad": vad, "haz": haz}).encode() + b"\n" + b)
                self.p.stdin.flush()
            except OSError:
                pass                     # lo dice _lee
            t = self._lee()["texto"]
            self.uso = time.time()
            return t


# Frases que Whisper inventa sobre ruido, y finales que anuncian que falta algo por decir.
INVENTO = re.compile(r"amara\.org|subt[ií]tulos|gracias por ver|suscr[ií]bete|thanks for watching|thank you for watching|subtitles by|don.t forget to subscribe", re.I)
SIGUE = set("y e o u ni que de del la el los las un una unos unas en con sin por para a al pero porque si como cuando donde "
            "entre sobre mi tu su es son hasta desde hacia segun según este eh ehm mmm entonces o sea aunque muy mas más "
            "and or but the of to with for in at by from because if when where that my your is are was so than about into um uh".split())


def inacabada(t) -> bool:
    p = re.findall(r"\w+", t.lower())
    return bool(p) and not t.rstrip().endswith(("?", "!")) and (t.rstrip().endswith((",", "…", "...")) or len(p) > 1 and p[-1] in SIGUE)


class Voz:
    """Probabilidad de voz por cuadro, con el estado de Silero entre cuadros."""
    def __init__(self):
        # Sin importar faster_whisper: a la vez lo importa el hilo que carga el modelo, y los dos se bloquean.
        import onnxruntime
        from importlib.util import find_spec
        o = onnxruntime.SessionOptions()
        o.inter_op_num_threads = o.intra_op_num_threads = 1
        o.log_severity_level = 4
        f = Path(find_spec("faster_whisper").submodule_search_locations[0]) / "assets/silero_vad_v6.onnx"
        self.s = onnxruntime.InferenceSession(str(f), o, providers=["CPUExecutionProvider"])
        self.h = self.c = np.zeros((1, 1, 128), np.float32)
        self.previo = np.zeros(64, np.float32)

    def __call__(self, x) -> float:
        p, self.h, self.c = self.s.run(None, {"input": np.concatenate([self.previo, x])[None], "h": self.h, "c": self.c})
        self.previo = x[-64:]
        return float(np.ravel(p)[0])


def abrir():
    """(micrófono, si trae cancelación de eco)."""
    if "--simular" in sys.argv:
        return simulado(sys.argv[-1]), True
    try:
        import microfono
    except Exception:
        return bloques(), False
    for f in (microfono.crudo, microfono.con_eco_cancelado):
        try:
            g = f()
            next(g)
            return g, True
        except Exception:
            pass
    return bloques(), False


def simulado(ruta):
    """Un wav de 16 kHz a su ritmo real y después silencio."""
    import wave
    with wave.open(ruta) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16)
    t0, n = time.time(), 0
    decir(tipo="reloj", t=t0)
    while True:
        time.sleep(max(0, t0 + (n + CUADRO) / HZ - time.time()))
        b = x[n:n + CUADRO]
        yield np.concatenate([b, np.zeros(CUADRO - len(b), np.int16)])
        n += CUADRO


def micro(idn):
    """(trozo, si trae cancelación de eco) sin fin: vuelve a abrir si cambia el altavoz o el micrófono."""
    fallos, previo = 0, None
    while True:
        fuente, eco = abrir()
        if eco != previo:
            decir(tipo="abierto", id=idn, eco=eco)
            previo = eco
        t = time.time()
        try:
            for b in fuente:
                yield b, eco
        except Exception:
            fallos = fallos + 1 if time.time() - t < 5 else 0
            if fallos > 3:
                raise
            time.sleep(.3)
        finally:
            fuente.close()


def conversar(idn, texto_de):
    """Micrófono abierto hasta que cambie el turno. Cada frase se entrega en cuanto parece completa.

    A los 0.15 s de silencio se empieza a transcribir y a los 0.3 s se entrega; si la frase quedó a medias se espera más. texto_de(audio, haz) transcribe.
    El audio sin el ruido decide cuándo hay voz; se transcribe el original, que Whisper entiende mejor.
    """
    from ruido import Limpia
    voz, obrero, limpio = Voz(), ThreadPoolExecutor(1), Limpia()
    fuente = micro(idn)
    resto, crudo = np.zeros(0, np.float32), np.zeros(0, np.float32)
    antes = deque(maxlen=32)             # 1 s anterior a detectar voz: tras un silencio largo tarda más y se perdía la primera palabra
    audio, con_voz, silencio, hecho, tarea, final, cuenta = [], 0, 0.0, 0, None, None, 0
    paso = CUADRO / HZ

    def limpia():
        nonlocal audio, con_voz, silencio, hecho, tarea, final
        audio, con_voz, silencio, hecho, tarea, final = [], 0, 0.0, 0, None, None
        antes.clear()

    def entrega(t):
        t = "" if INVENTO.search(t) or not re.search(r"\w", t) else t
        decir(tipo="frase" if t else "vacia", id=idn, texto=t, voz=round(con_voz * paso, 1), pausa=round(silencio, 2), dura=round(len(audio) * paso, 1))
        limpia()
    try:
        for b, eco in fuente:
            if turno["id"] != idn:
                return
            if sordo.is_set() and not eco:
                limpia()
                continue
            b = b.astype(np.float32) / 32768
            crudo = np.concatenate([crudo, b])
            resto = np.concatenate([resto, np.clip(limpio(b) * GANANCIA, -1, 1)])
            while len(resto) >= CUADRO:
                p, resto = voz(resto[:CUADRO]), resto[CUADRO:]
                x, crudo = crudo[:CUADRO], crudo[CUADRO:]
                if not audio:
                    antes.append((x, p > .5))
                    if sum(v for _, v in list(antes)[-14:]) >= 6:       # unos 0.2 s de voz
                        audio, con_voz, cuenta = [a for a, _ in antes], 6, 0
                        decir(tipo="voz", id=idn)
                    continue
                audio.append(x)
                cuenta += 1
                if cuenta % 3 == 0:
                    decir(tipo="nivel", id=idn, v=round(min(1.0, nivel(x * 32768) / 2600) ** .6, 2))
                if p > .35:
                    if final:
                        final.cancel()
                    con_voz, silencio, final = con_voz + 1, 0.0, None
                else:
                    silencio += paso
                if tarea and tarea.done():
                    t, tarea = tarea.result(), None
                    if t and not INVENTO.search(t):
                        decir(tipo="parcial", id=idn, texto=t)
                lleno = len(audio) * paso >= MAXIMO_S
                if final:
                    if final.done() and (lleno or silencio >= INACABADA_S or silencio >= CANDIDATA_S and not inacabada(final.result())):
                        entrega(final.result())
                elif silencio >= ADELANTO_S or lleno:
                    if con_voz >= 8:
                        if tarea:
                            tarea.cancel()
                        final, tarea = obrero.submit(texto_de, np.concatenate(audio), 5), None
                    elif silencio >= CANDIDATA_S:
                        entrega("")
                elif not tarea and silencio == 0 and (len(audio) - hecho) * paso >= PARCIAL_S:
                    hecho, tarea = len(audio), obrero.submit(texto_de, np.concatenate(audio), 1)
    finally:
        fuente.close()
        obrero.shutdown(wait=False)


def main():
    pedidos = queue.Queue()
    texto_de = Modelo(float(sys.argv[sys.argv.index("--sueno") + 1]) if "--sueno" in sys.argv else 300)

    def leer():
        for l in sys.stdin:
            o = l.split()
            if o[:1] == ["escuchar"]:
                parar.clear()
                turno["id"] = int(o[1]) if len(o) > 1 else turno["id"] + 1
                pedidos.put((turno["id"], float(o[2]) if len(o) > 2 else ESPERA_VOZ_S, float(o[3]) if len(o) > 3 else PAUSA_FINAL_S))
            elif o == ["parar"]:
                parar.set()
            elif o == ["despertar"]:
                threading.Thread(target=texto_de.despertar, daemon=True).start()
            elif o == ["cancelar"]:
                turno["id"] = -1
            elif o[:1] == ["sordo"]:
                sordo.set() if o[-1] == "1" else sordo.clear()
            elif o[:1] == ["conversar"]:
                turno["id"] = int(o[1])
                pedidos.put((turno["id"], None, None))
        os._exit(0)  # el asistente se cerró
    threading.Thread(target=leer, daemon=True).start()
    while True:
        idn, espera, pausa = pedidos.get()
        if idn != turno["id"]:
            continue
        try:
            if espera is None:
                conversar(idn, texto_de)
                continue
            decir(tipo="oyendo", id=idn)
            audio = grabar(idn, espera, pausa)
            if audio is None:
                decir(tipo="nada", id=idn)
                continue
            decir(tipo="transcribiendo", id=idn)
            t = time.time()
            texto = texto_de(audio, vad=True)
            decir(tipo="dictado" if texto else "nada", id=idn, texto=texto, s=round(time.time() - t, 2), equipo=texto_de.equipo)
        except Exception as e:
            decir(tipo="error", id=idn, texto=str(e))


if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["--modelo"]:
        servir()
    elif sys.argv[1:] == ["--nivel"]:  # comprueba el micrófono 1 s sin transcribir ni guardar
        g = bloques()
        print([round(nivel(next(g))) for _ in range(10)])
        g.close()
    elif sys.argv[1:2] == ["--archivo"]:
        import wave
        t = time.time()
        m, eq = cargar()
        with wave.open(sys.argv[2]) as w:   # mono, 16 kHz
            a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        t1 = time.time()
        x = transcribir(m, a)
        print(eq, "carga", round(t1 - t, 1), "s; audio", round(len(a) / HZ, 1), "s; transcripción", round(time.time() - t1, 2), "s\n" + x[:300])
    else:
        main()
