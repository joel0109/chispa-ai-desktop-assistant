"""Conversor de unidades local: «210 kg/cm2 a MPa»."""
import re

G = 9.80665
FACTOR = {
    "fuerza": {"n": 1, "kn": 1e3, "kg": G, "kgf": G, "t": G * 1e3, "ton": G * 1e3, "tonf": G * 1e3, "lb": 4.4482216152605, "lbf": 4.4482216152605, "kip": 4448.2216152605},
    "longitud": {"mm": .001, "cm": .01, "m": 1, "km": 1e3, "in": .0254, "plg": .0254, "pulg": .0254, "ft": .3048, "pie": .3048, "pies": .3048, "yd": .9144},
    "área": {"mm2": 1e-6, "cm2": 1e-4, "m2": 1, "ha": 1e4, "in2": .0254 ** 2, "ft2": .3048 ** 2, "km2": 1e6},
    "volumen": {"cm3": 1e-6, "l": 1e-3, "lt": 1e-3, "m3": 1, "gal": 3.785411784e-3, "ft3": .3048 ** 3, "yd3": .9144 ** 3},
    "caudal": {"l/s": 1e-3, "lps": 1e-3, "m3/s": 1, "gpm": 6.30901964e-5, "m3/h": 1 / 3600},
    "presión": {"pa": 1, "kpa": 1e3, "mpa": 1e6, "kg/cm2": G * 1e4, "kgf/cm2": G * 1e4, "kg/m2": G, "kgf/m2": G, "t/m2": G * 1e3, "ton/m2": G * 1e3,
                "psi": 6894.757293168, "ksi": 6894757.293168, "psf": 47.88025898, "ksf": 47880.25898, "bar": 1e5, "mca": 9806.65, "kn/m2": 1e3},
    "momento": {"kn-m": 1e3, "t-m": G * 1e3, "ton-m": G * 1e3, "kg-m": G, "kg-cm": G / 100, "kip-ft": 1355.8179483314, "lb-ft": 1.3558179483314, "kip-in": 112.98482902762},
    "peso específico": {"kn/m3": 1e3, "kg/m3": G, "t/m3": G * 1e3, "pcf": 157.08746385},
    "carga lineal": {"kn/m": 1e3, "kg/m": G, "t/m": G * 1e3, "ton/m": G * 1e3, "lb/ft": 14.593902937, "plf": 14.593902937, "kip/ft": 14593.902937},
}
NUM = r"-?\d[\d,]*(?:\.\d+)?"
UN = r"[a-zA-Z][\w²³^/·*\-]*"


HABLADO = [(r"kilo ?newtons?", "kN"), (r"mega ?pascal(?:es)?", "MPa"), (r"kilo ?pascal(?:es)?", "kPa"), (r"pascal(?:es)?", "Pa"),
           (r"kil[oó](?:gramo)?s?[ -]?fuerza", "kgf"), (r"kilogramos?|kilos?", "kg"), (r"toneladas?", "t"), (r"newtons?", "N"), (r"libras?", "lb"),
           (r"kil[oó]metros?", "km"), (r"cent[ií]metros?", "cm"), (r"mil[ií]metros?", "mm"), (r"metros?", "m"), (r"pulgadas?", "in"), (r"pies?", "ft"),
           (r"kilometers?", "km"), (r"centimeters?", "cm"), (r"millimeters?", "mm"), (r"meters?", "m"), (r"inch(?:es)?", "in"), (r"feet|foot", "ft"), (r"yards?", "yd"),
           (r"pounds?", "lb"), (r"kilograms?", "kg"), (r"(?:metric )?tons?|tonnes?", "t"), (r"gallons?", "gal"), (r"lit(?:er|re)s?", "l"), (r"hectares?", "ha"), (r"hect[aá]reas?", "ha"), (r"galones?|gal[oó]n", "gal"), (r"litros?", "l"), (r"segundos?", "s"), (r"horas?", "h")]


def hablado(t):
    """Unidades dichas con palabras, escritas como las espera «convertir»: «toneladas metro» es «t-m»."""
    t = re.sub(r"\b(square|cubic) (\w+)", lambda m: f"{m[2]} {'cuadrados' if m[1].lower() == 'square' else 'cubicos'}", t, flags=re.I)
    for a, b in HABLADO:
        t = re.sub(rf"\b(?:{a})\b", b, t, flags=re.I)
    u = "(?:" + "|".join({b for _, b in HABLADO}) + ")"
    t = re.sub(r" cuadrad[oa]s?\b", "2", re.sub(r" c[uú]bic[oa]s?\b", "3", t, flags=re.I), flags=re.I)
    t = re.sub(rf"\b({u}[23]?) (?:por|per) ({u}[23]?)\b", r"\1/\2", t)
    return re.sub(rf"\b(kN|N|kgf|kg|t|lb) (m|cm|ft|in)\b", r"\1-\2", t).rstrip(" .?")


def _u(u):
    return re.sub(r"[·*]", "-", u.lower().replace("²", "2").replace("³", "3").replace("^", "")).strip("-")


def convertir(t: str) -> str | None:
    for x in (t, hablado(t)):
        m = re.search(rf"({NUM})\s*({UN})\s+(?:a|en|to|in|into)\s+({UN})\s*\??$", x.strip(), re.I)
        if not m:
            continue
        a, b = _u(m[2]), _u(m[3])
        for f in FACTOR.values():
            if a in f and b in f:
                r = float(m[1].replace(",", "")) * f[a] / f[b]
                return f"{m[1]} {m[2]} = {r:,.0f} {m[3]}" if abs(r) >= 1e5 else f"{m[1]} {m[2]} = {r:,.5g} {m[3]}"
    return None
