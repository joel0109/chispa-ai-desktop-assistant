"""Tipos QML del cuerpo: «PiezaForja» (geometría con color por vértice) y «Catalogo» (skins).

Cada skin es un archivo personajes/<personaje>/skins/<clave>.json. Se leen al arrancar y otra vez al guardarlos.
"""
import json
import re
import struct
import unicodedata
from pathlib import Path

import numpy as np
from PySide6.QtCore import Property, QByteArray, QFileSystemWatcher, QObject, QTimer, Signal
from PySide6.QtGui import QVector3D
from PySide6.QtQml import QmlElement, QmlSingleton
from PySide6.QtQuick3D import QQuick3DGeometry

import perfil

QML_IMPORT_NAME = "Forja"
QML_IMPORT_MAJOR_VERSION = 1
AQUI = perfil.CARPETA
CARPETA = AQUI / "skins"
INICIAL = perfil.PJ.get("skin", "clasica")
_f = AQUI / "materiales.json"            # opcional: sin él, las skins solo cambian la luz, la brasa y la cara
_m = json.loads(_f.read_text(encoding="utf8")) if _f.exists() else {}
MATERIALES, PIEZAS = _m.get("materiales", {}), _m.get("piezas", {})
SKINS, LISTAS = {}, {}                    # se rellenan sin cambiar de objeto: otros módulos los tienen importados


# ---- lectura de las skins ----
def _rgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)], "f4")


def _hex(v):
    return "#" + "".join(f"{round(255 * min(1, max(0, float(x)))):02x}" for x in v)


def _color(v, campo):
    if not (isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v)):
        raise ValueError(f"«{campo}» debe ser un color como #ff7a1a, no {v!r}")
    return v.lower()


