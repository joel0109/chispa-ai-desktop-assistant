"""Recordatorios: la hora se calcula aquí, nunca la calcula el modelo de lenguaje. Se guardan en la PC."""
import calendar
import json
import os
import re
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path

import idioma

DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
DIAS_V = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
_U = "cero un dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciseis diecisiete dieciocho diecinueve veinte veintiun veintidos veintitres veinticuatro veinticinco veintiseis veintisiete veintiocho veintinueve".split()
NUM = {p: i for i, p in enumerate(_U)} | {"uno": 1, "una": 1, "veintiuno": 21, "veintiuna": 21, "treinta": 30, "cuarenta": 40, "cincuenta": 50}
_N = r"(?:\d{1,3}|(?:treinta|cuarenta|cincuenta)(?: y (?:un[oa]?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve))?|" + "|".join(sorted(NUM, key=len, reverse=True)) + ")"
_DIA = "(?:" + "|".join(DIAS) + ")"
_MES = "(" + "|".join(MESES) + "|setiembre)"
_CORTE = r"(?<![\w])"

ANTES = r"^(?:(?:oye|bueno|por favor|ahora|y)[, ]+)*"
CREA = re.compile(ANTES + r"(?:recuerda(?:me|lo|melo)?|recordame|acuerdame|hazme acordar|hazme recordar|(?:pon(?:me)?|crea(?:me)?|agrega(?:me)?|haz(?:me)?|programa(?:me)?|quiero) (?:un )?(?:recordatorio|alarma|aviso))\b[\s,:]*(?:(?:de|para|que)\b[\s,:]*)?")
AVISA = re.compile(ANTES + r"avisame\b[\s,:]*(?:(?:de|para|que)\b[\s,:]*)?")
LISTA = re.compile(r"\b(?:que|cuales|mis|dime (?:mis|los)|lee(?:me)? (?:mis|los)|muestra(?:me)? (?:mis|los))\b.*\brecordatorios\b|^recordatorios$")
BORRA = re.compile(ANTES + r"(?:cancela|borra|quita|elimina)(?:me)? (todos )?(?:el|los|mis|mi|ese|este|la|esa) (?:ultimo )?(?:recordatorios?|alarmas?)\b(?: (?:de|del|para|que dice))?\s*(.*)$")
POSPON = re.compile(ANTES + r"(?:pospon(?:lo|er|me)?|posponlo|aplaza(?:lo)?|recuerdamelo|avisame otra vez|repitemelo)\b(?: el recordatorio)?\s*(.*)$")
HECHO = re.compile(r"^(?:ya|listo|hecho|ya lo hice|ya esta|ya quedo|enterado)$")


def plano(t: str) -> str:
    """Minúsculas y sin tildes, con el mismo largo que el original: las posiciones coinciden."""
    return "".join(unicodedata.normalize("NFD", c)[0].lower()[:1] or c for c in t)


def _n(p: str) -> int:
    if p.isdigit():
        return int(p)
    return sum(NUM[x] for x in p.split() if x != "y")


class Fecha(ValueError):
    """La frase tiene una hora que no se puede usar; el texto va al usuario."""


