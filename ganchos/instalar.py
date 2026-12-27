"""Añade o quita el gancho de permisos en ~\\.claude\\settings.json. Sin opciones solo enseña la diferencia.

--aplicar escribe (con copia previa); --quitar enseña cómo quedaría sin el gancho; --quitar --aplicar lo quita.
"""
import difflib
import json
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
import perfil

SET = Path.home() / ".claude/settings.json"
ORDEN = f'"{(RAIZ / "venv/Scripts/python.exe").as_posix()}" -I -X utf8 "{(RAIZ / "ganchos/puente.py").as_posix()}"'


def bloque(espera: int) -> dict:
    return {"hooks": [{"type": "command", "command": ORDEN, "timeout": espera + 15}]}


def cambiado(t: str, quitar: bool) -> str:
    d = json.loads(t)
    h = d.setdefault("hooks", {})
    l = [g for g in h.get("PermissionRequest", []) if not any("ganchos/puente.py" in x.get("command", "") for x in g.get("hooks", []))]
    if not quitar:
        l.append(bloque(perfil.CFG["permisos"]["espera_s"]))
    if l:
        h["PermissionRequest"] = l
    else:
        h.pop("PermissionRequest", None)
    sangria = next((len(x) - len(x.lstrip()) for x in t.splitlines()[1:] if x.strip()), 2)
    return json.dumps(d, ensure_ascii=False, indent=sangria) + ("\n" if t.endswith("\n") else "")


if __name__ == "__main__":
    antes = SET.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    despues = cambiado(antes, "--quitar" in sys.argv)
    dif = list(difflib.unified_diff(antes.splitlines(), despues.splitlines(), "settings.json actual", "settings.json nuevo", lineterm="", n=2))
    print("\n".join(dif) or "Sin cambios.")
    if dif and "--aplicar" in sys.argv:
        copia = SET.with_name(f"settings.json.antes_companero_{time.strftime('%Y%m%d_%H%M%S')}")
        copia.write_bytes(SET.read_bytes())
        tmp = SET.with_suffix(".tmp_companero")
        tmp.write_text(despues, encoding="utf8", newline="\n")
        json.loads(tmp.read_text(encoding="utf8"))
        os.replace(tmp, SET)
        print(f"\nEscrito. Copia anterior: {copia}")
    elif dif:
        print("\nNo se escribió nada. Para escribirlo, repite con --aplicar.")
