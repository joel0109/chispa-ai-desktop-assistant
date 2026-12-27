"""Bitácora de obra dictada. Lo dicho se guarda al instante y literal; lo ordenado se añade encima, sin tocarlo."""
import difflib
import os
import re
from datetime import datetime
from pathlib import Path

from acciones.recordatorios import NUM, plano
from acciones.sistema import simple
from idioma import EN, tr

SECCIONES = [tr(x) for x in ("Actividades", "Personal y equipo", "Materiales", "Mediciones", "Problemas", "Pendientes")]
PEDIDO = ("Ordena este dictado de una visita de obra en estas secciones, en este orden y solo las que tengan contenido: " + ", ".join(SECCIONES) + ". "
          "Cada sección empieza con una línea «### Nombre» y sigue con viñetas «- ». Reparte lo dicho y corrige la redacción y los términos técnicos mal transcritos, sin resumir, "
          "sin añadir datos, causas ni recomendaciones. Copia cada cifra tal como aparece, con su unidad; no conviertas ni sumes. No pongas la hora de cada apunte. "
          "Si algo no se entiende, déjalo como está y añade «(revisar)». Entrega solo las secciones, sin línea --- ni ACCION." + (" Escribe en inglés, sin traducir nombres propios." if EN else ""))
DICT, ORD = ("## Dictated", "## Organized") if EN else ("## Dictado", "## Ordenado")


def archivo(carpeta: Path, proyecto: str, dia: datetime) -> Path:
    n = re.sub(r"\s+", " ", re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", proyecto)).strip(" .")[:70]
    return carpeta / f"{n or tr('General')} {dia:%Y-%m-%d}.md"


def proyectos(carpeta: Path) -> list[str]:
    """Los que ya tienen bitácora, del más reciente al más antiguo."""
    fs = sorted(carpeta.glob("* ????-??-??.md"), key=lambda f: f.stem[-10:], reverse=True) if carpeta.is_dir() else []
    return list(dict.fromkeys(f.stem[:-11] for f in fs))


GENERICAS = set("de la el los las y en del para proyecto obra trabajo".split())


def _palabras(x):
    return [w for w in re.findall(r"[a-z0-9]+", x) if w not in GENERICAS and (len(w) > 2 or w.isdigit())]


def buscar_proyecto(s: str, lista: list[str]) -> list[str]:
    """Proyectos nombrados en la frase, los mejores empatados. Uno solo significa destino inequívoco."""
    dichas, puntos = _palabras(s), {}
    for n in lista:
        k = [p for p in _palabras(simple(n)) if p in dichas or (len(p) > 5 and difflib.get_close_matches(p, dichas, 1, .84))]
        if any(not p.isdigit() for p in k):
            puntos[n] = len(k)
    alto = max(puntos.values(), default=0)
    mejor = [n for n, v in puntos.items() if v == alto]
    entero = [n for n in mejor if simple(n).strip() in s]
    return entero if len(entero) == 1 else mejor


def _escribe(f: Path, t: str):
    p = f.with_suffix(".tmp")
    p.write_text(t, encoding="utf8", newline="\n")
    os.replace(p, f)


def anotar(carpeta: Path, proyecto: str, texto: str, ahora: datetime) -> Path:
    f = archivo(carpeta, proyecto, ahora)
    carpeta.mkdir(parents=True, exist_ok=True)
    t = f.read_text(encoding="utf8") if f.exists() else f"---\ntipo: bitacora de obra\nproyecto: \"{proyecto}\"\nfecha: {ahora:%Y-%m-%d}\n---\n# {proyecto}, {ahora:%d/%m/%Y}\n\n{DICT}\n"
    if DICT not in t:
        t = t.rstrip() + f"\n\n{DICT}\n"
    _escribe(f, t.rstrip() + f"\n- {ahora:%H:%M} {' '.join(texto.split())}\n")
    return f


def quitar_ultimo(f: Path) -> str:
    """Quita el último apunte y lo devuelve."""
    t = f.read_text(encoding="utf8").rstrip()
    a, _, u = t.rpartition("\n- ")
    if DICT not in a:
        return ""
    _escribe(f, a + "\n")
    return u


def dictado(f: Path) -> str:
    return f.read_text(encoding="utf8").rpartition(DICT)[2].strip()


def _cifras(t: str) -> set[str]:
    return {re.sub(r"(\.\d*?)0+$", r"\1", x.replace(",", ".")).rstrip(".").lstrip("0") or "0" for x in re.findall(r"\d+(?:[.,]\d+)*", t)}


def cotejar(original: str, ordenado: str):
    """(cifras que no se dictaron, cifras dictadas que faltan). Las horas de los apuntes no cuentan."""
    o = re.sub(r"(?m)^- \d\d:\d\d ", "", original)
    dichas = _cifras(o)
    en_letra = {str(NUM[w]) for w in re.findall(r"[a-z]+", plano(o)) if w in NUM and w not in ("un", "una", "uno")}
    en_letra |= {str(NUM[a] + NUM[b]) for a, b in re.findall(r"\b(treinta|cuarenta|cincuenta) y (\w+)", plano(o)) if b in NUM}
    puestas = _cifras(ordenado)
    return sorted(puestas - dichas - en_letra), sorted(dichas - puestas)


def limpiar(t: str) -> str:
    """Solo las secciones previstas; nada fuera de ellas."""
    m = re.search(r"(?m)^#+ ", t)
    t = re.sub(r"(?m)^#+ *", "### ", t[m.start():] if m else "")
    return t.replace("```", "").strip()


def guardar(f: Path, ordenado: str):
    t = f.read_text(encoding="utf8")
    a, _, d = t.rpartition(DICT)
    a = a.split(ORD)[0].rstrip()
    _escribe(f, f"{a}\n\n{ORD}\n\n{ordenado.strip()}\n\n{DICT}{d}")