def interpretar(frase: str, ahora: datetime):
    """(texto limpio, momento o None, repetición). Repetición: '', 'diario', 'laborables', 'semanal', 'mensual' o 'min:N'."""
    t = unicodedata.normalize("NFC", frase)
    s, quita = plano(t), []

    def busca(patron, desde=0):
        m = re.compile(_CORTE + patron + r"(?!\w)").search(s, desde)
        while m and any(a < m.end() and m.start() < b for a, b in quita):
            m = re.compile(_CORTE + patron + r"(?!\w)").search(s, m.end())
        if m:
            quita.append(m.span())
        return m

    rep, dia, hora = "", None, None
    m = busca(r"cada (" + _N + r") (minutos|horas)")
    if m:
        n = _n(m[1]) * (60 if m[2] == "horas" else 1)
        if not 5 <= n <= 1440:
            raise Fecha("Puedo repetirlo cada 5 minutos como mínimo y cada 24 horas como máximo.")
        return _limpia(t, quita), ahora + timedelta(minutes=n), f"min:{n}"
    # plazo desde ahora
    m = busca(r"(?:en|dentro de) (?:(?:(" + _N + r") (minutos?|min|horas?|dias?|semanas?|meses|mes))(?: y (media|cuarto|" + _N + r" minutos?))?|(media hora|un cuarto de hora|tres cuartos de hora|un rato))")
    if m:
        if m[4]:
            return _limpia(t, quita), ahora + timedelta(minutes={"m": 30, "u": 15, "t": 45}[m[4][0]] if m[4] != "un rato" else 30), ""
        n, u = _n(m[1]), m[2]
        extra = 0 if not m[3] else 30 if m[3] == "media" else 15 if m[3] == "cuarto" else _n(m[3].rsplit(" ", 1)[0])
        if n == 0:
            raise Fecha("Ese plazo es cero.")
        if u.startswith("min"):
            return _limpia(t, quita), ahora + timedelta(minutes=n), ""
        if u.startswith("hora"):
            return _limpia(t, quita), ahora + timedelta(hours=n, minutes=extra), ""
        dia = ahora.date() + timedelta(days=n * (7 if u.startswith("sem") else 1)) if not u.startswith("mes") else _mas_meses(ahora, n).date()
    # repetición
    if busca(r"(?:(?:de )?lunes a viernes|(?:todos los|cada) dias? (?:laborables?|habiles|habil)|entre semana)"):
        rep = "laborables"
    elif busca(r"(?:todos los dias|cada dia|a diario|diariamente|todas las (?=mananas|tardes|noches))"):
        rep = "diario"
    else:
        m = busca(r"(?:todos los|cada) (" + _DIA + ")")
        if m:
            rep, dia = "semanal", _semana(ahora, DIAS.index(m[1]))
        else:
            m = busca(r"(?:el (?:dia )?)?(\d{1,2}) de cada mes") or busca(r"(?:todos los meses|cada mes) el (?:dia )?(\d{1,2})")
            if m:
                rep, dia = "mensual", _del_mes(ahora, int(m[1]))
    # día
    explicito = dia is not None
    if dia is None:
        m = busca(r"(?:el (?:" + _DIA + r" )?(?:dia )?)?(\d{1,2}|primero|" + _N + r") de " + _MES + r"(?: (?:de |del )?(\d{4}))?")
        if m:
            d, mes = 1 if m[1] == "primero" else _n(m[1]), 9 if m[2] == "setiembre" else MESES.index(m[2]) + 1
            try:
                dia = datetime(int(m[3]) if m[3] else ahora.year, mes, d).date()
                if not m[3] and dia < ahora.date():
                    dia = dia.replace(year=ahora.year + 1)
            except ValueError:
                raise Fecha(f"El {d} de {MESES[mes - 1]} no existe.")
            explicito = True
    if dia is None and busca(r"pasado manana"):
        dia, explicito = ahora.date() + timedelta(days=2), True
    if dia is None:                       # «de la mañana» es hora; «lo de mañana» es parte del texto
        m = busca(r"(?<!de la )(?<!por la )(?<!en la )(?<!de )(?<!esta )(?<!cada )manana")
        if m:
            dia, explicito = ahora.date() + timedelta(days=1), True
    if dia is None:
        m = busca(r"(?:(?:el|este) )?(?:proximo )?(?<!de )(?<!del )(" + _DIA + r")(?: que viene| proximo)?")
        if m:
            dia, explicito = _semana(ahora, DIAS.index(m[1])), True
    hoy = dia is None and bool(busca(r"hoy(?: mismo)?"))
    # hora
    parte = r"(?: ?(?:en punto))?(?:,? (?:de|por|en) la (manana|tarde|noche|madrugada)| ?(a\.? ?m\b\.?|p\.? ?m\b\.?)| del (mediodia))?"
    m = busca(r"(?:a|para|como a) ?las? (\d{1,2})[:.h](\d{2})" + parte) or busca(r"(\d{1,2}):(\d{2})" + parte)
    if m:
        hora = (int(m[1]), int(m[2]), m[3] or m[4] or m[5])
    if hora is None:
        m = busca(r"(?:(?:a|al) )?(?:un )?(cuarto|" + _N + r")(?: minutos)? para las? (" + _N + ")" + parte)
        if m:
            menos = 15 if m[1] == "cuarto" else _n(m[1])
            h = _n(m[2])
            hora = ((h - 1) or 12, 60 - menos, m[3] or m[4] or m[5])
    if hora is None:
        m = busca(r"(?:a|para|como a) las? (" + _N + r")(?: y (media|cuarto|" + _N + r"))?" + parte) or busca(r"(" + _N + r")()(?: ?(?:horas en punto|en punto))?(?: (?:de) la (manana|tarde|noche|madrugada)| ?(a\.? ?m\b\.?|p\.? ?m\b\.?))()")
        if m:
            mi = 0 if not m[2] else 30 if m[2] == "media" else 15 if m[2] == "cuarto" else _n(m[2])
            hora = (_n(m[1]), mi, m[3] or m[4] or m[5])
    fija = False
    if hora is None:
        for patron, h in ((r"(?:al|a) (?:medio ?dia)", 12), (r"a (?:la )?media ?noche", 0), (r"(?:(?:de|por|en) la|esta|la|las|a la) (?:noches?)", 19), (r"(?:(?:de|por|en) la|esta|la|las|a la) (?:tardes?)", 15), (r"(?:(?:de|por|en) la|la|las|a la) (?:mananas?)", 8)):
            if busca(patron):
                hora, fija = (h, 0, ""), True
                if h == 0:                # la medianoche de hoy es el comienzo de mañana
                    dia = (dia or ahora.date()) + timedelta(days=1) if not explicito or dia == ahora.date() else dia
                    explicito = True
                break
    if hora is None and dia is None and not hoy and not rep:
        return _limpia(t, []), None, ""
    if hora is None:
        if hoy:
            raise Fecha("¿A qué hora de hoy?")
        hora, fija = (8, 0, ""), True     # con día y sin hora: 8 de la mañana, y se dice al confirmar
    h, mi, p = hora
    if h > 24 or mi > 59 or h == 24 and mi:
        raise Fecha(f"Las {h}:{mi:02d} no es una hora válida.")
    p = (p or "").replace(".", "").replace(" ", "")
    if h > 12 or fija or h == 0:
        h %= 24
        candidatas = [h]
    elif p in ("pm", "tarde", "mediodia"):
        candidatas = [h % 12 + 12]
    elif p == "noche":
        candidatas = [0 if h == 12 else h + 12 if h >= 6 else h]
    elif p in ("am", "manana", "madrugada"):
        candidatas = [h % 12]
    elif dia is None and not rep:         # sin más datos, la próxima vez que el reloj marque esa hora de día
        candidatas = [h + 12] if h < 6 else [12] if h == 12 else [h, h + 12]
    else:
        candidatas = [h + 12 if h < 6 else h]
    base = dia or ahora.date()
    for k in candidatas:
        c = datetime.combine(base, datetime.min.time()).replace(hour=k, minute=mi)
        if c > ahora:
            break
    else:
        c = datetime.combine(base, datetime.min.time()).replace(hour=candidatas[0], minute=mi)
        if rep:
            c = siguiente(c, rep, ahora)
        elif explicito and dia.weekday() == ahora.weekday() and dia == ahora.date():
            c += timedelta(days=7)        # «el lunes a las 8» dicho el lunes a las 10
        elif hoy or explicito:
            raise Fecha("Esa hora ya pasó.")
        else:
            c += timedelta(days=1)
    if rep == "laborables" and c.weekday() > 4:
        c = siguiente(c, rep, ahora)
    return _limpia(t, quita), c, rep


