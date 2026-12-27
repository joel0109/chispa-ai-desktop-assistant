"""Ir a una pestaña o ventana por su nombre. En los programas de ingeniería solo se trae la ventana al frente."""
import ctypes
import difflib
import json
import os
import re
import subprocess
from ctypes import wintypes
from pathlib import Path

import psutil

from acciones.sistema import al_frente, simple

u32 = ctypes.WinDLL("user32")
CON_PESTANAS = re.compile(r"^(?:chrome|msedge|brave|firefox|opera|vivaldi|notepad|explorer|windowsterminal|excel)\.exe$")
FONDO = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Windows.UI.Core.CoreWindow"}
RUIDO = set("la el los las de del en a al mi pestana ventana donde esta".split())


def ventanas() -> list[dict]:
    sale, exes = [], {}

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def f(h, _):
        w = wintypes.HWND(h)
        t, c, pid, oculta = ctypes.create_unicode_buffer(300), ctypes.create_unicode_buffer(80), wintypes.DWORD(), wintypes.DWORD()
        u32.GetWindowTextW(w, t, 300)
        u32.GetClassNameW(w, c, 80)
        u32.GetWindowThreadProcessId(w, ctypes.byref(pid))
        ctypes.windll.dwmapi.DwmGetWindowAttribute(w, 14, ctypes.byref(oculta), 4)
        if u32.IsWindowVisible(w) and t.value and not oculta.value and c.value not in FONDO and pid.value != os.getpid():
            if pid.value not in exes:
                try:
                    exes[pid.value] = psutil.Process(pid.value).name().lower()
                except psutil.Error:
                    exes[pid.value] = ""
            sale.append({"hwnd": h, "nombre": t.value, "exe": exes[pid.value]})
        return True
    u32.EnumWindows(f, 0)
    return sale


def puntos(dicho: str, nombre: str, exe="") -> float:
    """Parecido de 0 a 1 entre lo pedido y el título."""
    d = [w for w in re.findall(r"\w+", simple(dicho)) if w not in RUIDO] or re.findall(r"\w+", simple(dicho))
    n = re.findall(r"\w+", simple(nombre)) + [exe.removesuffix(".exe")]
    if not d:
        return 0.0
    junto = "".join(n)
    s = [1.0 if w in n else .85 if len(w) > 3 and w in junto else max((difflib.SequenceMatcher(None, w, x).ratio() for x in n if abs(len(x) - len(w)) < 3), default=0) for w in d]
    s = [x if x >= .75 else 0 for x in s]
    return sum(s) / len(d) - .001 * len(n)


def ir(dicho: str) -> str | list[str]:
    """Va a la mejor coincidencia y dice cuál; si no hay, devuelve los nombres disponibles."""
    vs = ventanas()
    con = [v for v in vs if CON_PESTANAS.match(v["exe"])]
    p, tabs = None, []
    if con:
        p = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(Path(__file__).with_name("pestanas.ps1")), *(str(v["hwnd"]) for v in con)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            tabs = json.loads(p.stdout.readline().lstrip("\ufeff") or "[]")
        except ValueError:
            tabs = []
    try:
        ops = [(puntos(dicho, t["nombre"]) + .01, t["nombre"], t["hwnd"], t["n"]) for t in tabs] + [(puntos(dicho, v["nombre"], v["exe"]), v["nombre"], v["hwnd"], None) for v in vs]
        mejor = max(ops, default=(0, "", 0, None), key=lambda o: o[0])
        if mejor[0] < .6:
            return list(dict.fromkeys([t["nombre"] for t in tabs] + [v["nombre"] for v in vs]))
        if mejor[3] is not None:
            p.stdin.write(f"{mejor[3]}\n")
            p.stdin.flush()
            if "bien" not in (p.stdout.readline() or ""):
                return [t["nombre"] for t in tabs]
        al_frente(mejor[2])
        return mejor[1]
    finally:
        if p:
            p.stdin.close()
            try:
                p.wait(3)
            except subprocess.TimeoutExpired:
                p.kill()