"""Acciones de Windows: programas, carpetas, web, volumen, medios, teclas, portapapeles y orden de Descargas."""
import ctypes
import difflib
import json
import os
import re
import subprocess
import time
import unicodedata
from ctypes import wintypes
from pathlib import Path

import psutil

from idioma import tr

u32 = ctypes.WinDLL("user32")
CASA = Path.home()
# Programas que nunca deben abrirse dos veces: si el proceso existe, se trae su ventana al frente.
UNICOS = {"etabs": "etabs.exe", "sap2000": "sap2000.exe", "safe": "safe.exe", "civil": "acad.exe", "autocad": "acad.exe",
          "mathcad": "mathcadprime.exe", "geo5": "geo5", "idea statica": "idea"}
APODOS = {"calculadora": "calculadora", "bloc de notas": "bloc de notas", "chrome": "google chrome", "navegador": "microsoft edge",
          "civil 3d": "civil 3d", "civil": "civil 3d", "explorador": "explorador de archivos", "whatsapp": "whatsapp"}
INGLES = {"calculadora": "calculator", "bloc de notas": "notepad", "explorador": "file explorer", "calculator": "calculadora", "notepad": "bloc de notas", "browser": "microsoft edge",
          "file explorer": "explorador de archivos", "explorer": "file explorer"}
CARPETAS = {"descargas": CASA / "Downloads", "documentos": CASA / "Documents", "escritorio": CASA / "Desktop",
            "imagenes": CASA / "Pictures", "videos": CASA / "Videos", "musica": CASA / "Music"}
TECLA = {"silenciar": 0xAD, "bajar": 0xAE, "subir": 0xAF, "siguiente": 0xB0, "anterior": 0xB1, "pausa": 0xB3}


def simple(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return re.sub(r"\s+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip(" .,¿?¡!")


# ---- programas ----
_apps: dict[str, str] = {}


def cargar_programas():
    """Menú Inicio: nombre -> identificador."""
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"],
                       capture_output=True, text=True, encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW, timeout=30)
    malos = re.compile(r"uninstall|desinstalar|readme|help|ayuda|manual|website", re.I)
    for d in json.loads(r.stdout or "[]"):
        if not malos.search(d["Name"]) and not d["AppID"].startswith("http"):
            _apps.setdefault(simple(d["Name"]), d["AppID"])


def buscar_programa(nombre: str):
    if not _apps:
        cargar_programas()
    n = simple(nombre)
    n = next((x for x in (n, APODOS.get(n), INGLES.get(n)) if x in _apps), APODOS.get(n, n))      # Windows puede estar en español o en inglés
    if n in _apps:
        return n
    con = sorted((k for k in _apps if re.search(rf"\b{re.escape(n)}\b", k)), key=len)
    if con:
        return con[0]
    p = difflib.get_close_matches(n, _apps, 1, .75)
    return p[0] if p else None


def _al_frente(proceso: str) -> bool | None:
    """True si se activó, False si corre sin ventana, None si no corre."""
    pids = {p.pid for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower().startswith(proceso)}
    if not pids:
        return None
    hallada = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def f(h, _):
        pid = wintypes.DWORD()
        u32.GetWindowThreadProcessId(wintypes.HWND(h), ctypes.byref(pid))
        if pid.value in pids and u32.IsWindowVisible(wintypes.HWND(h)) and u32.GetWindowTextLengthW(wintypes.HWND(h)):
            hallada.append(h)
        return True
    u32.EnumWindows(f, 0)
    if not hallada:
        return False
    al_frente(hallada[0])
    return True


def al_frente(h: int) -> bool:
    w = wintypes.HWND(h)
    if u32.IsIconic(w):
        u32.ShowWindow(w, 9)
    if not u32.SetForegroundWindow(w):
        u32.keybd_event(0, 0, 0, 0)          # Windows solo cede el primer plano a quien tuvo la última entrada
        u32.SetForegroundWindow(w)
    return bool(u32.GetForegroundWindow() == h)


EXE = {"civil": "acad.exe", "autocad": "acad.exe", "etabs": "etabs.exe", "sap2000": "sap2000.exe", "safe": "safe.exe", "mathcad": "mathcadprime.exe",
       "excel": "excel.exe", "word": "winword.exe", "powerpoint": "powerpnt.exe", "chrome": "chrome.exe", "edge": "msedge.exe"}


def situar(app: str, zona=None) -> str:
    """Trae el programa y lo coloca en zona (x, y, ancho, alto en píxeles). Si ya corre, solo mueve su ventana."""
    from acciones.pestanas import ventanas
    exe = next((e for k, e in EXE.items() if k in simple(app)), None)
    mia = lambda: next((v["hwnd"] for v in ventanas() if v["exe"] == exe), None) if exe else None
    h, dicho = mia(), ""
    if h is None:
        dicho = abrir(app)
        fin = time.monotonic() + 20
        while exe and zona and h is None and dicho.startswith("Abriendo") and time.monotonic() < fin:
            time.sleep(.5)
            h = mia()
    if h is None:
        return dicho
    al_frente(h)
    if zona:
        w = wintypes.HWND(h)
        if u32.IsZoomed(w):
            u32.ShowWindow(w, 9)
        u32.SetWindowPos(w, None, *zona, 0x0014)
    return f"{app}: en su lugar."


def abrir(nombre: str) -> str:
    n = buscar_programa(nombre)
    if not n:
        return f"No encuentro «{nombre}» en el menú Inicio."
    for clave, proc in UNICOS.items():
        if clave in n:
            v = _al_frente(proc)
            if v is not None:
                return f"{n.title()} ya estaba abierto; te lo traje al frente." if v else f"{n.title()} ya está corriendo; no abro otro."
    subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + _apps[n]])
    return f"Abriendo {n.title()}."


