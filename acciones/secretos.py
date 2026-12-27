"""Detecta y tapa credenciales antes de guardar, mostrar en el historial o leer en voz alta. No lo detecta todo."""
import re

_P = [
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)",
    r"\beyJ[\w\-]{8,}\.[\w\-]{8,}(?:\.[\w\-]*)?",
    r"(?i)\bbearer\s+[\w\-.~+/=]{12,}",
    r"\b(?:sk|pk|rk|xi|gsk|nvapi|ghp|gho|ghs|ghu|github_pat|glpat|xox[abprs]|AIza|AKIA|ASIA)[\-_]?[\w\-]{14,}",
    r"(?im)\b[\w\-]*(?:contrase(?:ñ|n)a|password|passwd|pwd|clave|secret\w*|token|api[ _\-]?key|access[ _\-]?key|pin)(?<!palabras clave)\b\"?(?:\s+\w+){0,3}?(?:\s*[:=]\s*\S+|\s+es\s+(?=\S*\d)\S+)",
    r"(?m)^\s*(?:export\s+)?[A-Z][A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASS|PWD)[A-Z0-9_]*\s*=\s*\S+",
    r"(?i)://[^/\s:@]+:[^/\s@]+@",
]
_R = re.compile("|".join(f"(?:{p})" if not p.startswith("(?") else f"(?:{re.sub(r'^[(][?][im]+[)]', '', p)})" for p in _P), re.I | re.M)


def _suelta(t: str) -> bool:
    """Una sola palabra larga y mezclada: contraseña o clave copiada sin su nombre."""
    t = t.strip()
    if re.search(r"\s", t) or not 8 <= len(t) <= 200 or re.match(r"(?i)(?:https?://|[a-z]:\\|\\\\|[\w.\-]+@[\w\-]+\.)", t):
        return False
    clases = sum(bool(re.search(p, t)) for p in (r"[a-z]", r"[A-Z]", r"\d", r"[^\w\s.,()/\-]"))
    return clases == 4 or len(t) >= 24 and clases >= 3 and "." not in t[-6:]


def tiene(t: str) -> bool:
    return bool(_R.search(t)) or _suelta(t)


def tapar(t: str) -> str:
    return "[dato reservado]" if _suelta(t) else _R.sub("[dato reservado]", t)
