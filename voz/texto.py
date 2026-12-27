"""Convierte la respuesta escrita en lo que conviene decir: sin tablas ni código, con unidades habladas y corto."""
import re

from idioma import EN, tr

UNIDADES = [
    (r"kg/cm(?:²|2)", "kilos por centímetro cuadrado"), (r"kgf/cm(?:²|2)", "kilos por centímetro cuadrado"),
    (r"kg/m(?:²|2)", "kilos por metro cuadrado"), (r"kg/m(?:³|3)", "kilos por metro cúbico"),
    (r"t/m(?:²|2)", "toneladas por metro cuadrado"), (r"cm(?:²|2)/cm", "centímetros cuadrados por centímetro"),
    (r"cm(?:²|2)/m", "centímetros cuadrados por metro"), (r"kN[·*\-]m", "kilonewton metro"),
    (r"(?:t|ton|tonf)[·*\-]m", "toneladas metro"), (r"kN/m", "kilonewton por metro"), (r"kN", "kilonewton"),
    (r"MPa", "megapascales"), (r"cm(?:²|2)", "centímetros cuadrados"), (r"m(?:²|2)", "metros cuadrados"),
    (r"m(?:³|3)", "metros cúbicos"), (r"mm", "milímetros"), (r"cm", "centímetros"), (r"kg", "kilos"),
    (r"m", "metros"), (r"t", "toneladas"),
]


class Frase(str):
    """Frase como se dice; «escrita» conserva cifras y símbolos para leerla (#4, 0.45 m)."""
    escrita = ""


UNITS = [
    (r"kgf?/cm(?:²|2)", "kilograms per square centimeter"), (r"kg/m(?:²|2)", "kilograms per square meter"), (r"kg/m(?:³|3)", "kilograms per cubic meter"),
    (r"t/m(?:²|2)", "tons per square meter"), (r"kN[·*\-]m", "kilonewton meters"), (r"kip[·*\-]ft", "kip feet"), (r"lb/ft(?:²|2)", "pounds per square foot"),
    (r"kN/m(?:²|2)", "kilonewtons per square meter"), (r"kN/m", "kilonewtons per meter"), (r"kN", "kilonewtons"), (r"MPa", "megapascals"), (r"kPa", "kilopascals"), (r"psi", "P S I"), (r"ksi", "K S I"),
    (r"cm(?:²|2)", "square centimeters"), (r"m(?:²|2)", "square meters"), (r"m(?:³|3)", "cubic meters"), (r"ft(?:²|2)", "square feet"), (r"km/h", "kilometers per hour"), (r"mph", "miles per hour"),
    (r"km", "kilometers"), (r"mm", "millimeters"), (r"cm", "centimeters"), (r"kg", "kilograms"), (r"ft", "feet"), (r"lb", "pounds"), (r"GB", "gigabytes"), (r"MB", "megabytes"), (r"m", "meters"),
]


def _speakable(t: str) -> str:
    """hablable, en inglés."""
    t = re.sub(r"#\s*(?=\d)", "number ", t)
    t = re.sub(r"[*_`#]", "", t)
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    for u, dicho in UNITS:
        t = re.sub(rf"(?<=\d)\s*{u}(?![\w²³/·])", " " + dicho, t)
    t = re.sub(r"(\d+)\.0+(?!\d)", r"\1", t)
    t = re.sub(r"(\d+)\.(\d+)", lambda m: f"{m[1]} point " + " ".join(m[2]), t)
    for a, b in ((r"±\s*", "plus or minus "), (r"(?<![\w)])\+\s*(?=\d)", "plus "), (r"[≤]", " less than or equal to "), (r"[≥]", " greater than or equal to "), (r"=", " equals "),
                 (r"%", " percent"), (r"°", " degrees"), (r"(?<=[A-Za-z])-(?=\d)", " "), (r"(?<=\d)-(?=\d)", " to "), (r"(?<![\w])-(?=\d)", "minus "), (r"(?<=\d)\s*[x×]\s*(?=\d)", " by "), (r"\s[>→]\s", ", ")):
        t = re.sub(a, b, t)
    return re.sub(r"\s+", " ", t).strip()


def hablable(t: str) -> str:
    """Pasa cifras, unidades y símbolos de ingeniería a como se dicen."""
    if EN:
        return _speakable(t)
    t = re.sub(r"#\s*(?=\d)", "número ", t)        # varilla #4
    t = re.sub(r"[*_`#]", "", t)
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    for u, dicho in UNIDADES:
        t = re.sub(rf"(?<=\d)\s*{u}(?![\w²³/·])", " " + dicho, t)
        if "/" in u or "²" in u:
            t = re.sub(rf"(?<!\w){u}(?![\w²³/·])", dicho, t)

    def decimal(m):
        if not m[2].strip("0"):
            return m[1]                      # 2.00 se lee «dos»
        ceros = len(m[2]) - len(m[2].lstrip("0"))
        resto = m[2][ceros:]
        return f"{m[1]} punto " + "cero " * ceros + resto
    t = re.sub(r"(\d+)\.(\d+)", decimal, t)
    t = re.sub(r"±\s*0(?!\d| punto)", "cero", t)
    t = re.sub(r"±\s*", "más o menos ", t)
    t = re.sub(r"(?<![\w)])\+\s*(?=\d)", "más ", t)
    for a, b in ((r"\bf'c\b", "efe prima ce"), (r"\bfy\b", "efe ye"), (r"φ", "fi "), (r"[≤]", " menor o igual que "),
                 (r"[≥]", " mayor o igual que "), (r"=", " igual a "), (r"%", " por ciento"), (r"°", " grados"),
                 (r"(?<=[A-Za-z])-(?=\d)", " "), (r"(?<=\d)-(?=\d)", " a "), (r"(?<![\w])-(?=\d)", "menos "),
                 (r"(?<=\d)\s*[x×]\s*(?=\d)", " por "), (r"\s[>→]\s", ", ")):
        t = re.sub(a, b, t)
    return re.sub(r"\s+", " ", t).strip()


def para_voz(t: str, palabras: int = 330, aviso: bool = True) -> list[str]:
    """Frases que se dicen. Lo que no se lee, y lo que va tras una línea «---», queda escrito al lado."""
    t, corte, _ = t.partition("\n---")
    resto = bool(corte or re.search(r"```|\t|\|.*\|", t))
    t = re.sub(r"```.*?(```|$)", " ", t, flags=re.S)
    t = "\n".join(l for l in t.splitlines() if "\t" not in l and l.count("|") < 2)
    t = re.sub(r"https?://\S+", "the link" if EN else "el enlace", t)
    sale, n = [], 0
    for f in re.split(r"(?<=[.!?…])\s+|\n+", t):
        e, f = re.sub(r"^#+\s+|[*`]", "", f).strip(), Frase(hablable(f))
        f.escrita = e
        if not re.search(r"\w", f):
            continue
        if n and n + len(f.split()) > palabras:
            resto = True
            break
        sale.append(f)
        n += len(f.split())
    if resto and aviso and not sale:      # solo había tabla o código: algo hay que decir
        sale.append(tr("Aquí la tienes escrita."))
    return sale


def completas(t: str) -> list[str]:
    """Frases ya terminadas de un texto que sigue llegando."""
    fines = [m.end() for m in re.finditer(r"[.!?…](?=\s)|\n", t)]
    return para_voz(t[:fines[-1]], aviso=False) if fines else []