def _limpia(t, quita):
    for a, b in sorted(quita, reverse=True):
        t = t[:a] + " " + t[b:]
    t = re.sub(r"\s+([,.;:])", r"\1", re.sub(r"\s+", " ", t)).strip(" ,.;:¿?¡!")
    t = re.sub(r"^(?:(?:que|de|para)\s+)+(?=\w)|\s+(?:a|el|para|de|y)$", "", t, flags=re.I).strip(" ,.;:")
    return t[:1].upper() + t[1:]


def _semana(ahora, d):
    return ahora.date() + timedelta(days=(d - ahora.weekday()) % 7)


def _del_mes(ahora, d):
    if not 1 <= d <= 31:
        raise Fecha(f"El día {d} no existe.")
    f = ahora.date().replace(day=min(d, calendar.monthrange(ahora.year, ahora.month)[1]))
    return f if f >= ahora.date() else _mas_meses(datetime.combine(f, datetime.min.time()), 1, d).date()


def _mas_meses(c, n, d=None):
    a, m = divmod(c.year * 12 + c.month - 1 + n, 12)
    return c.replace(year=a, month=m + 1, day=min(d or c.day, calendar.monthrange(a, m + 1)[1]))


def siguiente(c, rep, ahora, dia=None):
    """Próxima vez posterior a ahora. Lo que se perdió con la PC apagada no se acumula."""
    if rep.startswith("min:"):
        p = timedelta(minutes=int(rep[4:]))
        return c + p * (max(0, (ahora - c) // p) + 1)
    while c <= ahora or rep == "laborables" and c.weekday() > 4:
        c = _mas_meses(c, 1, dia) if rep == "mensual" else c + timedelta(days=7 if rep == "semanal" else 1)
    return c


def en_palabras(c: datetime, ahora: datetime, rep="") -> str:
    if idioma.EN:
        return idioma.en_palabras(c, ahora, rep)
    h = f"{(c.hour - 1) % 12 + 1}:{c.minute:02d}"
    p = "de la madrugada" if c.hour < 5 else "de la mañana" if c.hour < 12 else "del mediodía" if c.hour == 12 else "de la tarde" if c.hour < 19 else "de la noche"
    hora = f"a la{'' if c.hour % 12 == 1 else 's'} {h} {p}"
    n = (c.date() - ahora.date()).days
    dia = "hoy" if n == 0 else f"mañana, {DIAS_V[c.weekday()]} {c.day}," if n == 1 else "ayer" if n == -1 else f"el {DIAS_V[c.weekday()]} {c.day} de {MESES[c.month - 1]}" + (f" de {c.year}" if c.year != ahora.year else "")
    if rep.startswith("min:"):
        return f"cada {rep[4:]} minutos, el primero {hora}"
    cada = {"diario": "todos los días", "laborables": "de lunes a viernes", "semanal": f"todos los {DIAS_V[c.weekday()]}" + ("s" if c.weekday() > 4 else ""), "mensual": f"el {c.day} de cada mes"}.get(rep)
    return f"{cada} {hora}, desde {dia.rstrip(',')}" if cada else f"{dia} {hora}"


class Almacen:
    def __init__(self, archivo: Path):
        self.f, self.l, self.aviso = archivo, [], ""
        try:
            self.l = json.loads(archivo.read_text(encoding="utf8"))
            assert isinstance(self.l, list) and all(datetime.fromisoformat(r["cuando"]) and r["id"] and "texto" in r for r in self.l)
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError, AssertionError):
            self.l = []
            copia = archivo.with_name(f"{archivo.stem}_ilegible_{datetime.now():%Y%m%d_%H%M%S}.json")
            os.replace(archivo, copia)
            self.aviso = f"No pude leer los recordatorios. Conservé el archivo como {copia.name}."

    def _guardar(self):
        """Escribe y vuelve a leer: lo que se confirma es lo que quedó en el disco."""
        t = self.f.with_suffix(".tmp")
        t.write_text(json.dumps(self.l, ensure_ascii=False, indent=1), encoding="utf8")
        os.replace(t, self.f)
        self.l = json.loads(self.f.read_text(encoding="utf8"))

    def crear(self, texto, cuando, rep=""):
        n = max((r["id"] for r in self.l), default=0) + 1
        self.l.append({"id": n, "texto": texto or idioma.tr("Aviso"), "cuando": cuando.isoformat(timespec="seconds"), "repite": rep, "dia": cuando.day, "estado": "pendiente", "avisos": 0})
        self._guardar()
        return self.leer(n)

    def leer(self, n):
        return next((r for r in self.l if r["id"] == n), None)

    def pendientes(self):
        return sorted((r for r in self.l if r["estado"] == "pendiente"), key=lambda r: r["cuando"])

    def buscar(self, t):
        from acciones.sistema import simple
        q = [w for w in simple(t).split() if len(w) > 2]
        return [r for r in self.pendientes() if q and all(w in simple(r["texto"]) for w in q)]

    def vencidos(self, ahora):
        """Los que toca avisar: hasta tres veces, con cinco minutos entre avisos."""
        return [r for r in self.pendientes() if datetime.fromisoformat(r.get("otra") or r["cuando"]) <= ahora and r["avisos"] < 3]

    def avisado(self, n, ahora):
        r = self.leer(n)
        r["avisos"] += 1
        r["otra"] = (ahora + timedelta(minutes=5)).isoformat(timespec="seconds")
        self._guardar()

    def hecho(self, n, ahora):
        r = self.leer(n)
        if r and r["estado"] == "pendiente":
            if r["repite"]:
                c = siguiente(datetime.fromisoformat(r.pop("base", None) or r["cuando"]), r["repite"], ahora, r["dia"])
                r.update(cuando=c.isoformat(timespec="seconds"), avisos=0, otra="")
            else:
                r["estado"] = "hecho"
            self._recorta()
            self._guardar()

    def posponer(self, n, cuando):
        r = self.leer(n)
        if r["repite"]:
            r.setdefault("base", r["cuando"])     # la serie conserva su hora
        r.update(cuando=cuando.isoformat(timespec="seconds"), avisos=0, otra="", estado="pendiente")
        self._guardar()
        return self.leer(n)

    def cancelar(self, ns):
        for r in self.l:
            if r["id"] in ns:
                r["estado"] = "cancelado"
        self._guardar()

    def recuperar(self, ns):
        for r in self.l:
            if r["id"] in ns:
                r["estado"] = "pendiente"
        self._guardar()

    def _recorta(self):
        viejos = [r for r in self.l if r["estado"] != "pendiente"][:-100]
        self.l = [r for r in self.l if r not in viejos]
