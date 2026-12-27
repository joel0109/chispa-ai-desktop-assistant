"""Captura de una ventana con Windows Graphics Capture, en memoria y sin activarla."""
import ctypes
import io
import os
import sys
import types
from ctypes import wintypes

import psutil

u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.GetForegroundWindow.restype = wintypes.HWND
u32.GetAncestor.restype = wintypes.HWND
u32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
ESCRITORIO = {"Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Progman", "WorkerW", "XamlExplorerHostIslandWindow"}
LADO = 1560          # por encima, el servicio reduce la imagen y los puntos que devuelve dejarían de coincidir


def capturar(hwnd: int) -> bytes:
    """PNG de la ventana."""
    sys.modules.setdefault("cv2", types.ModuleType("cv2"))   # windows_capture lo importa solo para guardar archivos
    from PIL import Image
    from windows_capture import WindowsCapture
    cuadro = {}
    cap = WindowsCapture(window_hwnd=hwnd, cursor_capture=False, secondary_window=False)

    @cap.event
    def on_frame_arrived(frame, capture_control):
        try:
            cuadro["im"] = Image.fromarray(frame.frame_buffer[:, :, [2, 1, 0]].copy())
        finally:
            capture_control.stop()

    @cap.event
    def on_closed():
        pass

    cap.start()
    if "im" not in cuadro:
        raise RuntimeError("la ventana se cerró antes de entregar imagen")
    im = cuadro["im"]
    im.thumbnail((LADO, LADO))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def ventana_en_uso() -> dict | None:
    """Ventana de trabajo activa: hwnd, título, programa y rectángulo."""
    h = u32.GetForegroundWindow()
    h = int(u32.GetAncestor(h, 2) or h) if h else 0
    pid, clase, tit = wintypes.DWORD(), ctypes.create_unicode_buffer(80), ctypes.create_unicode_buffer(300)
    u32.GetWindowThreadProcessId(wintypes.HWND(h), ctypes.byref(pid))
    u32.GetClassNameW(wintypes.HWND(h), clase, 80)
    if not h or pid.value == os.getpid() or clase.value in ESCRITORIO:
        return None
    u32.GetWindowTextW(wintypes.HWND(h), tit, 300)
    try:
        exe = psutil.Process(pid.value).name().lower()
    except psutil.Error:
        exe = ""
    return {"hwnd": h, "titulo": tit.value or "(ventana sin título)", "exe": exe, "rect": marco(h)}     # el marco visible es lo que sale en la captura


def marco(hwnd):
    """Rectángulo visible de la ventana en píxeles físicos."""
    r = wintypes.RECT()
    if ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(hwnd), 9, ctypes.byref(r), ctypes.sizeof(r)):
        u32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def cambio(antes: bytes, ahora: bytes) -> float:
    """Parte de la imagen (0 a 1) que ya no es igual: si se desplazó la página, lo señalado quedó en otro sitio."""
    from PIL import Image, ImageChops
    a, b = (Image.open(io.BytesIO(x)).convert("L").resize((240, 240)).crop((0, 20, 240, 240)) for x in (antes, ahora))
    # sin la franja de arriba: la barra de título cambia de color al perder el foco
    h = ImageChops.difference(a, b).histogram()
    return sum(h[24:]) / 52800