def _sin_tildes(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn").strip()


def _cara(d, colores):
    """Colores de la cara que pinta el sombreador. Sin cambios en la skin son los de la clásica."""
    pelo = _rgb(colores["pelaje"]) if "pelaje" in colores else None
    c = {"zona": "#ecdabb", "hocico": "#fff6de", "iris": ["#6e1b06", "#ed7517", "#ffb030", "#541a0a"]}
    if pelo is not None:
        c["zona"] = _hex(pelo * .95)
        c["hocico"] = _hex(pelo + (1 - pelo) * .55)
    if "hocico" in d:
        c["hocico"] = _color(d["hocico"], "hocico")
    if "ojos" in d:
        o = _rgb(_color(d["ojos"], "ojos"))
        c["iris"] = [_hex(o * .42), _hex(o), _hex(o + (1 - o) * .4), _hex(o * .32)]
    return c


def leer(f: Path) -> dict:
    """Una skin comprobada. Lo que no se indica queda como en la clásica; lo que está mal, ValueError con el campo."""
    d = json.loads(f.read_text(encoding="utf-8-sig"))
    if not isinstance(d, dict):
        raise ValueError("el archivo debe ser un objeto { … }")
    s = {"nombre": str(d.get("nombre") or f.stem)[:40], "autor": str(d.get("autor") or "")[:60], "emblema": bool(d.get("emblema", True)), "luz": _color(d.get("luz", "#ffb347"), "luz")}
    for k, base in (("aro", ["#ff9e2c", "#ff4d00"]), ("brasa", ["#b8260a", "#ff7a1a", "#ffe27a"])):
        v = d.get(k, base)
        if not isinstance(v, list) or len(v) != len(base):
            raise ValueError(f"«{k}» lleva {len(base)} colores")
        s[k] = [_color(x, k) for x in v]
    c = d.get("colores") or {}
    if not isinstance(c, dict) or set(c) - set(MATERIALES):
        raise ValueError("«colores» admite " + ", ".join(MATERIALES))
    s["colores"] = {k: _color(v, k) for k, v in c.items()}
    s["cara"] = _cara(d, s["colores"])
    dichos = d.get("dichos") or [s["nombre"]]
    if not isinstance(dichos, list):
        raise ValueError("«dichos» es una lista de textos")
    s["dichos"] = [x for x in (_sin_tildes(str(x)) for x in dichos) if x]
    return s


def cargar() -> list[str]:
    """Relee la carpeta. Una skin con errores conserva su versión anterior; devuelve los avisos."""
    nuevas, mal = {}, []
    for f in sorted(CARPETA.glob("*.json"), key=lambda f: (f.stem != INICIAL, f.stem.lower())):
        if f.stem.startswith("_"):
            continue
        try:
            nuevas[f.stem] = leer(f)
        except (ValueError, OSError) as e:
            mal.append(f"{f.name}: {e}")
            if f.stem in SKINS:
                nuevas[f.stem] = SKINS[f.stem]
    if INICIAL not in nuevas:             # sin clasica.json, los valores por defecto
        nuevas = {INICIAL: SKINS.get(INICIAL) or {"nombre": "Clásica", "autor": "", "emblema": True, "luz": "#ffb347", "aro": ["#ff9e2c", "#ff4d00"], "brasa": ["#b8260a", "#ff7a1a", "#ffe27a"],
                                                  "colores": {}, "cara": _cara({}, {}), "dichos": ["clasica"]}, **nuevas}
    SKINS.clear()
    SKINS.update(nuevas)
    LISTAS.clear()
    LISTAS.update((k, s["nombre"]) for k, s in SKINS.items())
    return mal


def valida(k):
    """La skin pedida, si existe; si no, la inicial."""
    return k if k in SKINS else INICIAL


def luz(k):
    return SKINS[valida(k)]["luz"]


def reconoce(texto):
    """Clave de la skin nombrada en un texto ya sin tildes y en minúsculas; gana el nombre más largo."""
    l = [(len(p), k) for k, s in SKINS.items() for p in s["dichos"] if re.search(rf"\b{re.escape(p)}\b", texto)]
    return max(l)[1] if l else None


# ---- color ----
LUM = np.array([.299, .587, .114], "f4")


def pintada(n: str, k: str) -> bytes:
    """El archivo de la pieza con los colores de la skin.

    El modelo trae el color en cada vértice, mezclado a partir de unos pocos tonos por pieza (materiales.json). Cada vértice se
    reparte entre los tonos más parecidos, se cambia el material de cada uno y se conserva su claridad, y con ella el sombreado pintado.
    """
    propia = CARPETA / k / f"{n}.bin"      # pieza con otra forma, aportada por la skin
    if propia.is_file():
        return propia.read_bytes()
    b = (AQUI / "piezas" / f"{n}.bin").read_bytes()
    s = SKINS[valida(k)]
    cambia = dict(s["colores"])
    if s["brasa"][1] != "#ff7a1a":
        cambia["brasa"] = s["brasa"][1]
    if set(cambia) & set(PIEZAS.get(n, ())):
        nv = struct.unpack_from("<I", b)[0]
        v = np.frombuffer(b, "<f4", nv * 12, 32).reshape(-1, 12).copy()
        c = v[:, 8:11]
        tonos, nuevos = [], []
        for m, l in PIEZAS[n].items():
            base = _rgb(MATERIALES[m]["base"] if m in MATERIALES else "#ff7a1a")
            for t in map(_rgb, l):
                tonos.append(t)
                nuevos.append(_rgb(cambia[m]) * (t @ LUM) / (base @ LUM) if m in cambia else t)
        tonos, nuevos = np.array(tonos), np.array(nuevos, "f4")
        w = np.stack([1 / (((c - t) ** 2).sum(1) + 4e-4) ** 2 for t in tonos], 1)
        w /= w.sum(1, keepdims=True)
        v[:, 8:11] = np.clip(w @ nuevos * ((c @ LUM) / (w @ (tonos @ LUM)))[:, None], 0, 1)
        b = b[:32] + v.tobytes() + b[32 + nv * 48:]
    return b


# ---- recarga ----
class Fuente(QObject):
    """Vigila la carpeta de skins: al guardar un archivo se ve el cambio sin reiniciar."""
    cambio = Signal(list)

    def __init__(self):
        super().__init__()
        self.ojo = None

    def vigilar(self):
        self.ojo = QFileSystemWatcher(self)
        self.espera = QTimer(self, singleShot=True, interval=350, timeout=self.releer)
        self.ojo.directoryChanged.connect(lambda _: self.espera.start())
        self.ojo.fileChanged.connect(lambda _: self.espera.start())
        self._mira()

    def _mira(self):
        l = [str(CARPETA)] + [str(f) for f in CARPETA.glob("*.json")]
        self.ojo.addPaths([x for x in l if x not in self.ojo.files() + self.ojo.directories()])

    def releer(self):
        mal = cargar()
        self._mira()                      # los editores que sustituyen el archivo lo sacan de la vigilancia
        self.cambio.emit(mal)


FUENTE = Fuente()
AVISOS = cargar()


@QmlElement
@QmlSingleton
class Catalogo(QObject):
    cambio = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        FUENTE.cambio.connect(self._avisa)

    def _avisa(self, _):
        self.cambio.emit()

    skins = Property("QVariantMap", lambda self: {k: dict(s) for k, s in SKINS.items()}, notify=cambio)
    inicial = Property(str, lambda self: INICIAL, constant=True)


@QmlElement
class PiezaForja(QQuick3DGeometry):
    cambio = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._n = self._k = ""
        FUENTE.cambio.connect(self._relee)

    def _relee(self, _):
        self._pinta()

    def _pinta(self):
        if not self._n or not self._k:
            return
        b = pintada(self._n, self._k)
        nv, _ = struct.unpack_from("<II", b)
        lim = struct.unpack_from("<6f", b, 8)
        A, T = QQuick3DGeometry.Attribute, QQuick3DGeometry.PrimitiveType
        self.clear()
        self.setStride(48)
        self.setVertexData(QByteArray(b[32:32 + nv * 48]))
        self.setIndexData(QByteArray(b[32 + nv * 48:]))
        for sem, pos in ((A.PositionSemantic, 0), (A.NormalSemantic, 12), (A.TexCoord0Semantic, 24), (A.ColorSemantic, 32)):
            self.addAttribute(sem, pos, A.F32Type)
        self.addAttribute(A.IndexSemantic, 0, A.U32Type)
        self.setPrimitiveType(T.Triangles)
        self.setBounds(QVector3D(*lim[:3]), QVector3D(*lim[3:]))
        self.update()

    def _set_n(self, n):
        if n != self._n:
            self._n = n
            self._pinta()
            self.cambio.emit()

    def _set_k(self, k):
        if k != self._k:
            self._k = k
            self._pinta()
            self.cambio.emit()

    nombre = Property(str, lambda self: self._n, _set_n, notify=cambio)
    skin = Property(str, lambda self: self._k, _set_k, notify=cambio)
