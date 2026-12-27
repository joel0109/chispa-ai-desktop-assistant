"""Ajustes del programa: config.json y, encima, lo que cada quien ponga en config.local.json (no se sube a git)."""
import json
import os
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent


def _une(a: dict, b: dict) -> dict:
    for k, v in b.items():
        a[k] = _une(dict(a[k]), v) if isinstance(v, dict) and isinstance(a.get(k), dict) else v
    return a


def leer(raiz: Path = RAIZ) -> dict:
    c = json.loads((raiz / "config.json").read_text(encoding="utf-8-sig"))
    f = raiz / "config.local.json"
    return _une(c, json.loads(f.read_text(encoding="utf-8-sig"))) if f.exists() else c


CFG = leer()
CARPETA = RAIZ / "personajes" / (os.environ.get("PERSONAJE") or CFG["personaje"])     # el que se ve: cuerpo, piezas, skins y carácter
PJ = json.loads((CARPETA / "personaje.json").read_text(encoding="utf-8-sig"))


def con(texto: str, cfg: dict = CFG) -> str:
    """Cambia USUARIO por el nombre y el oficio de config; sin nombre, «el usuario»."""
    n = str(cfg.get("usuario") or "").strip()
    o = str(cfg.get("oficio") or "").strip()
    texto = texto.replace("PRESENTACION", PJ["presentacion"]).replace("CARACTER", PJ["caracter"])
    t = texto.replace("USUARIO", (n or "el usuario") + (f", {o}," if o else ""), 1).replace("USUARIO", n or "el usuario")
    return re.sub(r"\ba el usuario\b", "al usuario", re.sub(r"\bde el usuario\b", "del usuario", t)).replace(",:", ":")
