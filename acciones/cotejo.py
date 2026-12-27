"""Compara dos revisiones de una tabla exportada y comprueba si una carpeta de entrega cambió. Solo lee los originales."""
import csv
import hashlib
import io
import json
import os
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

TABLAS = (".xlsx", ".xlsm", ".csv")
FILAS = 200_000
UNIDAD = re.compile(r"^(?:[kM]?N|k?gf|kg|t(?:onf?)?|kips?|lbf?|[cm]?m|in|ft|[kMG]?Pa|psi|ksi|s(?:ec)?|rad|deg|°C?|C|F|%|g|Hz|cyc)(?:[23²³])?(?:[-·*/](?:[kM]?N|k?gf|t(?:onf?)?|kips?|lbf?|[cm]?m|in|ft|s(?:ec)?|rad|C|F)(?:[23²³])?)*$")
POSICION = re.compile(r"station|step|elev|location|\bloc\b|estaci|abscisa|progresiva|cota|nivel|paso", re.I)


# ---- tablas ----
def _celda(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
        return str(int(v))
    return str(v).strip()


def num(t):
    try:
        x = float(t)
        return x if x == x and abs(x) != float("inf") else None
    except ValueError:
        return None


def _hojas(p: Path):
    """{hoja: filas} y cuántas fórmulas no traen resultado guardado."""
    if p.suffix.lower() == ".csv":
        b = p.read_bytes()
        try:
            t = b.decode("utf-8-sig")
        except UnicodeDecodeError:
            t = b.decode("cp1252", "replace")
        try:
            d = csv.Sniffer().sniff(t[:4000], ",;\t|")
        except csv.Error:
            d = csv.excel
        return {"": [[_celda(c) for c in f] for f in csv.reader(io.StringIO(t), d)]}, 0
    import openpyxl
    val, form = (openpyxl.load_workbook(p, read_only=True, data_only=x) for x in (True, False))
    sale, vacias = {}, 0
    try:
        for h in val.worksheets:
            filas = []
            for a, b in zip(h.iter_rows(values_only=True), form[h.title].iter_rows(values_only=True)):
                vacias += sum(x is None and isinstance(y, str) and y.startswith("=") for x, y in zip(a, b))
                filas.append([_celda(c) for c in a])
                if len(filas) > FILAS:
                    raise ValueError(f"La hoja {h.title} pasa de {FILAS:,} filas.")
            sale[h.title] = filas
    finally:
        val.close()
        form.close()
    return sale, vacias


def _tabla(filas):
    """(columnas, unidades, filas). Salta el título «TABLE: …» de ETABS y SAFE y reconoce su fila de unidades."""
    filas = [f for f in filas if any(f)]
    i = next((i for i, f in enumerate(filas[:15]) if sum(map(bool, f)) > 1), None)
    if i is None:
        return [], {}, []
    col, vistos = [], Counter()
    for n, c in enumerate(filas[i]):
        c = c or (f"columna {n + 1}" if any(len(f) > n and f[n] for f in filas[i + 1:]) else "")
        vistos[c] += bool(c)
        col.append(f"{c} ({vistos[c]})" if vistos[c] > 1 else c)
    resto = filas[i + 1:]
    uni = {}
    if resto and all(not c or UNIDAD.match(c) for c in resto[0]) and any(resto[0]):
        uni = {c: u for c, u in zip(col, resto[0]) if c and u}
        resto = resto[1:]
    return [c for c in col if c], uni, [{c: (f[n] if n < len(f) else "") for n, c in enumerate(col) if c} for f in resto]


def _clave(col, a, b):
    """Las primeras columnas que bastan para distinguir cada fila en las dos revisiones. Nada si harían falta resultados."""
    k = []
    for c in col:
        if not POSICION.search(c) and any((x := num(f[c])) is not None and not x.is_integer() for f in a + b):
            return []
        k.append(c)
        if all(len({tuple(f[c] for c in k) for f in l}) == len(l) for l in (a, b)):
            return k
    return []


def comparar(p1: Path, p2: Path) -> dict:
    """p1 es la revisión anterior. cambios: (hoja, fila, columna, antes, ahora, % o None)."""
    (h1, v1), (h2, v2) = _hojas(p1), _hojas(p2)
    r = {"altas": [], "bajas": [], "cambios": [], "avisos": [], "claves": {}, "filas": 0}
    if v1 or v2:
        r["avisos"].append(f"{v1 + v2} fórmulas sin resultado guardado: abre y guarda el libro en Excel antes de comparar.")
    pares = [(next(iter(h1)), next(iter(h2)))] if len(h1) == len(h2) == 1 else [(h, h) for h in h1 if h in h2]
    if len(h1) > 1 or len(h2) > 1:
        r["avisos"] += [f"Hoja quitada: {h}." for h in h1 if h not in h2] + [f"Hoja nueva: {h}." for h in h2 if h not in h1]
    if not pares:
        raise ValueError("Los dos archivos no tienen ninguna hoja con el mismo nombre.")
    for x, y in pares:
        (c1, u1, a), (c2, u2, b) = _tabla(h1[x]), _tabla(h2[y])
        hoja = y if len(pares) > 1 else ""
        en = f" en {hoja}" if hoja else ""
        comunes = [c for c in c1 if c in c2]
        if not comunes:
            if c1 or c2:
                r["avisos"].append(f"Sin columnas en común{en}: no se comparó.")
            continue
        r["filas"] += len(b)
        for q, l in (("quitadas", [c for c in c1 if c not in c2]), ("nuevas", [c for c in c2 if c not in c1])):
            if l:
                r["avisos"].append(f"Columnas {q}{en}: {', '.join(l)}.")
        otra = [c for c in comunes if u1.get(c, "") != u2.get(c, "")]
        for c in otra:
            r["avisos"].append(f"Cambió la unidad de {c}{en}: {u1.get(c) or 'sin unidad'} → {u2.get(c) or 'sin unidad'}. No comparo esa columna.")
        ver = [c for c in comunes if c not in otra]
        k = _clave(ver, a, b)
        if not k:
            # Sin identificador fiable no se emparejan filas: solo las que están en una y no en la otra.
            f1, f2 = (Counter(tuple(f[c] for c in ver) for f in l) for l in (a, b))
            r["bajas"] += [(hoja, " · ".join(f)) for f in (f1 - f2).elements()]
            r["altas"] += [(hoja, " · ".join(f)) for f in (f2 - f1).elements()]
            r["avisos"].append(f"Ninguna columna identifica cada fila{en}: una fila modificada sale como quitada y nueva.")
            continue
        r["claves"][hoja] = k
        d1, d2 = ({tuple(f[c] for c in k): f for f in l} for l in (a, b))
        r["bajas"] += [(hoja, " · ".join(i)) for i in d1 if i not in d2]
        r["altas"] += [(hoja, " · ".join(i)) for i in d2 if i not in d1]
        for i, f in d1.items():
            g = d2.get(i)
            for c in ver if g else ():
                if f[c] == g[c]:
                    continue
                m, n = num(f[c]), num(g[c])
                if m is not None and n is not None and abs(m - n) <= 1e-9 * max(abs(m), abs(n)):
                    continue
                r["cambios"].append((hoja, " · ".join(i), c, f[c], g[c], (n - m) / abs(m) * 100 if m and n is not None else None))
    r["cambios"].sort(key=lambda c: -abs(c[5]) if c[5] is not None else -float("inf"))
    return r


def _pct(x):
    return "" if x is None else f" ({x:+.1f} %)"


def en_texto(r, maximo=12):
    l = list(r["avisos"])
    k = {" + ".join(v) for v in r["claves"].values()}
    if k:
        l.append("Filas emparejadas por: " + "; ".join(sorted(k)) + ".")
    for t, c in (("Cambios, de mayor a menor", [f"{h + ' · ' if h else ''}{f}, {c}: {a or 'vacío'} → {b or 'vacío'}{_pct(x)}" for h, f, c, a, b, x in r["cambios"]]),
                 ("Filas nuevas", [" · ".join(filter(None, x)) for x in r["altas"]]), ("Filas quitadas", [" · ".join(filter(None, x)) for x in r["bajas"]])):
        if c:
            l += ["", f"{t}: {len(c)}"] + ["· " + x for x in c[:maximo]] + ([f"… y {len(c) - maximo} más; «Copiar todo» las lleva a Excel."] if len(c) > maximo else [])
    return "\n".join(l).strip()


def para_excel(r):
    f = [("Tipo", "Hoja", "Fila", "Columna", "Antes", "Ahora", "%")]
    f += [("cambio", h, i, c, a, b, "" if x is None else f"{x:.4g}") for h, i, c, a, b, x in r["cambios"]]
    f += [("nueva", h, i, "", "", "", "") for h, i in r["altas"]] + [("quitada", h, i, "", "", "", "") for h, i in r["bajas"]]
    return "\n".join("\t".join(x) for x in f)


# ---- carpeta de entrega ----
SOBRA = re.compile(r"^~\$|\.(?:bak|dwl2?|sv\$|ac\$|tmp|log)$", re.I)
MAX_ARCHIVOS, MAX_BYTES = 3000, 8 * 2**30


def huellas(carpeta: Path) -> dict:
    """{ruta relativa: [tamaño, sha256]}. sha256 vacío si no se pudo leer o el archivo está solo en la nube."""
    lista = [Path(d) / n for d, _, fs in os.walk(carpeta) for n in fs if n.lower() not in ("thumbs.db", "desktop.ini")]
    if not lista:
        raise ValueError("La carpeta no tiene archivos.")
    est = {p: p.stat() for p in lista}
    if len(lista) > MAX_ARCHIVOS or sum(e.st_size for e in est.values()) > MAX_BYTES:
        raise ValueError(f"Son {len(lista):,} archivos y {sum(e.st_size for e in est.values()) / 2**30:.1f} GB. Suelta solo la carpeta de la entrega.")
    sale = {}
    for p, e in sorted(est.items()):
        h = ""
        if not getattr(e, "st_file_attributes", 0) & 0x400000:      # leer uno que está solo en la nube lo descargaría
            try:
                with p.open("rb") as f:
                    h = hashlib.file_digest(f, "sha256").hexdigest()
            except OSError:
                pass
        sale[p.relative_to(carpeta).as_posix()] = [e.st_size, h]
    return sale


def _registro(carpeta: Path, datos: Path) -> Path:
    return datos / hashlib.sha256(str(carpeta.resolve()).lower().encode()).hexdigest()[:16]


def anterior(carpeta: Path, datos: Path) -> dict | None:
    l = sorted(_registro(carpeta, datos).glob("*.json"))
    return json.loads(l[-1].read_text(encoding="utf8")) if l else None


def registrar(carpeta: Path, h: dict, datos: Path, ahora: datetime):
    """Cada registro es un archivo nuevo; los anteriores se conservan. No escribe nada en la carpeta de la entrega."""
    d = _registro(carpeta, datos)
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{ahora:%Y%m%d-%H%M%S-%f}.json"
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps({"carpeta": str(carpeta), "fecha": ahora.isoformat(timespec="seconds"), "archivos": h}, ensure_ascii=False, indent=1), encoding="utf8")
    os.replace(tmp, f)


def revisar(h: dict, antes: dict | None) -> dict:
    por = {}
    for n, (t, s) in h.items():
        if s and t:
            por.setdefault(s, []).append(n)
    r = {"Sin leer (abiertos en otro programa o solo en la nube)": [n for n, x in h.items() if not x[1]], "Vacíos": [n for n, x in h.items() if not x[0]],
         "Duplicados": [" = ".join(l) for l in por.values() if len(l) > 1], "Temporales o copias de respaldo": [n for n in h if SOBRA.search(n.rsplit("/", 1)[-1])]}
    if antes:
        v = antes["archivos"]
        faltan, nuevos = [n for n in v if n not in h], [n for n in h if n not in v]
        movidos = {n: m for n in faltan for m in nuevos if v[n][1] and v[n] == h[m]}
        r = {"Faltan": [n for n in faltan if n not in movidos], "Alterados": [n for n in h if n in v and (v[n][0] != h[n][0] or v[n][1] and h[n][1] and v[n][1] != h[n][1])],
             "Renombrados o movidos": [f"{a} → {b}" for a, b in movidos.items()], "Nuevos": [n for n in nuevos if n not in movidos.values()], **r}
    return {k: x for k, x in r.items() if x}
