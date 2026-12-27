"""Con el micrófono abierto: decide si lo oído es para el personaje y si interrumpe. Todo local, sin consultar a nadie."""
import re

from perfil import PJ

_N = "(?:" + "|".join(map(re.escape, [*PJ["escucha"], "companero"])) + ")"
_ANTES = r"(?:(?:oye|oiga|hey|ey|hola|bueno|a ver|mira|hi|hello|ok|okay)[, ]+)?"
NOMBRE_INI = re.compile(rf"^{_ANTES}{_N}\b[\s,.:;!¡¿?]*")
NOMBRE_FIN = re.compile(rf"[\s,]+{_N}[\s.!?]*$")
# Sonidos de «te sigo»: no son un turno.
ASIENTE = re.compile(r"^(?:(?:aja|afa|aha|ah|oh|eh|ehm?|m+h?m*|hmm+|si|ok|okey|okay|vale|ya|claro|bien|bueno|perfecto|exacto|correcto|entiendo|dale|va|listo|de acuerdo|que bien|muy bien|yeah|yep|yes|right|sure|got it|i see|uh ?huh|mhm|cool|nice|great|good|fine|alright|exactly|makes sense|true)[\s,.!]*)+$")
ALTO = re.compile(r"^(?:(?:no|ya|oye|bueno|ok|okay|hey)[, ]+)?(?:stop(?: it| talking)?|wait(?: a (?:second|minute|moment))?|hold on|quiet|be quiet|shut up|enough|pause|silence|that is enough|one (?:second|moment)|para|parale|para ya|alto|basta|callate|calla|silencio|espera|esperate|espera un momento|un momento|detente|hasta ahi)$")
BREVES = {"no", "que", "como", "cual", "why", "how", "what", "who", "when"}      # una sola palabra corta que sí es respuesta o pregunta


def limpia(s):
    return s.strip(" .,;:!¡¿?…-")


def nombrado(simple, t):
    """(lo dicho sin el nombre, si lo nombró). «simple» quita tildes y mayúsculas sin cambiar el largo de las palabras."""
    s = simple(t)
    n = len(s.split())
    m = NOMBRE_INI.match(limpia(s) + " ")
    if m:
        quita = len(re.findall(r"\w+", m[0]))   # «¿» va pegado a la palabra siguiente
        return " ".join(t.split()[quita:]).lstrip(" ,.:;!¡"), True
    m = NOMBRE_FIN.search(s)
    if m and n > 1:
        return " ".join(t.split()[:-1]).rstrip(" ,"), True
    return t, False


def es_eco(s, dicho) -> bool:
    """Lo oído es la propia voz del asistente que se coló por el micrófono."""
    p, d = re.findall(r"\w+", s), re.findall(r"\w+", dicho)
    if 0 < len(p) < 3:                          # un trozo corto es eco si es tal cual lo que está diciendo
        return not ALTO.match(limpia(s)) and " ".join(p) not in BREVES and f" {' '.join(p)} " in f" {' '.join(d)} "
    return bool(p) and sum(x in d for x in p) / len(p) >= .8


def ruido(s) -> bool:
    """Palabra suelta y corta mientras habla: un sonido mal transcrito («ajá» llega como «afa»)."""
    p = limpia(s).split()
    return len(p) == 1 and len(p[0]) <= 4 and p[0] not in BREVES and not ALTO.match(p[0])


def interrumpe(s, dicho) -> bool:
    """Basta con lo oído hasta ahora para callarse."""
    s = limpia(s)
    return bool(ALTO.match(s)) or len(s.split()) >= 2 and not ASIENTE.match(s) and not es_eco(s, dicho)
