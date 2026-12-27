"""Idioma del programa. El código piensa en español; aquí se convierte lo que entra y lo que sale.

tr(texto)     lo que se ve o se dice, al idioma elegido (idiomas/<id>.json: español → traducción, con {} donde va un dato)
orden(texto)  una orden en inglés, a la forma española que reconoce el programa; None si no es una orden conocida
"""
import ctypes
import json
import os
import re
from datetime import datetime
from pathlib import Path

from perfil import CFG

RAIZ = Path(__file__).resolve().parent


def _detecta() -> str:
    pedido = str(os.environ.get("IDIOMA") or CFG.get("idioma") or "").strip().lower()[:2]
    if pedido:
        return pedido if (RAIZ / "idiomas" / f"{pedido}.json").exists() else "es"
    return "es" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x0A else "en"     # 0x0A: español de cualquier país


ID = _detecta()
EN = ID == "en"

# ---- lo que sale ----
_f = RAIZ / "idiomas" / f"{ID}.json"
_cat = json.loads(_f.read_text(encoding="utf-8")) if ID != "es" else {}
_fijo = {k: v for k, v in _cat.items() if "{}" not in k}
_cuenta = re.compile(r"\{\} (?:recordatorio|evento|correo|archivo|fila|página|min\b|h\b)")      # aquí el primer dato es un número
_molde = [(re.compile(("(.*?)".join(re.escape(x) for x in k.split("{}"))).replace("(.*?)", r"(\d+)" if _cuenta.match(k) else "(.*?)", 1), re.S if "\n" in k else 0), v)
          for k, v in sorted(((k, v) for k, v in _cat.items() if "{}" in k), key=lambda p: -len(p[0]))]
_visto = {}


def _una(t):
    if t in _fijo:
        return _fijo[t]
    if len(t) > 1500:                     # ningún mensaje propio es tan largo
        return None
    for patron, v in _molde:
        m = patron.fullmatch(t)
        if m:
            datos = [tr(x) for x in m.groups()]
            if "{0}" in v or "{1}" in v:
                for i, d in enumerate(datos):
                    v = v.replace(f"{{{i}}}", d)
                return v
            for d in datos:
                v = v.replace("{}", d, 1)
            return v
    return None


def tr(t):
    """Traduce si está en el catálogo; lo demás (lo que escribe Claude, nombres de archivo) queda como está."""
    if ID == "es" or not isinstance(t, str) or not t.strip():
        return t
    if t not in _visto:
        if len(_visto) > 2000:
            _visto.clear()
        r = _una(t)
        if r is None and "\n" in t:
            r = "\n".join(tr(x) for x in t.split("\n"))
        _visto[t] = t if r is None else r
    return _visto[t]


def en_palabras(c: datetime, ahora: datetime, rep="") -> str:
    """La fecha de un recordatorio, en inglés."""
    hora = f"at {(c.hour - 1) % 12 + 1}:{c.minute:02d} {'AM' if c.hour < 12 else 'PM'}"
    n = (c.date() - ahora.date()).days
    largo = f"{c:%A}, {c:%B} {c.day}" + (f", {c.year}" if c.year != ahora.year else "")
    dia = "today" if n == 0 else f"tomorrow, {c:%A} {c.day}," if n == 1 else "yesterday" if n == -1 else f"on {largo}"
    if rep.startswith("min:"):
        return f"every {rep[4:]} minutes, starting {hora}"
    cada = {"diario": "every day", "laborables": "Monday to Friday", "semanal": f"every {c:%A}", "mensual": f"on day {c.day} of every month"}.get(rep)
    return f"{cada} {hora}, starting {dia.rstrip(',').removeprefix('on ')}" if cada else f"{dia} {hora}"