def carpeta(nombre: str) -> str:
    p = CARPETAS.get(simple(nombre)) or Path(os.path.expandvars(nombre.strip('" ')))
    if not p.is_absolute() or str(p).startswith("\\\\") or not p.is_dir():
        c = [d for d in (CASA / "Documents").glob("*") if d.is_dir()] + [d for d in (CASA / "Documents").glob("*/*") if d.is_dir()]
        n = simple(nombre)
        c = sorted((d for d in c if n and n in simple(d.name)), key=lambda d: len(d.name))
        if not c:
            return f"No encuentro la carpeta «{nombre}»."
        p = c[0]
    os.startfile(p)
    return f"Aquí está {p.name}."


def web(d: str) -> str:
    d = d.strip()
    if not re.match(r"https?://", d):
        if ":" in d:
            return "Esa dirección no la abro."
        d = "https://" + d if re.match(r"^[\w\-]+(\.[\w\-]+)+(/|$)", d) else "https://www.google.com/search?q=" + __import__("urllib.parse", fromlist=["x"]).quote(d)
    os.startfile(d)
    return "Va, lo abro en el navegador."


# ---- teclas y portapapeles ----
def tecla(*vk, veces=1):
    for _ in range(veces):
        for k in vk:
            u32.keybd_event(k, 0, 0, 0)
        for k in reversed(vk):
            u32.keybd_event(k, 0, 2, 0)


def volumen(que: str) -> str:
    q = simple(que)
    k = "silenciar" if re.search(r"silen|mute|calla", q) else "bajar" if "baj" in q else "subir"
    tecla(TECLA[k], veces=1 if k == "silenciar" else 5)
    return {"silenciar": "Listo, cambié el silencio.", "bajar": "Bajé el volumen.", "subir": "Subí el volumen."}[k]


def medios(que: str) -> str:
    q = simple(que)
    k = "siguiente" if "sig" in q else "anterior" if "ant" in q else "pausa"
    tecla(TECLA[k])
    return {"siguiente": "Siguiente.", "anterior": "La anterior.", "pausa": "Hecho."}[k]


def serie_portapapeles() -> int:
    return u32.GetClipboardSequenceNumber()


def copiar_seleccion():
    """Ctrl+C en la ventana activa. Solo se usa en Office, navegador, PDF y editores."""
    tecla(0x11, 0x43)


def tabla_limpia(t: str) -> str:
    """Celdas separadas por tabulador, sin espacios raros ni filas vacías; números sin separador de miles."""
    sale = []
    for l in t.replace("\u00a0", " ").replace("\r", "").split("\n"):
        if re.fullmatch(r"[\s|:\-]*", l):
            continue
        if "\t" in l:
            c = l.split("\t")
        elif l.count("|") >= 2:
            c = l.strip().strip("|").split("|")
        else:
            c = re.split(r"\s{2,}", l.strip())
        c = [re.sub(r"\s+", " ", x).strip() for x in c]
        sale.append("\t".join(x.replace(",", "") if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", x) else x for x in c))
    return "\n".join(sale)


# ---- Descargas ----
GRUPOS = {"PDF": ".pdf", "Planos": ".dwg .dxf .dwf .rvt .ifc .skp", "Hojas de cálculo": ".xlsx .xls .xlsm .csv", "Documentos": ".docx .doc .txt .md .pptx .ppt",
          "Imágenes": ".png .jpg .jpeg .webp .gif .bmp .heic .svg .tif", "Videos y audio": ".mp4 .mov .mkv .mp3 .wav .m4a", "Comprimidos": ".zip .rar .7z",
          "Instaladores": ".exe .msi .msix", "Modelos": ".edb .sdb .fdb .mcdx .gmk .gsl .rcnx .ideacon"}
GRUPOS = {tr(g): es for g, es in GRUPOS.items()}
DESTINO = {e: g for g, es in GRUPOS.items() for e in es.split()}


def plan_descargas(base: Path = CARPETAS["descargas"]) -> list[tuple[Path, Path]]:
    """Qué archivo sueltos irían a qué carpeta. No toca los de los últimos 10 minutos ni los que no reconoce."""
    ahora, plan = time.time(), []
    for f in base.iterdir():
        g = DESTINO.get(f.suffix.lower())
        if g and f.is_file() and ahora - max(f.stat().st_mtime, f.stat().st_ctime) > 600:
            plan.append((f, base / g / f.name))
    return plan


def mover(plan, registro: Path) -> tuple[int, int]:
    """Mueve sin sobrescribir y anota cada movimiento para poder deshacerlo."""
    hechos, saltados = [], 0
    for a, b in plan:
        i, d = 2, b
        while d.exists():
            d = b.with_stem(f"{b.stem} ({i})")
            i += 1
        try:
            d.parent.mkdir(exist_ok=True)
            os.rename(a, d)
            hechos.append([str(a), str(d)])
        except OSError:                      # abierto en otro programa
            saltados += 1
    if hechos:
        registro.write_text(json.dumps(hechos, ensure_ascii=False), encoding="utf8")
    return len(hechos), saltados


def deshacer(registro: Path) -> int:
    n = 0
    if registro.exists():
        for a, d in json.loads(registro.read_text(encoding="utf8")):
            if Path(d).exists() and not Path(a).exists():
                os.rename(d, a)
                n += 1
        registro.unlink()
    return n
