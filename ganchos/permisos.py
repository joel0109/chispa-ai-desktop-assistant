"""Permisos y preguntas de Claude Code en la figura. Decide solo un clic del usuario sobre el texto completo; nunca la voz ni una regla."""
import base64
import hmac
import json
import secrets
import time
import unicodedata
from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import QObject, QTimer
from PySide6.QtNetwork import QHostAddress, QTcpServer

from acciones.vigia import inactivo
from acciones.frases import bloqueada
from ganchos.puente import MAXIMO, firma
from idioma import EN, tr
from vision.captura import ventana_en_uso

FICHA = Path(__file__).resolve().parent / "ficha"
AUSENTE_S, MIRAR_S, LARGO = 120, .7, 24_000


def visible(t: str) -> str:
    """Los caracteres que no se ven o cambian el orden de lectura se escriben con su código."""
    return "".join(f"⟨U+{ord(c):04X}⟩" if c not in "\n\t" and unicodedata.category(c) in ("Cc", "Cf", "Co", "Cs", "Cn", "Zl", "Zp") else c for c in t.replace("\r\n", "\n"))


def describe(e: dict) -> str:
    """Todos los argumentos, sin recortar."""
    d = e.get("tool_input") or {}
    if set(d) <= {"command", "description", "timeout"} and "command" in d:
        x = str(d["command"]) + (f"\n\nDescripción de Claude: {d['description']}" if d.get("description") else "") + (f"\ntimeout: {d['timeout']}" if "timeout" in d else "")
    else:
        x = "\n".join(f"{k}: {v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, indent=1)}" for k, v in d.items())
    return visible(x) or "(sin argumentos)"


def preguntas(e: dict):
    """[(pregunta, [(rótulo, descripción)])] si todas se contestan con una sola opción; None si hay que ir a Claude."""
    sale = []
    for q in (e.get("tool_input") or {}).get("questions") or []:
        o = [(str(x["label"]), str(x.get("description") or "")) for x in q.get("options") or []]
        if q.get("multiSelect") or not o or any(x.get("preview") for x in q["options"]):
            return None
        sale.append((str(q["question"]), o))
    return sale or None


