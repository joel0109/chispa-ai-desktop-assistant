"""Lee `menus.json`, lo comprueba campo por campo y lo recarga al guardarlo. Si algo falla conserva el último menú válido."""
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal

from acciones import secretos
from acciones.registro import ICONOS, R
from idioma import tr


class ErrorMenu(ValueError):
    pass


@dataclass
class Opcion:
    id: str
    rotulo: str
    icono: str                             # carácter de Segoe Fluent Icons
    accion: str = ""
    params: dict = field(default_factory=dict)
    hijos: list = field(default_factory=list)
    angulo: float = 0.0
    dinamico: bool = False
    f: object = None                       # solo en listas que arma el programa, nunca desde el archivo


def _campos(d, donde, exige, admite):
    if not isinstance(d, dict):
        raise ErrorMenu(f"{donde}: debe ser un objeto {{…}}")
    for k in d:
        if k not in exige and k not in admite:
            raise ErrorMenu(f"{donde}.{k}: campo desconocido. Se admiten: {', '.join((*exige, *admite))}")
    for k in exige:
        if k not in d:
            raise ErrorMenu(f"{donde}.{k}: falta")


def _texto(d, k, donde, maximo=40):
    v = d[k]
    if not isinstance(v, str) or not v.strip() or len(v) > maximo:
        raise ErrorMenu(f"{donde}.{k}: debe ser un texto de 1 a {maximo} caracteres")
    return v


def _num(d, k, donde, a, b, defecto=None):
    v = d.get(k, defecto)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not a <= v <= b:
        raise ErrorMenu(f"{donde}.{k}: debe ser un número entre {a} y {b}")
    return float(v)


def _icono(d, donde, defecto=None):
    if "icon" not in d and defecto:
        return ICONOS[defecto]
    n = d["icon"]
    if not isinstance(n, str) or n not in ICONOS:
        raise ErrorMenu(f"{donde}.icon: no conozco el icono «{n}». Hay: {', '.join(sorted(ICONOS))}")
    return ICONOS[n]


def _lista(d, k, donde, a, b):
    v = d.get(k, [])
    if not isinstance(v, list) or not a <= len(v) <= b:
        raise ErrorMenu(f"{donde}.{k}: debe ser una lista de {a} a {b} elementos")
    return v


def _accion(x, donde, estaciones):
    if isinstance(x, str):
        x = {"action": x}
    _campos(x, donde, ("action",), ("label", "icon", "params"))
    idn, p = x["action"], x.get("params", {})
    if not isinstance(idn, str) or idn not in R:
        raise ErrorMenu(f"{donde}: no existe la función «{idn}». Hay: {', '.join(sorted(R))}")
    r = R[idn]
    if not isinstance(p, dict):
        raise ErrorMenu(f"{donde}.params: debe ser un objeto {{…}}")
    for k, v in p.items():
        if k not in r.params:
            raise ErrorMenu(f"{donde}.params.{k}: «{idn}» no tiene ese parámetro")
        e = r.params[k](v)
        if e:
            raise ErrorMenu(f"{donde}.params.{k}: {e}")
    for k in {"station": ("id",), "volume": ("step",), "scale": ("size",)}.get(idn, ()):
        if k not in p:
            raise ErrorMenu(f"{donde}.params.{k}: falta")
    if idn == "station" and p["id"] not in estaciones:
        raise ErrorMenu(f"{donde}.params.id: no hay una estación «{p['id']}» en stations")
    return Opcion(idn, _texto(x, "label", donde) if "label" in x else r.rotulo, _icono(x, donde, r.icono), idn, p)


def _zona(z, donde):
    ok = isinstance(z, list) and len(z) == 4 and all(isinstance(n, (int, float)) and not isinstance(n, bool) and 0 <= n <= 1 for n in z)
    if not ok or min(z[2], z[3]) < .15 or z[0] + z[2] > 1.001 or z[1] + z[3] > 1.001:
        raise ErrorMenu(f"{donde}: cuatro fracciones [x, y, ancho, alto] entre 0 y 1 que quepan en la pantalla; ancho y alto de 0.15 como mínimo")


def _estaciones(d):
    e = d.get("stations", {})
    if not isinstance(e, dict):
        raise ErrorMenu("stations: debe ser un objeto {…}")
    for k, s in e.items():
        q = f"stations.{k}"
        _campos(s, q, (), ("programs", "folders", "webs", "pomodoro"))
        for i, p in enumerate(_lista(s, "programs", q, 0, 6)):
            _campos(p, f"{q}.programs[{i}]", ("app",), ("zone",))
            _texto(p, "app", f"{q}.programs[{i}]")
            if "zone" in p:
                _zona(p["zone"], f"{q}.programs[{i}].zone")
        for c in ("folders", "webs"):
            for i, t in enumerate(_lista(s, c, q, 0, 6)):
                if not isinstance(t, str) or not t.strip() or len(t) > 300:
                    raise ErrorMenu(f"{q}.{c}[{i}]: debe ser un texto")
                if c == "webs" and not t.startswith("https://"):
                    raise ErrorMenu(f"{q}.webs[{i}]: debe empezar por https://")
        if "pomodoro" in s:
            _num(s, "pomodoro", q, 1, 180)
    return e


@dataclass
class Menu:
    sectores: list
    muerta: float
    umbral: float
    toque: str
    estaciones: dict
    fragmentos: list


def _sin_repetir(pares):
    d = dict(pares)
    if len(d) != len(pares):
        raise ErrorMenu("hay una clave repetida dentro de un mismo objeto")
    return d


