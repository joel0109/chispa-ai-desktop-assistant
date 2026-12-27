"""Comprobaciones compartidas: sesión de Windows bloqueada y frases que citan o suponen, que no son órdenes."""
import ctypes
import re

u32 = ctypes.WinDLL("user32")
u32.OpenInputDesktop.restype = ctypes.c_void_p
u32.CloseDesktop.argtypes = [ctypes.c_void_p]

CITA = re.compile(r"[«»“”\"]|\b(?:frase|texto|dijo|dice|dicen|decia|escribio|escrib[ea]|lee|leeme|traduce|traduceme|repite|dicta|significa)\b")
HIPOTESIS = re.compile(r"\bsi (?:te |yo )*(?:dijera|digo|pidiera|pido|dijese)|\b(?:que pasa(?:ria)?|que harias|imagina|supon(?:gamos)?|por ejemplo)\b|\b(?:hubiera|hubieras|abriera|abrieras|abririas|harias)\b")


def bloqueada() -> bool:
    h = u32.OpenInputDesktop(0, False, 0x0100)
    if h:
        u32.CloseDesktop(h)
    return not h
