"""Cliente de la voz local (voz/local.py): la enciende, le pide frases y entrega el sonido según se genera."""
import base64
import itertools
import json
import queue
import subprocess
import threading
import time
from pathlib import Path

AQUI = Path(__file__).parent
_p, _lista, _llave = None, False, threading.Lock()
_num, _esperan, _t0 = itertools.count(1), {}, 0.0


class PCM(bytes):
    """Trozo de sonido sin comprimir, 24 kHz, 16 bits, un canal."""


def lista():
    return _lista


def encender(repite=True):
    """Lanza el proceso si no está. Tarda de 15 a 30 s en estar listo; mientras, habla la voz de reserva.

    Si se cierra antes de estar listo, lo relanza una vez."""
    global _p, _t0
    with _llave:
        if _p and _p.poll() is None or time.time() - _t0 < 60:       # no más de un intento por minuto
            return
        _t0 = time.time()
        with (AQUI.parent / "tmp" / "voz_local.log").open("w", encoding="utf8") as reg:
            _p = subprocess.Popen([str(AQUI.parent / "venv_voz" / "Scripts" / "python.exe"), "-X", "utf8", str(AQUI / "local.py")],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=reg, encoding="utf8", bufsize=1,
                                  creationflags=subprocess.CREATE_NO_WINDOW)
        threading.Thread(target=_lee, args=(_p, repite), daemon=True).start()


def _lee(p, repite=False):
    global _lista, _t0
    cargo = False
    for l in p.stdout:
        d = json.loads(l)
        if d.get("lista"):
            _lista, cargo = p is _p, True
        elif q := _esperan.get(d["id"]):
            q.put(d)
    with _llave:
        if _p not in (p, None):              # se durmió y ya hay otro proceso atendiendo
            return
        fallo = p is _p and not cargo
        _lista = False
        if fallo:
            _t0 = 0.0
    for q in list(_esperan.values()):
        q.put({"error": "se cerró la voz local"})
    if fallo:
        reg = AQUI.parent / "tmp" / "voz_local.log"
        with (AQUI.parent / "tmp" / "voz_fallos.log").open("a", encoding="utf8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} código {p.wait()}, repite: {repite}\n{reg.read_text(encoding='utf8', errors='replace')[-1500:]}\n")
        if repite:
            encender(False)


def _manda(d):
    with _llave:
        if not _p:
            raise OSError("la voz local está dormida")
        _p.stdin.write(json.dumps(d) + "\n")


def decir(texto, a=None):
    if not _lista:
        raise RuntimeError("la voz local aún no está lista")
    n, q, acabo = next(_num), queue.Queue(), False
    _esperan[n] = q
    try:
        _manda({"id": n, "t": texto})
        while True:
            d = q.get(timeout=10)
            if "b" in d:
                yield PCM(base64.b64decode(d["b"]))
                continue
            acabo = True
            if "error" in d:
                raise RuntimeError(d["error"])
            return
    finally:
        _esperan.pop(n, None)
        if not acabo and _lista:
            try:
                _manda({"para": n})
            except OSError:
                pass


def viva():
    return bool(_p and _p.poll() is None)


def apagar():
    """Cierra el proceso y libera su memoria. Puede volver a encenderse enseguida."""
    global _p, _lista, _t0
    with _llave:
        p, _p, _lista, _t0 = _p, None, False, 0.0
    if p and p.poll() is None:
        try:
            p.stdin.close()                  # sale solo; si está atascado, se corta
            p.wait(1.5)
        except (OSError, subprocess.TimeoutExpired):
            p.kill()
