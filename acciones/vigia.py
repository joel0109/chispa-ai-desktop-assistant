"""Bitácora del día y guardián de errores. Todo queda en la PC; aquí no se envía nada."""
import ctypes
import json
import re
import time
from collections import defaultdict
from ctypes import wintypes
from pathlib import Path

import psutil

from vision.captura import ventana_en_uso

u32 = ctypes.WinDLL("user32")
NOMBRES = {"excel.exe": "Excel", "winword.exe": "Word", "acad.exe": "Civil 3D/AutoCAD", "etabs.exe": "ETABS", "safe.exe": "SAFE", "chrome.exe": "Chrome",
           "msedge.exe": "Edge", "claude.exe": "Claude", "explorer.exe": "Explorador", "code.exe": "VS Code", "winproj.exe": "Project", "mathcadprime.exe": "Mathcad"}
# Navegadores y mensajería: solo se cuenta el programa, no el título.
SIN_TITULO = re.compile(r"chrome|edge|firefox|brave|whatsapp|outlook|teams|telegram|claude|gemini")


class _Ultima(ctypes.Structure):
    _fields_ = [("cb", wintypes.UINT), ("t", wintypes.DWORD)]


def inactivo() -> float:
    u = _Ultima(8, 0)
    u32.GetLastInputInfo(ctypes.byref(u))
    return ((ctypes.windll.kernel32.GetTickCount() - u.t) & 0xFFFFFFFF) / 1000


def nombre(exe: str) -> str:
    return NOMBRES.get(exe, exe.removesuffix(".exe").title())


class Bitacora:
    def __init__(self, carpeta: Path):
        self.carpeta = carpeta
        carpeta.mkdir(exist_ok=True)
        self.dia, self.d, self.ultimo, self.guardado = "", {}, time.time(), 0.0

    def _abrir(self):
        hoy = time.strftime("%Y-%m-%d")
        if hoy != self.dia:
            self.dia = hoy
            self.d = self._leer(self.carpeta / f"{hoy}.json")

    @staticmethod
    def _leer(f: Path) -> dict:
        try:
            return json.loads(f.read_text(encoding="utf8"))
        except (OSError, ValueError):
            return {"tiempo": {}, "ultimo": ""}

    def anotar(self):
        """Se llama cada pocos segundos."""
        ah = time.time()
        paso, self.ultimo = min(ah - self.ultimo, 30), ah
        if inactivo() > 180:
            return
        v = ventana_en_uso()
        if not v or not v["exe"]:
            return
        self._abrir()
        doc = "" if SIN_TITULO.search(v["exe"]) else self._documento(v["titulo"])
        k = nombre(v["exe"]) + ("|" + doc if doc else "")
        self.d["tiempo"][k] = round(self.d["tiempo"].get(k, 0) + paso, 1)
        if doc:
            self.d["ultimo"] = f"{doc}, en {nombre(v['exe'])}"
        if ah - self.guardado > 60:
            self.guardar()

    @staticmethod
    def _documento(t: str) -> str:
        m = re.search(r"([^\\/\[\]|]+\.(?:xls[xmb]?|docx?|dwg|edb|sdb|fdb|mcdx|pdf|mpp|pptx?|py|csv|txt))\b", t, re.I)
        return m[1].strip(" -*") if m else ""

    def guardar(self):
        if self.dia:
            self.guardado = time.time()
            (self.carpeta / f"{self.dia}.json").write_text(json.dumps(self.d, ensure_ascii=False, indent=1), encoding="utf8")

    def resumen(self) -> tuple[str, str]:
        """Frase para decir y tabla para el panel."""
        self._abrir()
        prog = defaultdict(float)
        docs = defaultdict(float)
        for k, s in self.d["tiempo"].items():
            p, _, doc = k.partition("|")
            prog[p] += s
            if doc:
                docs[f"{doc}\t{p}"] += s
        if sum(prog.values()) < 60:
            return "Llevo menos de un minuto mirando; todavía no tengo tu día.", ""
        h = lambda s: f"{int(s // 3600)} h {int(s % 3600 // 60)} min" if s >= 3600 else f"{max(1, round(s / 60))} min"
        orden = sorted(prog.items(), key=lambda x: -x[1])
        frase = f"Hoy llevas {h(sum(prog.values()))} de trabajo activo; lo que más, {orden[0][0]} con {h(orden[0][1])}."
        filas = [f"{p}\t{h(s)}" for p, s in orden[:6]]
        if docs:
            filas += ["", "Archivo\tPrograma\tTiempo"] + [f"{k}\t{h(s)}" for k, s in sorted(docs.items(), key=lambda x: -x[1])[:6]]
        return frase, "Programa\tTiempo\n" + "\n".join(filas)

    def saludo(self) -> str:
        """Dónde se quedó el último día con registro."""
        hoy = time.strftime("%Y-%m-%d")
        for f in sorted(self.carpeta.glob("20*.json"), reverse=True):
            if f.stem < hoy:
                u = self._leer(f).get("ultimo")
                ayer = time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400))
                return f"{'Ayer' if f.stem == ayer else 'La última vez'} cerraste en {u}." if u else ""
        return ""


class Guardian:
    """Detecta cuadros de aviso nuevos por la clase de sus controles, sin leer su texto."""

    def __init__(self):
        self.vistos = set(self._avisos())

    def _avisos(self):
        sale = {}
        buf = ctypes.create_unicode_buffer(80)

        def clase(h):
            u32.GetClassNameW(wintypes.HWND(h), buf, 80)
            return buf.value

        def es_aviso(h):
            hijos = []

            @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            def g(c, _):
                hijos.append(clase(c))
                return len(hijos) < 9
            u32.EnumChildWindows(wintypes.HWND(h), g, 0)
            return 2 <= len(hijos) < 9 and "Button" in hijos and "Static" in hijos and set(hijos) <= {"Button", "Static"}

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def f(h, _):
            if u32.IsWindowVisible(wintypes.HWND(h)) and clase(h) == "#32770" and es_aviso(h):
                pid = wintypes.DWORD()
                u32.GetWindowThreadProcessId(wintypes.HWND(h), ctypes.byref(pid))
                sale[h] = pid.value
            return True
        u32.EnumWindows(f, 0)
        return sale

    def revisar(self):
        """(hwnd, programa) del primer aviso nuevo, o None."""
        ahora = self._avisos()
        nuevos = [h for h in ahora if h not in self.vistos]
        self.vistos = set(ahora)
        for h in nuevos:
            try:
                return h, nombre(psutil.Process(ahora[h]).name().lower())
            except psutil.Error:
                pass
        return None
