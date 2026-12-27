"""Con qué IA conversa el asistente: Claude (Claude Code) o ChatGPT (Codex), con la sesión de quien lo usa.

Este repositorio no lleva claves ni cuentas. Cada orden abre el programa instalado en la PC, que usa la sesión que su dueño ya inició.
En config: "cerebro": {"motor": "claude" | "chatgpt" | ""}. Vacío elige Claude si está instalado y, si no, ChatGPT.
"""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

NOMBRES = {"claude": "Claude", "chatgpt": "ChatGPT"}
FALTA = {"claude": "Instala Claude Code e inicia sesión con tu cuenta: claude.com/claude-code",
         "chatgpt": "Instala Codex e inicia sesión con tu cuenta de ChatGPT: npm install -g @openai/codex, y luego codex login"}
# Codex es un agente: aquí solo conversa, así que se le quitan las órdenes, la web y los complementos.
SIN = ("shell_tool", "unified_exec", "apps", "plugins", "multi_agent", "browser_use", "image_generation", "hooks", "skill_search", "view_image")


def ruta(motor):
    if motor == "claude":
        r = shutil.which("claude")
        p = Path.home() / ".local/bin/claude.exe"
        return r or (str(p) if p.exists() else None)
    return shutil.which("codex")


def cual(cfg):
    m = (cfg.get("motor") or "").lower()
    if m in NOMBRES:
        return m
    return "chatgpt" if not ruta("claude") and ruta("chatgpt") else "claude"


def exe(motor):
    r = ruta(motor)
    if not r:
        raise FileNotFoundError(FALTA[motor])
    return r


def entorno():
    """Sin las variables de otra sesión de Claude Code ni claves de API: así responde la cuenta del usuario y no se cobra aparte."""
    return {k: v for k, v in os.environ.items()
            if not k.startswith(("ANTHROPIC_", "CLAUDE_CODE_")) and k not in ("CLAUDECODE", "OPENAI_API_KEY", "CODEX_API_KEY")}


def orden_codex(cfg, imagenes=()):
    """Una pregunta por proceso; el texto entra por stdin."""
    o = [exe("chatgpt"), "exec", "--json", "--ephemeral", "--skip-git-repo-check", "--ignore-user-config", "--ignore-rules", "-s", "read-only",
         "-C", tempfile.gettempdir(), "-c", "project_doc_max_bytes=0", "-c", "web_search=disabled"]
    for f in SIN:
        o += ["--disable", f]
    if cfg.get("modelo_chatgpt"):
        o += ["-m", cfg["modelo_chatgpt"]]
    if cfg.get("esfuerzo"):
        o += ["-c", f"model_reasoning_effort={cfg['esfuerzo']}"]
    for i in imagenes:
        o += ["-i", str(i)]
    return o + ["-"]


def con_reglas(sistema, texto):
    return f"<reglas>\n{sistema}\n</reglas>\nCumple esas reglas y contesta solo a lo que sigue.\n\n{texto}"


def lee_codex(d, junto):
    """Un evento de «codex exec --json» → (texto hasta ahora, terminó, error)."""
    t = d.get("type")
    x = d.get("item") or {}
    if t in ("item.updated", "item.completed") and x.get("type") == "agent_message":
        return x.get("text") or junto, False, ""
    if t == "turn.completed":
        return junto, True, ""
    if t == "turn.failed":
        m = str((d.get("error") or {}).get("message") or "ChatGPT no contestó")
        try:
            m = json.loads(m)["error"]["message"]
        except (ValueError, KeyError, TypeError):
            pass
        return junto, True, m[:300]
    return junto, False, ""


def mata(p):
    """codex se abre por un .cmd: hay que cerrar también a sus hijos."""
    if p and p.poll() is None:
        subprocess.Popen(["taskkill", "/T", "/F", "/PID", str(p.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
