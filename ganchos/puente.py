"""Gancho PermissionRequest de Claude Code: pasa la solicitud al compañero y devuelve lo que el usuario pulsó.

Solo biblioteca estándar. Si el compañero está cerrado, no contesta o algo falla, sale sin escribir nada y Claude muestra su propia ventana.
"""
import base64
import hashlib
import hmac
import json
import secrets
import socket
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
MAXIMO = 256_000


def firma(ficha: str, t: str) -> str:
    return hmac.new(ficha.encode(), t.encode(), hashlib.sha256).hexdigest()


def consultar(evento: dict, puerto: int, ficha: str, plazo: float) -> dict:
    n = secrets.token_hex(16)
    cuerpo = base64.b64encode(json.dumps({"n": n, "t": time.time(), "e": evento}).encode()).decode()
    if len(cuerpo) > MAXIMO:
        return {}
    with socket.create_connection(("127.0.0.1", puerto), timeout=.4) as s:
        s.settimeout(plazo)
        s.sendall(f"{firma(ficha, cuerpo)} {cuerpo}\n".encode())
        r = b""
        while not r.endswith(b"\n"):
            x = s.recv(65536)
            if not x or len(r) > MAXIMO:
                return {}
            r += x
    f, _, c = r.decode().strip().partition(" ")
    if not hmac.compare_digest(f, firma(ficha, n + c)):   # la respuesta es del compañero y de esta solicitud
        return {}
    return json.loads(base64.b64decode(c))


def salida(evento: dict, d: dict) -> dict:
    """Lo que Claude Code espera. Vacío: no hay decisión."""
    if d.get("d") == "permitir":
        x = {"behavior": "allow"}
        if d.get("respuestas"):
            x["updatedInput"] = dict(evento["tool_input"], answers=d["respuestas"])
    elif d.get("d") == "negar":
        x = {"behavior": "deny", "message": "El usuario lo negó desde su compañero de escritorio. No lo intentes por otra vía; pregúntale cómo seguir.", "interrupt": False}
    else:
        return {}
    return {"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": x}}


def main():
    try:
        sys.path.insert(0, str(AQUI.parent))
        import perfil
        cfg = perfil.CFG["permisos"]
        evento = json.loads(sys.stdin.buffer.read().decode("utf8"))
        if evento.get("hook_event_name") != "PermissionRequest":
            return
        s = salida(evento, consultar(evento, cfg["puerto"], (AQUI / "ficha").read_text().strip(), cfg["espera_s"] + 5))
        if s:
            sys.stdout.write(json.dumps(s))
    except Exception:
        pass


if __name__ == "__main__":
    main()