class Permisos(QObject):
    def __init__(self, a, puerto=None, ficha: Path = FICHA):
        super().__init__()
        cfg = a.cfg["permisos"]
        self.a, self.espera, self.archivo = a, cfg["espera_s"], ficha
        self.cola = OrderedDict()             # id → solicitud viva
        self.actual, self.vistas, self.v = "", {}, None
        self.srv = QTcpServer(self)
        self.srv.setMaxPendingConnections(8)
        self.srv.newConnection.connect(self._llega)
        self.error = ""
        if not self.srv.listen(QHostAddress("127.0.0.1"), cfg["puerto"] if puerto is None else puerto):
            self.error = self.srv.errorString()
            return
        self.ficha = secrets.token_hex(32)    # nueva en cada arranque
        ficha.write_text(self.ficha)
        self.reloj = QTimer(self, interval=500)
        self.reloj.timeout.connect(self._caduca)

    # ---- red ----
    def _llega(self):
        while self.srv.hasPendingConnections():
            s = self.srv.nextPendingConnection()
            s._b = b""
            s.readyRead.connect(lambda s=s: self._lee(s))
            s.disconnected.connect(lambda s=s: self._se_fue(s))
            QTimer.singleShot(3000, s, lambda s=s: None if getattr(s, "_id", "") else s.abort())

    def _lee(self, s):
        if getattr(s, "_id", ""):
            return s.readAll()
        s._b += bytes(s.readAll())
        if len(s._b) > MAXIMO + 100:
            return s.abort()
        if not s._b.endswith(b"\n"):
            return
        try:
            f, _, c = s._b.decode("ascii").strip().partition(" ")
            if not hmac.compare_digest(f, firma(self.ficha, c)):
                return s.abort()
            d = json.loads(base64.b64decode(c))
            n, e, ah = d["n"], d["e"], time.time()
            self.vistas = {k: t for k, t in self.vistas.items() if ah - t < 60}
            if abs(ah - d["t"]) > 15 or n in self.vistas or e.get("hook_event_name") != "PermissionRequest" or not isinstance(e.get("tool_name"), str):
                return s.abort()
        except (ValueError, KeyError, TypeError, AttributeError):
            return s.abort()
        self.vistas[n] = ah
        s._id = secrets.token_hex(8)
        p = {"s": s, "n": n, "e": e, "llego": ah, "q": None, "r": {}}
        if not self._aqui() or len(self.cola) > 5 or e["tool_name"] == "ExitPlanMode":
            return self._contesta(p, {"d": "pasa"})
        if e["tool_name"] == "AskUserQuestion":
            try:
                p["q"] = preguntas(e)
            except (KeyError, TypeError, AttributeError):
                pass
            if not p["q"]:
                return self._contesta(p, {"d": "pasa"})
        elif len(describe(e)) > LARGO:
            return self._contesta(p, {"d": "pasa"})
        self.cola[s._id] = p
        self.reloj.start()
        if not self.actual:
            self._muestra()
        else:
            self._cuenta()

    @staticmethod
    def _aqui() -> bool:
        """El usuario está ante la PC y no mira ya la ventana de Claude. Si no, la solicitud sigue su camino normal, también al teléfono."""
        if bloqueada() or inactivo() > AUSENTE_S:
            return False
        v = ventana_en_uso()
        return not v or v["exe"] != "claude.exe"

    def _contesta(self, p, d):
        c = base64.b64encode(json.dumps(d).encode()).decode()
        p["s"].write(f"{firma(self.ficha, p['n'] + c)} {c}\n".encode())
        p["s"].flush()
        p["s"].disconnectFromHost()

    def _se_fue(self, s):
        """Claude ya no espera: se contestó allí o se canceló."""
        self._quita(getattr(s, "_id", ""))
        s.deleteLater()

    def _quita(self, i):
        if self.cola.pop(i, None) and i == self.actual:
            self.actual = ""
            self._muestra()
        elif self.cola:
            self._cuenta()

    def _caduca(self):
        ah = time.time()
        for i, p in list(self.cola.items()):
            if ah - p["llego"] > self.espera or bloqueada():
                self.resuelve(i, {"d": "pasa"})
        if self.v and self.actual:
            self.v.setProperty("restan", max(0, int(self.espera - (ah - self.cola[self.actual]["llego"]))))
        if not self.cola:
            self.reloj.stop()

    def resuelve(self, i, d):
        """Un solo uso: tras contestar, la solicitud deja de existir."""
        p = self.cola.get(i)
        if p:
            self._contesta(p, d)
            self._quita(i)

    # ---- ventana ----
    def _cuenta(self):
        if self.v:
            self.v.setProperty("cola", len(self.cola) - 1)

    def _muestra(self):
        if not self.cola:
            if self.v:
                self.v.hide()
            return
        a, nueva = self.a, not self.v
        if nueva:
            self.v = a._ventana("Permiso")
            self.v.decide.connect(self._decide)
        self.actual, p = next(iter(self.cola.items()))
        p["visto"] = time.time()
        e, v = p["e"], self.v
        v.setProperty("luz", a.pan.property("luz"))
        v.setProperty("ingles", EN)
        if p["q"]:
            q, o = p["q"][len(p["r"])]
            v.setProperty("titulo", tr("Claude pregunta") + (f" · {len(p['r']) + 1}/{len(p['q'])}" if len(p["q"]) > 1 else ""))
            v.setProperty("cuerpo", visible(q) + "\n\n" + "\n".join(f"{n}. {visible(x)}" + (f": {visible(y)}" if y else "") for n, (x, y) in enumerate(o, 1)))
            v.setProperty("opciones", [visible(x)[:46] for x, _ in o])
        else:
            v.setProperty("titulo", tr("Claude pide permiso") + " · " + visible(e["tool_name"])[:60])
            v.setProperty("cuerpo", describe(e))
            v.setProperty("opciones", [])
        v.setProperty("donde", visible(f"{e.get('cwd') or ''}   ·   {tr('sesión')} {str(e.get('session_id') or '')[:8]}"))
        v.setProperty("restan", int(max(0, self.espera - (time.time() - p["llego"]))))
        v.setProperty("ident", "")
        v.setProperty("ident", self.actual)       # reinicia la espera y la lectura
        self._cuenta()
        self._coloca()
        v.show()
        v.raise_()
        a.c.despertar()
        a.c.v.gesto("curioso")
        a.sonido("escucha")

    def _coloca(self):
        a, v = self.a, self.v
        g, c, k = a.zona(), a.centro(), a.c.v.width() / 300
        x = int(c.x() - 95 * k - v.width() if c.x() > g.center().x() else c.x() + 95 * k)
        v.setPosition(max(g.left() + 4, min(x, g.right() - v.width() - 4)), min(max(g.top() + 6, int(c.y() + 90 * k) - v.height()), g.bottom() - v.height() - 6))

    def _decide(self, i, que):
        """que: -2 en Claude, -1 negar, 0 permitir, n opción n de la pregunta."""
        p = self.cola.get(i)
        if not p or i != self.actual or bloqueada():
            return
        if que == -2:
            return self.resuelve(i, {"d": "pasa"})
        if time.time() - p["visto"] < MIRAR_S or not self.v.property("leido"):
            return
        self.a.sonido("clic")
        if que == -1:
            return self.resuelve(i, {"d": "negar"})
        if p["q"]:
            q, o = p["q"][len(p["r"])]
            if not 1 <= que <= len(o):
                return
            p["r"][q] = o[que - 1][0]
            return self._muestra() if len(p["r"]) < len(p["q"]) else self.resuelve(i, {"d": "permitir", "respuestas": p["r"]})
        if que == 0:
            self.resuelve(i, {"d": "permitir"})

    def cerrar(self):
        for i in list(self.cola):
            self.resuelve(i, {"d": "pasa"})
        self.srv.close()
        if not self.error:
            self.reloj.stop()
            self.archivo.unlink(missing_ok=True)
        if self.v:
            self.v.hide()