def _sector(s, q, est):
    _campos(s, q, ("id", "angle_deg", "label", "icon"), ("dynamic_by_active_app", "action", "params", "children"))
    o = Opcion(_texto(s, "id", q), _texto(s, "label", q), _icono(s, q), angulo=_num(s, "angle_deg", q, -180, 180), dinamico=s.get("dynamic_by_active_app", False))
    if not isinstance(o.dinamico, bool):
        raise ErrorMenu(f"{q}.dynamic_by_active_app: debe ser true o false")
    if "action" in s:
        a = _accion({k: s[k] for k in ("action", "params") if k in s}, q, est)
        o.accion, o.params = a.accion, a.params
    elif "params" in s:
        raise ErrorMenu(f"{q}.params: sobra si no hay action")
    for j, h in enumerate(_lista(s, "children", q, 0, 8)):
        w = f"{q}.children[{j}]"
        _campos(h, w, ("id", "label", "actions"), ("icon",))
        acc = [_accion(x, f"{w}.actions[{n}]", est) for n, x in enumerate(_lista(h, "actions", w, 1, 8))]
        c = Opcion(_texto(h, "id", w), _texto(h, "label", w), _icono(h, w) if "icon" in h else acc[0].icono)
        if len(acc) == 1:
            c.accion, c.params = acc[0].accion, acc[0].params
        else:
            c.hijos = acc
        o.hijos.append(c)
    if len({h.id for h in o.hijos}) != len(o.hijos):
        raise ErrorMenu(f"{q}.children: hay un id repetido")
    if not o.accion and not o.hijos:
        raise ErrorMenu(f"{q}: necesita action o children")
    return o


def interpretar(t: str) -> Menu:
    """Texto de menus.json a menú; lanza ErrorMenu con la ruta del campo que falla."""
    try:
        d = json.loads(t, object_pairs_hook=_sin_repetir)
    except json.JSONDecodeError as e:
        raise ErrorMenu(f"línea {e.lineno}, columna {e.colno}: JSON mal escrito ({e.msg})") from None
    _campos(d, "menus.json", ("version", "sectors"), ("deadzone_px", "subarc_threshold_ratio", "body_click", "stations", "snippets"))
    if d["version"] != 1:
        raise ErrorMenu("version: solo conozco la 1")
    if d.get("body_click", "ring") not in ("ring", "talk"):
        raise ErrorMenu("body_click: debe ser ring (el torso abre el aro) o talk (el torso habla y el clic derecho abre el aro)")
    est, frag = _estaciones(d), []
    for i, s in enumerate(_lista(d, "snippets", "menus.json", 0, 8)):
        q = f"snippets[{i}]"
        _campos(s, q, ("label", "text"), ())
        if secretos.tiene(_texto(s, "text", q, 2000)):
            raise ErrorMenu(f"{q}.text: parece una credencial; aquí no se guardan")
        frag.append((tr(_texto(s, "label", q)), tr(s["text"])))
    sec = [_sector(s, f"sectors[{i}]", est) for i, s in enumerate(_lista(d, "sectors", "menus.json", 2, 8))]
    if len({s.id for s in sec}) != len(sec):
        raise ErrorMenu("sectors: hay un id repetido")
    for i, a in enumerate(sec):
        for b in sec[i + 1:]:
            if abs((a.angulo - b.angulo + 180) % 360 - 180) < 40:
                raise ErrorMenu(f"sectors: «{a.id}» y «{b.id}» quedan a menos de 40 grados")
    return Menu(sec, _num(d, "deadzone_px", "menus.json", 12, 80, 28), _num(d, "subarc_threshold_ratio", "menus.json", 1.15, 1.7, 1.35), d.get("body_click", "ring"), est, frag)


MINIMO = json.dumps({"version": 1, "sectors": [
    {"id": "voice", "angle_deg": -90, "label": "VOZ", "icon": "voice", "action": "listen"},
    {"id": "workshop", "angle_deg": -135, "label": "EDITAR MENÚ", "icon": "settings", "action": "edit_menu"}]})


class Menus(QObject):
    cambio = Signal()
    fallo = Signal(str)

    def __init__(self, ruta: Path, padre=None):
        super().__init__(padre)
        self.ruta, self.error = ruta, ""
        self.visto = self._marca()
        try:
            self.actual = interpretar(ruta.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, ErrorMenu) as e:
            self.error, self.actual = str(e), interpretar(MINIMO)      # sin menú anterior: lo justo para corregirlo
        self.espera = QTimer(self, singleShot=True, interval=250, timeout=self.recargar)
        self.ojo = QFileSystemWatcher([str(ruta.parent), str(ruta)], self)
        self.ojo.fileChanged.connect(lambda _: self.espera.start())
        self.ojo.directoryChanged.connect(lambda _: self._marca() != self.visto and self.espera.start())

    def _marca(self):
        try:
            s = self.ruta.stat()
            return s.st_mtime_ns, s.st_size
        except OSError:
            return None

    def recargar(self):
        """Varios editores guardan creando otro archivo: se vuelve a vigilar el nuevo."""
        m = self._marca()
        if m is None:
            return
        if self.ruta.name not in {Path(f).name for f in self.ojo.files()}:
            self.ojo.addPath(str(self.ruta))
        if m == self.visto:
            return
        self.visto = m
        try:
            self.actual, self.error = interpretar(self.ruta.read_text(encoding="utf-8-sig")), ""
        except (OSError, UnicodeError, ErrorMenu) as e:
            self.error = str(e)
            return self.fallo.emit(self.error)
        self.cambio.emit()
