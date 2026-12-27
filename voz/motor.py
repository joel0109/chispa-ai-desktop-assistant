"""Motores de voz. Cada uno recibe texto y entrega trozos de mp3 (el local, PCM); se elige en voz.json.

Para añadir otro: una función generadora (texto, ajustes) -> bytes y su entrada en MOTORES.
Al servicio solo viaja el texto que se va a decir.
"""
import http.client
import json
import threading
import time
import urllib.parse
from contextlib import contextmanager
from pathlib import Path

try:
    from . import clave, servicio
except ImportError:
    import clave
    import servicio
try:
    from idioma import EN
except ImportError:                      # ejecutado suelto, sin el programa
    EN = False

VOZ_EN = "en-US-AndrewNeural"
ARCHIVO = Path(__file__).with_name("voz.json")
API = "api.elevenlabs.io"
OCIOSA_S = 50                            # más vieja que esto, la conexión se descarta
_libres, _llave = [], threading.Lock()   # conexiones abiertas sin uso: ahorran unos 0.3 s por frase


class ErrorVoz(Exception):
    pass


def config() -> dict:
    c = json.loads(ARCHIVO.read_text(encoding="utf8"))
    if EN:                               # las voces de fábrica hablan español; una elegida por la persona se respeta
        c["elevenlabs"]["idioma"] = "en"
        for k in ("edge", "reserva"):
            if c[k].get("voz", "").startswith("es-"):
                c[k]["voz"] = VOZ_EN
    return c


def _edge(texto, a):
    import edge_tts
    for t in edge_tts.Communicate(texto, a["voz"], rate=a["ritmo"], pitch=a["tono"],
                                  connect_timeout=5, receive_timeout=a.get("espera", 5)).stream_sync():
        if t["type"] == "audio":
            yield t["data"]


@contextmanager
def _pedir(ruta, cuerpo=None):
    k = clave.leer()
    if not k:
        raise ErrorVoz("Falta la clave de ElevenLabs.")
    if not clave.FORMA.fullmatch(k):
        raise ErrorVoz("Lo guardado no es una clave de ElevenLabs.")
    datos = None if cuerpo is None else json.dumps(cuerpo).encode("utf8")
    while True:
        c, usada = _toma()
        try:
            c.request("GET" if datos is None else "POST", ruta, datos, {"xi-api-key": k, "Content-Type": "application/json"})
            r = c.getresponse()
            break
        except (OSError, http.client.HTTPException) as e:
            c.close()
            if not usada:                    # una reutilizada pudo caducar: se repite con otra
                raise ErrorVoz(f"Sin conexión con ElevenLabs: {e}") from None
    try:
        if r.status >= 400:
            try:
                d = json.loads(r.read()).get("detail")
                d = d.get("message") if isinstance(d, dict) else d
            except (ValueError, AttributeError):
                d = None
            raise ErrorVoz(f"ElevenLabs respondió {r.status}: {d or r.reason}")
        yield r
    finally:
        if r.isclosed():                     # leída entera: la conexión sirve para la siguiente
            _deja(c)
        else:
            c.close()


def _toma():
    with _llave:
        while _libres:
            c, t = _libres.pop()
            if time.time() - t < OCIOSA_S:
                return c, True
            c.close()
    return http.client.HTTPSConnection(API, timeout=20), False


def _deja(c):
    with _llave:
        _libres.append((c, time.time()))


def calentar():
    """Deja abierta una conexión con el servicio de voz. No envía nada."""
    if config()["motor"] != "elevenlabs":
        return
    with _llave:
        if any(time.time() - t < OCIOSA_S - 15 for _, t in _libres):
            return
    c = http.client.HTTPSConnection(API, timeout=5)
    try:
        c.connect()
    except OSError:
        return
    _deja(c)


def _elevenlabs(texto, a):
    if not a["voz"]:
        raise ErrorVoz("Falta elegir una voz de ElevenLabs.")
    c = {"text": texto, "model_id": a["modelo"], "voice_settings": a["ajustes"]}
    if a.get("idioma") and a["modelo"] != "eleven_multilingual_v2":
        c["language_code"] = a["idioma"]
    ruta = f"/v1/text-to-speech/{urllib.parse.quote(a['voz'])}/stream?output_format={a['formato']}"
    with _pedir(ruta, c) as r:
        while b := r.read(4096):
            yield b


def voces_elevenlabs() -> list[dict]:
    with _pedir("/v2/voices?page_size=100") as r:
        return [{k: v.get(k) for k in ("voice_id", "name", "category", "labels")} for v in json.loads(r.read())["voices"]]


MOTORES = {"edge": _edge, "elevenlabs": _elevenlabs, "local": servicio.decir}


def sintetizar(texto, cfg=None):
    """Trozos de mp3. Si el motor falla antes de sonar, sigue con el de respaldo."""
    cfg = cfg or config()
    m, resp = cfg["motor"], cfg.get("respaldo")       # respaldo: nombre de una sección con su propio «motor»
    empezo = False
    try:
        for b in MOTORES[m](texto, cfg[m]):
            empezo = True
            yield b
    except Exception:
        if empezo or not resp:
            raise
        r = cfg[resp]
        yield from MOTORES[r["motor"]](texto, r)