# ---- lo que entra ----
_U = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_D = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50}
_NUM = {p: i for i, p in enumerate(_U)} | _D | {f"{d} {u}": v + i for d, v in _D.items() for i, u in enumerate(_U[1:10], 1)}
_N = r"(\d{1,3}|an?|" + "|".join(sorted((k.replace(" ", "[ -]") for k in _NUM), key=len, reverse=True)) + ")"
_DIAS = dict(zip("monday tuesday wednesday thursday friday saturday sunday".split(), "lunes martes miércoles jueves viernes sábado domingo".split()))
_MESES = dict(zip("january february march april may june july august september october november december".split(),
                  "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()))
_DIA = "(" + "|".join(_DIAS) + ")"
_MES = "(" + "|".join(_MESES) + "|" + "|".join(m[:3] for m in _MESES if m != "may") + ")"
_PARTE = {"morning": "mañana", "afternoon": "tarde", "evening": "noche", "night": "noche"}
_UNIDAD = {"min": "minutos", "hou": "horas", "hr": "horas", "hrs": "horas", "day": "días", "wee": "semanas", "mon": "meses"}


def _n(p):
    p = p.lower().replace("-", " ")
    return 1 if p in ("a", "an") else int(p) if p.isdigit() else _NUM[p]


def _mes(p):
    return next(v for k, v in _MESES.items() if k.startswith(p.lower()[:3]))


def tiempo(t, ahora=None):
    """(lo demás, la fecha y hora en español) de una frase en inglés. La fecha la calcula acciones/recordatorios.py."""
    ahora, s, hay = ahora or datetime.now(), t, {}

    def quita(patron, clave=""):
        nonlocal s
        m = re.search(r"(?<![\w:])(?:" + patron + r")(?![\w:])", s, re.I)
        if m:
            s = s[:m.start()] + " " + s[m.end():]
            if clave:
                hay[clave] = True
        return m

    def listo(frase):
        r = re.sub(r"\s+", " ", s).strip(" ,.;:?!")
        r = re.sub(r"^(?:(?:to|that|about|for|of)\s+)+(?=\w)|\s+(?:at|on|by|for|and|the)$", "", r, flags=re.I).strip(" ,.;:")
        return r, frase

    m = quita(r"every (?:" + _N + r" )?(minute|hour)s?") or quita(r"every (half)[ -](?:an )?hour()")
    if m:
        u = "horas" if m[2].lower() == "hour" else "minutos"
        return listo(f"cada 30 minutos" if m[1] and m[1].lower() == "half" else f"cada {_n(m[1]) if m[1] else 1} {u}")
    if quita(r"in (?:half an hour|a half[ -]hour)"):
        return listo("en media hora")
    if quita(r"in a quarter of an hour"):
        return listo("en un cuarto de hora")
    if quita(r"in a (?:bit|while|little while)"):
        return listo("en un rato")
    m = quita(r"in " + _N + r" (minutes?|mins?|hours?|hrs?|days?|weeks?|months?)(?: and (?:(a half)|" + _N + r" minutes?))?") or quita(_N + r" (minutes?|mins?|hours?|hrs?|days?|weeks?|months?) from now()()")
    plazo = ""
    if m:
        u = _UNIDAD.get(m[2].lower()) or _UNIDAD[m[2].lower()[:3]]
        plazo = f"en {_n(m[1])} {u}" + (" y media" if m[3] else f" y {_n(m[4])} minutos" if m[4] else "")
        if u in ("minutos", "horas"):
            return listo(plazo)
    elif quita(r"next week"):
        plazo = "en 1 semanas"
    elif quita(r"next month"):
        plazo = "en 1 meses"
    # repetición y día
    dia, parte = plazo, ""
    m = None
    if quita(r"(?:from )?monday (?:to|through|thru) friday|(?:every|on) weekdays?|weekdays|every (?:working|business|work) day"):
        dia = "de lunes a viernes"
    elif quita(r"every ?day|daily|each day"):
        dia = "todos los días"
    elif (m := quita(r"every (morning|afternoon|evening|night)")):
        dia, parte = "todos los días", _PARTE[m[1].lower()]
    elif (m := quita(r"(?:every|each) " + _DIA + "s?")) or (m := quita(r"(?:on )?" + _DIA + "s")):
        dia = "todos los " + _DIAS[m[1].lower()]
    elif (m := quita(r"(?:on )?(?:the )?(\d{1,2})(?:st|nd|rd|th)? (?:of|on) (?:every|each) month")) or (m := quita(r"(?:every|each) month on (?:the )?(\d{1,2})(?:st|nd|rd|th)?")):
        dia = f"el {m[1]} de cada mes"
    elif (m := quita(r"(?:on )?" + _MES + r"\.? (?:the )?(\d{1,2})(?:st|nd|rd|th)?(?:,? (\d{4}))?")):
        dia = f"el {m[2]} de {_mes(m[1])}" + (f" de {m[3]}" if m[3] else "")
    elif (m := quita(r"(?:on )?(?:the )?(\d{1,2})(?:st|nd|rd|th)? (?:of )?" + _MES + r"(?:,? (\d{4}))?")):
        dia = f"el {m[1]} de {_mes(m[2])}" + (f" de {m[3]}" if m[3] else "")
    elif (m := quita(r"on the (\d{1,2})(?:st|nd|rd|th)")):
        mes = ahora.month - 1 + (int(m[1]) < ahora.day)
        dia = f"el {m[1]} de {list(_MESES.values())[mes % 12]}"
    elif quita(r"(?:the )?day after tomorrow"):
        dia = "pasado mañana"
    elif quita(r"tomorrow"):
        dia = "mañana"
    elif quita(r"today"):
        dia = "hoy"
    elif quita(r"tonight"):
        dia, parte = "hoy", "noche"
    elif (m := quita(r"(?:(?:on|next|this|coming) )*" + _DIA)):
        dia = "el " + _DIAS[m[1].lower()]
    # hora
    if not parte:
        m = quita(r"(?:in the |this |at )?(morning|afternoon|evening|night)") if dia or re.search(r"\b(?:in the|this|at) (?:morning|afternoon|evening|night)\b", s, re.I) else None
        parte = _PARTE[m[1].lower()] if m else ""
        if m and re.match(r"this", m[0], re.I) and not dia:
            dia = "hoy"
    ampm = r"(?: ?(a\.?m\b\.?|p\.?m\b\.?))?"
    a = r"(?:(?:at|by|for|around|from) )?"
    h = None
    if (m := quita(a + r"(\d{1,2})[:.](\d{2})" + ampm)):
        h = int(m[1]), int(m[2]), m[3]
    elif (m := quita(a + r"(half|(?:a )?quarter|" + _N[1:-1] + r")(?: minutes?)? (past|after|to|before|till) " + _N + ampm)):
        q, x = m[1].lower(), _n(m[3])
        mi = 30 if q == "half" else 15 if "quarter" in q else _n(q)
        h = ((x - 1) or 12, 60 - mi, m[4]) if m[2].lower() in ("to", "before", "till") else (x, mi, m[4])
    elif (m := quita(a + r"(\d{1,2}) ?(a\.?m\b\.?|p\.?m\b\.?)")) or (m := quita(r"(?:at|by|around) " + _N + r"(?: o'?clock)?()")) or (m := quita(a + _N + r" o'?clock()")) \
            or (dia or re.match(r"\s*for\b", s, re.I)) and (m := quita(r"for (\d{1,2})()")):
        h = _n(m[1]), 0, m[2]
    if h:
        p = (h[2] or "").lower().replace(".", "")
        hora = f"a las {h[0]}:{h[1]:02d}" + (f" {p}" if p else f" de la {parte}" if parte else "")
    elif quita(a + r"(?:noon|midday)"):
        hora = "al mediodía"
    elif quita(a + r"midnight"):
        hora = "a medianoche"
    else:
        hora = f"por la {parte}" if parte else ""
        if parte and dia == "hoy":
            dia = ""                      # «esta noche»: si ya pasó, la próxima
    return listo(f"{dia} {hora}".strip())


_CORTESIA = r"^(?:(?:hey|hi|ok|okay|so|now|and|please|well|alright)[, ]+|(?:can|could|would|will) you (?:please )?|i(?:'d| would) like you to |i want you to )*"
_COLA = r"(?:[, ]+(?:please|thanks|thank you|now|for me))*[ .!?]*$"
_CARPETA = {"downloads": "descargas", "documents": "documentos", "desktop": "escritorio", "pictures": "imágenes", "images": "imágenes", "photos": "imágenes"}
_ESTACION = {"focus": "concentrado", "reports": "informes", "report": "informes", "roads": "vial", "road": "vial", "structures": "estructuras", "structural": "estructuras"}
_VER = {"latest": "último", "last": "último", "newest": "último", "most recent": "último", "picture": "imagen", "image": "imagen", "images": "imagen", "pictures": "imagen", "photo": "foto", "photos": "foto",
        "screenshot": "captura", "screenshots": "captura", "capture": "captura", "drawing": "plano", "drawings": "plano", "blueprint": "plano", "plan": "plano", "plans": "plano", "videos": "video",
        **_CARPETA, "the": "", "my": "", "a": "", "of": "de", "from": "de", "in": "de", "i": "", "took": "", "made": "", "saved": ""}
_OBRAS = (("video", r"videos?|animations?|clip"), ("diagrama", r"diagrams?|flow ?charts?|org(?:anization)? charts?|mind ?maps?|concept maps?|infographics?|sketch|timelines?|schematics?|charts?"),
          ("imagen", r"images?|pictures?|illustrations?|photos?|renders?|drawings?"))
_HAZ = r"(?:make|create|generate|draw|design|prepare|build|produce|i need|i want|i'd like|give me)"


def _destino(x):
    x = x.lower().strip()
    return _CARPETA.get(x, x)


def _palabras(x):
    x = re.sub(r"\bmost recent\b", "latest", x, flags=re.I)
    return re.sub(r"\s+", " ", " ".join(_VER.get(w.lower(), w) for w in x.split())).strip()


def _vol(m):
    x = m[0].lower()
    return "baja el volumen" if re.search(r"down|lower|decrease|quieter|reduce|softer", x) else "sube el volumen"


def _recordar(m):
    resto, cuando = tiempo(m[1] or "")
    return f"recuérdame {resto} {cuando}".strip() if resto or cuando else "recuérdame"


def _posponer(m):
    x = re.sub(r"^(?:for|by|it|that|this)\s+(?:for |by )?", "", (m[1] or "").strip(), flags=re.I)
    cuando = tiempo(x)[1] or tiempo("in " + x)[1]
    return f"pospónlo {cuando}".strip()


# (patrón, orden en español o función). Se comparan completas, de arriba abajo, sin la cortesía del principio y del final.
REGLAS = [
    (r"help|help me|what (?:can|could) (?:you do|i (?:ask|say|do))(?: (?:you|here|now|with (?:you|this|this app|this program)))*|how do i use you|what do you do", "ayuda"),
    (r"(?:give me |show me |tell me |read me )?(?:(?:my|the|a) )?(?:today'?s |daily |morning )(?:summary|briefing|brief|agenda|overview)|(?:summary|briefing|agenda) (?:for|of) today|my agenda|brief me|catch me up|what(?:'s| is| do i have)(?: on)?(?: my (?:agenda|schedule|calendar))?(?: for)? today|good morning", "resumen de hoy"),
    (r"(?:what|which)(?: are my)? reminders(?: do i have)?|what are my reminders|(?:show|list|read|tell)(?: me)? (?:all )?(?:my|the) reminders|(?:my )?reminders", "mis recordatorios"),
    (r"(?:cancel|delete|remove|clear) (?:all|all of|every)(?: (?:my|the))? (?:reminders?|alarms?)", "cancela todos mis recordatorios"),
    (r"(?:cancel|delete|remove|clear) (?:the|my) (?:last|latest) (?:reminder|alarm)", "cancela el último recordatorio"),
    (r"(?:cancel|delete|remove|clear) (?:the|my|that|this)? ?(?:reminder|alarm)s?(?: (?:about|for|to|of|that says) (?:the )?(.+))?", lambda m: "cancela el recordatorio" + (f" de {m[1]}" if m[1] else "")),
    (r"(?:snooze|postpone|remind me (?:again|later)|tell me (?:again|later))(?: (?:it|that|this|the reminder))?(?: (.+))?", _posponer),
    (r"(?:already )?done|i (?:already )?(?:did|have done) (?:it|that)|i(?:'ve| have) (?:already )?done (?:it|that)|it'?s done|already did(?: it| that)?|finished", "ya lo hice"),
    (r"(?:remind me|(?:set|create|add|make|put)(?: me)?(?: up)? (?:a|an) (?:reminder|alarm)|wake me up|give me a reminder)\b[ ,:]*(.*)", _recordar),
    # bitácora
    (r"(?:add|write|put|note|record|enter)(?: (?:this|down))?(?: (?:to|in|into|on))? (?:the|my) (?:site |field |work )?(?:log|logbook)\b[ ,:]*(?:that )?(.*)", lambda m: "anota en la bitácora" + (f" que {m[1]}" if m[1] else "")),
    (r"log that (.+)", lambda m: f"anota en la bitácora que {m[1]}"),
    (r"(?:(?:open|start|begin|continue|resume) )?(?:the |a |my )?(?:site |field |work |daily )?(?:log|logbook) (?:for|of|on|at) (?:the )?(.+)", lambda m: f"bitácora de {m[1]}"),
    (r"(?:open|start|begin|continue|resume) (?:the |a |my )?(?:site |field |work |daily )?(?:log|logbook)", "abre la bitácora"),
    (r"(?:end|close|finish|stop)(?: the| my)? (?:log|logbook|dictation)", "termina la bitácora"),
    # archivos
    (r"compare (?:me )?(?:the |these |those |my |two |both |some )*(?:tables|spreadsheets|sheets|workbooks|revisions|versions|exports)", "compara dos tablas"),
    (r"(?:check|review|verify) (?:the |my |a |this )?(?:delivery|deliverables?|submission)(?: (?:folder|package))?", "comprueba la entrega"),
    (r"(?:tidy|clean|sort|organi[sz]e)(?: up| out)? (?:my |the )?downloads?(?: folder)?", "ordena descargas"),
    # pantalla
    (r"(?:close|remove|clear|hide|turn off|erase) (?:the |my )?(?:whiteboard|board|zoom|drawings?|magnifier)|zoom out", "cierra la pizarra"),
    (r"(?:zoom(?: in)?|magnify|enlarge|make it bigger)(?: (?:on )?(?:here|this|that|it|the screen))?(?: (?:to|by|at) )?(?: ?(\d+)(?: ?%| percent| times| ?x)?)?", lambda m: f"haz zoom {m[1] or ''}".strip()),
    (r"capture (?:an? |the |this |my )?(?:area|part|region|section|screen|window).*", lambda m: "toma una captura de la " + ("zona" if re.search(r"area|part|region|section", m[0], re.I) else "ventana" if re.search("window", m[0], re.I) else "pantalla")),
    (r"(?:take|grab|make|get|save)(?: me)? (?:a |an )?(?:screen ?shot|screen ?capture|capture|snip|(?:picture|photo) of (?:the|my) (?:screen|window))(?: of)?(.*)|screen ?shot(.*)",
     lambda m: "toma una captura de la " + ("zona" if re.search(r"area|part|region|piece|section|snip", m[0], re.I) else "pantalla" if re.search(r"\bscreen\b(?! ?shot)|desktop", (m[1] or m[2] or "") + (m[0] if "of the screen" in m[0] or "of my screen" in m[0] else ""), re.I) else "ventana")),
    (r"(?:(?:open|show|bring up|give me|use|start|get) )?(?:me )?(?:the |a |your |my )?(?:white ?board|blackboard|board)", "abre la pizarra"),
    (r"(?:i want to |let me |i'd like to )(?:draw|sketch|write)(?: (?:on|over) (?:the |my )?screen| here)?|draw on (?:the |my )?screen", "quiero dibujar en la pantalla"),
    (r"(?:go|switch|change|jump|take me|move)(?: over)?(?: back)? to (?:the |my )?(.+?) (?:tab|window)", lambda m: f"llévame a la pestaña {m[1]}"),
    (r"(?:go|switch|change|jump|take me|move)(?: over)? to (?:the )?(?:tab|window) (?:called |named |of |with )?(.+)", lambda m: f"llévame a la pestaña {m[1]}"),
    (r"(?:take me|switch) to (?:the |my )?(?!.*\b(?:mode|skin|outfit|costume|suit|look)$)(.+)", lambda m: f"llévame a la pestaña {m[1]}"),
    (r"(?:show|play|open|project|display|pull up)(?: me)? ((?!.*\b(?:how|why|folder)\b).*\b(?:videos?|images?|pictures?|photos?|pdf|drawings?|blueprint|plans?|screenshots?|captures?)\b.*)", lambda m: f"muéstrame {_palabras(m[1])}"),
    # equipo
    (r"(?:mute|silence|quiet) (?:yourself|your voice)|shut up|be quiet|stop (?:talking|speaking)(?: to me)?|(?:don'?t|do not) (?:talk|speak)(?: anymore)?|(?:text|chat|silent|quiet)(?: only| mode)|only (?:text|write)|(?:turn off|disable) (?:your |the )?voice|voice off", "silénciate"),
    (r"unmute(?: yourself)?|(?:talk|speak)(?: to me)?(?: again)?|you can (?:talk|speak)(?: again| now)?|(?:turn on|enable) (?:your |the )?voice|voice (?:on|mode)", "vuelve a hablar"),
    (r"(?:turn|crank|bring)(?: (?:the|my) (?:volume|sound|music)| it)? (?:up|down)(?: (?:the|my) (?:volume|sound|music))?(?: a (?:bit|little))?|volume (?:up|down)|(?:raise|increase|lower|decrease|reduce) (?:the )?(?:volume|sound)|louder|quieter|softer", _vol),
    (r"mute(?: (?:the )?(?:sound|volume|computer|pc|music))?|silence", "silencio"),
    (r"(?:pause|play|resume)(?: (?:the |some |my )?(?:music|song|video|playback))?|stop (?:the |my )?(?:music|song|video|playback)", "pausa"),
    (r"(?:play )?(?:the )?next(?: (?:song|track|one))?|skip(?: (?:this|the)? ?(?:song|track|one)?)?", "siguiente canción"),
    (r"(?:play )?(?:the )?(?:previous|last)(?: (?:song|track|one))|previous", "canción anterior"),
    (r"(?:(?:start|set|begin|run)(?: me)? )?(?:a |the )?(?:(\d+)[ -]minutes? )?(?:pomodoro|timer|stopwatch|focus(?: session)?)(?: (?:for|of) " + _N + r"(?: minutes?)?)?", lambda m: f"pomodoro {m[1] or (_n(m[2]) if m[2] else '')}".strip()),
    (r"(?:focus|work) for " + _N + r" minutes?", lambda m: f"pomodoro {_n(m[1])}"),
    (r"(?:(?:switch to |start |activate |turn on |enable |go to )(?:the )?([\w ]+?)|(focus|reports?|roads?|structures|structural)) mode", lambda m: f"modo {_ESTACION.get((m[1] or m[2]).lower(), m[1] or m[2])}"),
    (r"what (?:did i do|have i done) today|how(?:'s| is) my day(?: going)?|my day", "qué hice hoy"),
    (r"(?:go to )?sleep|good ?night|take a nap", "duérmete"),
    (r"(?:open|show me|launch) (?:the |my )?(downloads|documents|desktop|pictures|images|photos)(?: folder)?", lambda m: f"abre la carpeta {_destino(m[1])}"),
    (r"(?:open|show me) (?:the |my )?folder (?:called |named )?(.+)|(?:open|show me) (?:the |my )?(.+?) folder", lambda m: f"abre la carpeta {_destino(m[1] or m[2])}"),
    (r"(?:open|launch|start(?! over| fresh)|run)(?: up)? (?:the |my )?(.+?)(?: app| program)?", lambda m: f"abre {m[1]}"),
    # aspecto y notas
    (r"(?:wear|put on|change (?:in)?to|switch to|use|try)(?: on)? (?:the |your )?(.+?) (?:skin|outfit|costume|suit|look)", lambda m: f"ponte la skin {m[1]}"),
    (r"(?:take|make|write|save|add|leave)(?: me)? (?:a|this|down a|down) ?note\b(?: (?:that|of|about|saying))?[ ,:]*(.+)|(?:note(?: down)?|write down|jot down)\b(?: that)?[ ,:]+(.+)", lambda m: f"anota {m[1] or m[2]}"),
    # conversación
    (r"(?:new|another|different|change (?:of|the)|let'?s change the) (?:topic|subject)\b[ ,.:;]*(.*)", lambda m: f"otro tema. {m[1]}".strip(" .") if m[1] else "otro tema"),
    (r"(?:start over|start fresh|new conversation|clear the conversation)|forget (?:it|that|this|everything|all that|about it|(?:the|this|our) conversation|what i said)", "olvida eso"),
    (r"(?:(?:ok|okay|thanks|thank you|great|alright)[, ]+)*(?:that'?s (?:all|it|everything)|that (?:is|will be) all|we'?re done|i'?m done|good ?bye|bye(?: bye)?|see you(?: later)?)(?:[, ]+(?:thanks|thank you|for now|spark))*", "terminamos"),
    (r"(?:yes|yeah|yep|sure|of course|do it|go ahead|go for it|sounds good|absolutely|please do)(?:[, ]+(?:please|do it|go ahead|sure))*", "sí"),
]
_LISTAS = [(re.compile(p, re.I | re.S), v) for p, v in REGLAS]
_FIN = re.compile(r"(?:(?:end|close|finish|stop)(?: the| my)?(?: (?:log|logbook|dictation))?|that'?s (?:all|it|everything)|i'?m (?:done|finished)|done|end of (?:the )?log)", re.I)
_BORRA = re.compile(r"(?:delete|remove|erase|scratch|undo|fix) (?:that|it|this|the last (?:one|note|entry|line)|the last)|scratch that", re.I)
_RETOCA = re.compile(r"(?:change|make|add|remove|fix|put|improve|modify|erase|raise|lower|brighten|darken|move|turn)\b.*\b(?:the|that|this|your) (?:\w+ )?(?:" + "|".join(p for _, p in _OBRAS) + r")\b.*", re.I | re.S)


def orden(t, dictando=False):
    """La orden en la forma española del programa, o None: entonces lo dicho va a Claude tal como está."""
    if not EN or not t.strip():
        return None
    x = re.sub(r"\s+", " ", t.replace("’", "'").strip())
    x = re.sub(_COLA, "", re.sub(_CORTESIA, "", x, flags=re.I), flags=re.I).strip()
    if dictando:                          # en la bitácora todo es apunte, salvo cerrar y corregir
        return "termina la bitácora" if _FIN.fullmatch(x) else "borra lo último" if _BORRA.fullmatch(x) else None
    x = x or t.strip(" .!?")
    for patron, v in _LISTAS:
        m = patron.fullmatch(x)
        if m:
            return v(m) if callable(v) else v
    m = re.match(_HAZ + r"\b(?: me| us)? (?:an?|another|the|some) (.*)", x, re.I | re.S)
    if m:
        inicio = " ".join(m[1].split()[:5])
        # la obra es la primera que se nombra: «a video of the diagram» es un video
        hits = [(h.start(), k) for k, p in _OBRAS if (h := re.search(rf"\b(?:{p})\b", inicio, re.I))]
        if hits:
            return f"hazme un {min(hits)[1]}: {t.strip()}"
    if _RETOCA.fullmatch(x):
        return f"cambia el {next(k for k, p in _OBRAS if re.search(rf'(?:the|that|this|your) (?:[a-z]+ )?(?:{p})', x, re.I))}: {t.strip()}"
    return None


def cuando(t):
    """Una respuesta suelta con hora («at 3», «call mom tomorrow at 8»), en español para recordatorios.interpretar."""
    if not EN:
        return t
    resto, c = tiempo(t)
    if not c and re.fullmatch(r"\s*\d{1,2}\s*", resto):
        return f"a las {resto.strip()}"
    return f"{resto} {c}".strip() if c else t
