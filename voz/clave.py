"""Clave de ElevenLabs en el Administrador de credenciales de Windows.

Sin argumentos abre una ventana para que el usuario la escriba. La clave no se muestra, no se registra ni toca archivos.
"""
import ctypes
import re
import sys
from ctypes import wintypes

DESTINO = "companero-elevenlabs"
LARGO = 51          # lo dijo la propia API el 24-dic-2026
FORMA = re.compile(r"sk_[0-9a-zA-Z]{48}")          # lo que no tenga esta forma no se guarda ni se envía
adv = ctypes.WinDLL("advapi32", use_last_error=True)


class CRED(ctypes.Structure):
    _fields_ = [("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR), ("Comment", wintypes.LPWSTR),
                ("LastWritten", wintypes.FILETIME), ("Size", wintypes.DWORD), ("Blob", ctypes.c_void_p), ("Persist", wintypes.DWORD),
                ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p), ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR)]


def guardar(clave: str, destino: str = DESTINO) -> None:
    b = clave.encode("utf-16-le")
    m = ctypes.create_string_buffer(b, len(b))
    c = CRED(Type=1, TargetName=destino, Size=len(b), Blob=ctypes.cast(m, ctypes.c_void_p), Persist=2, UserName="elevenlabs")
    if not adv.CredWriteW(ctypes.byref(c), 0):
        raise ctypes.WinError(ctypes.get_last_error())


def leer(destino: str = DESTINO) -> str | None:
    p = ctypes.POINTER(CRED)()
    if not adv.CredReadW(destino, 1, 0, ctypes.byref(p)):
        return None
    try:
        return ctypes.string_at(p.contents.Blob, p.contents.Size).decode("utf-16-le")
    finally:
        adv.CredFree(p)


def borrar(destino: str = DESTINO) -> bool:
    return bool(adv.CredDeleteW(destino, 1, 0))


def ventana():
    from PySide6.QtWidgets import QApplication, QDialog, QLabel, QLineEdit, QPushButton, QVBoxLayout
    app = QApplication.instance() or QApplication(sys.argv[:1])
    d = QDialog()
    d.setWindowTitle("Clave de ElevenLabs")
    d.setMinimumWidth(460)
    c, e, b = QVBoxLayout(d), QLineEdit(), QPushButton("Guardar")
    t = QLabel("Pega aquí tu clave de ElevenLabs. Queda en el Administrador de credenciales de Windows; "
               "el asistente la usa solo para pedir la voz.")
    t.setWordWrap(True)
    e.setEchoMode(QLineEdit.EchoMode.Password)
    e.setPlaceholderText("sk_…")

    n = QLabel("")

    def cuenta(s):
        k = len(s.strip())
        n.setText("" if not k else f"{k} de {LARGO} caracteres" + ("" if k == LARGO else ": sobran" if k > LARGO else ": faltan"))
    e.textChanged.connect(cuenta)

    def ok():
        k = e.text().strip()
        if not FORMA.fullmatch(k):
            tenia = len(k)
            e.clear()
            t.setText(f"Eso no es una clave de ElevenLabs: tenía {tenia} caracteres; las suyas empiezan por sk_ y llevan {LARGO}, solo letras y números. "
                      "Se ve completa una sola vez, al crearla; si ya no la tienes, crea otra. No guardé nada.")
        else:
            guardar(k)
            e.clear()
            t.setText("Guardada. Ya puedes cerrar esta ventana.")
            b.setText("Cerrar")
            b.clicked.disconnect()
            b.clicked.connect(d.accept)
    b.clicked.connect(ok)
    for w in (t, e, n, b):
        c.addWidget(w)
    d.show()
    d.raise_()
    d.activateWindow()
    app.exec()


if __name__ == "__main__":
    if sys.argv[1:] == ["--hay"]:
        print("hay clave" if leer() else "no hay clave")
    elif sys.argv[1:] == ["--borrar"]:
        print("borrada" if borrar() else "no había clave")
    else:
        ventana()
