"""Micrófono de 16 kHz con cancelación de eco de Windows (Voice Capture DSP, mfwmaaec.dll).

El componente toma a la vez el micrófono y lo que suena por los altavoces predeterminados y entrega la voz sin ese sonido.
No instala nada ni guarda audio. Si no arranca, el oído usa el micrófono directo y no se escucha mientras el compañero habla.
"""
from __future__ import annotations
import ctypes as C
import time
import uuid
from ctypes import wintypes as W

import numpy as np

HZ = 16000
P, HR = C.c_void_p, C.c_long
ole = C.OleDLL("ole32")


class GUID(C.Structure):
    _fields_ = [("b", C.c_ubyte * 16)]

    def __init__(self, t):
        super().__init__((C.c_ubyte * 16)(*uuid.UUID(t).bytes_le))


class CLAVE(C.Structure):
    _fields_ = [("f", GUID), ("pid", W.DWORD)]


class VALOR(C.Structure):
    _fields_ = [("vt", W.USHORT), ("r", W.USHORT * 3), ("v", C.c_longlong), ("x", C.c_longlong)]


class ONDA(C.Structure):
    _pack_ = 1
    _fields_ = [("tag", W.WORD), ("canales", W.WORD), ("hz", W.DWORD), ("bps", W.DWORD), ("alin", W.WORD), ("bits", W.WORD), ("cb", W.WORD)]


class TIPO(C.Structure):
    _fields_ = [("mayor", GUID), ("sub", GUID), ("fijo", W.BOOL), ("comp", W.BOOL), ("muestra", W.ULONG), ("formato", GUID),
                ("unk", P), ("cb", W.ULONG), ("pb", P)]


class SALIDA(C.Structure):
    _fields_ = [("buf", P), ("estado", W.DWORD), ("t", C.c_longlong), ("dura", C.c_longlong)]


class Bufer:
    """IMediaBuffer mínimo: memoria donde el componente deja el audio."""
    def __init__(self, n):
        self.n, self.largo, self.datos = n, 0, C.create_string_buffer(n)
        q = C.WINFUNCTYPE(HR, P, P, C.POINTER(P))
        r = C.WINFUNCTYPE(W.ULONG, P)
        s = C.WINFUNCTYPE(HR, P, W.DWORD)
        m = C.WINFUNCTYPE(HR, P, C.POINTER(W.DWORD))
        g = C.WINFUNCTYPE(HR, P, C.POINTER(P), C.POINTER(W.DWORD))
        self.f = [q(self._qi), r(lambda t: 1), r(lambda t: 1), s(self._fija), m(self._max), g(self._da)]
        self.tabla = (P * 6)(*[C.cast(x, P) for x in self.f])
        self.obj = P(C.addressof(self.tabla))
        self.ptr = C.addressof(self.obj)

    def _qi(self, t, iid, sale):
        sale[0] = t
        return 0

    def _fija(self, t, n):
        self.largo = n
        return 0

    def _max(self, t, p):
        p[0] = self.n
        return 0

    def _da(self, t, pb, pn):
        if pb:
            pb[0] = C.addressof(self.datos)
        if pn:
            pn[0] = self.largo
        return 0


def _llama(obj, i, tipos, *args):
    f = C.WINFUNCTYPE(HR, P, *tipos)(C.cast(obj, C.POINTER(C.POINTER(P)))[0][i])
    r = f(obj, *args)
    if r < 0:
        raise OSError(f"cancelación de eco: función {i}, código {r & 0xffffffff:08x}")
    return r


def _suelta(*objs):
    for x in objs:
        if x:
            C.WINFUNCTYPE(W.ULONG, P)(C.cast(x, C.POINTER(C.POINTER(P)))[0][2])(x)


def _cancelador(ajustes, entradas):
    """Componente de Windows listo para procesar, y su almacén de ajustes."""
    o, ps = P(), P()
    ole.CoCreateInstance(C.byref(GUID("745057c7-f353-4f2d-a7ee-58434477730e")), None, 1,
                         C.byref(GUID("d8ad0f58-5494-4102-97c5-ec798e59bcf4")), C.byref(o))
    try:
        _llama(o, 0, (P, P), C.byref(GUID("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99")), C.byref(ps))
        familia = GUID("6f52c567-0360-4bd2-9617-ccbf1421c939")
        for pid, vt, v in ajustes:
            _llama(ps, 6, (P, P), C.byref(CLAVE(familia, pid)), C.byref(VALOR(vt, (W.USHORT * 3)(), v, 0)))
        onda = ONDA(1, 1, HZ, HZ * 2, 2, 16, 0)
        t = TIPO(GUID("73647561-0000-0010-8000-00aa00389b71"), GUID("00000001-0000-0010-8000-00aa00389b71"), 1, 0, 2,
                 GUID("05589f81-c356-11ce-bf01-00aa0055595a"), None, C.sizeof(onda), C.addressof(onda))
        for k in range(entradas):
            _llama(o, 8, (W.DWORD, P, W.DWORD), k, C.byref(t), 0)
        _llama(o, 9, (W.DWORD, P, W.DWORD), 0, C.byref(t), 0)
        _llama(o, 18, ())
    except Exception:
        _suelta(ps, o)
        raise
    return o, ps


class PROP(C.Structure):
    _fields_ = [("cb", W.UINT), ("off", W.BOOL), ("cat", C.c_int), ("op", C.c_int)]


def predeterminado(altavoz) -> str:
    """Identificador del altavoz o micrófono que Windows usa ahora."""
    e, d, t = P(), P(), P()
    try:
        ole.CoCreateInstance(C.byref(GUID("BCDE0395-E52F-467C-8E3D-C4579291692E")), None, 23,
                             C.byref(GUID("A95664D2-9614-4F35-A746-DE8DB63617E6")), C.byref(e))
        _llama(e, 4, (C.c_int, C.c_int, P), 0 if altavoz else 1, 0, C.byref(d))
        _llama(d, 5, (P,), C.byref(t))
        return C.wstring_at(t.value)
    finally:
        if t:
            C.WINFUNCTYPE(None, P)(("CoTaskMemFree", C.WinDLL("ole32")))(t)
        _suelta(d, e)


class Flujo:
    """Micrófono predeterminado sin los efectos del controlador, o lo que suena por los altavoces."""
    def __init__(self, altavoz=False):
        self.altavoz, self.id = altavoz, predeterminado(altavoz)
        self.o = e, d, self.a, self.s = P(), P(), P(), P()
        try:
            ole.CoCreateInstance(C.byref(GUID("BCDE0395-E52F-467C-8E3D-C4579291692E")), None, 23,
                                 C.byref(GUID("A95664D2-9614-4F35-A746-DE8DB63617E6")), C.byref(e))
            _llama(e, 4, (C.c_int, C.c_int, P), 0 if altavoz else 1, 0, C.byref(d))
            _llama(d, 3, (P, W.DWORD, P, P), C.byref(GUID("726778CD-F60A-4EDA-82DE-E47610CD78AA")), 23, None, C.byref(self.a))
            if not altavoz:
                _llama(self.a, 16, (P,), C.byref(PROP(16, 0, 0, 1)))      # opción «raw»
            f = ONDA(1, 1, HZ, HZ * 2, 2, 16, 0)
            _llama(self.a, 3, (C.c_int, W.DWORD, C.c_longlong, C.c_longlong, P, P), 0, 0x88020000 if altavoz else 0x88000000,
                   5000000, 0, C.byref(f), None)
            _llama(self.a, 14, (P, P), C.byref(GUID("C8ADBD64-E71E-48A0-A4DE-185C395CD317")), C.byref(self.s))
            _llama(self.a, 10, ())
        except Exception:
            _suelta(*self.o[::-1])
            raise

    def lee(self):
        """[(momento en unidades de 100 ns, muestras)] pendientes."""
        r = []
        while True:
            n = W.UINT()
            _llama(self.s, 5, (P,), C.byref(n))
            if not n.value:
                return r
            b, q, marca, t = P(), W.UINT(), W.DWORD(), C.c_ulonglong()
            _llama(self.s, 3, (P, P, P, P, P), C.byref(b), C.byref(q), C.byref(marca), None, C.byref(t))
            x = np.zeros(q.value, np.int16) if marca.value & 2 else np.frombuffer(C.string_at(b.value, q.value * 2), np.int16).copy()
            _llama(self.s, 4, (W.UINT,), q.value)
            r.append((t.value, x))

    def cierra(self):
        try:
            _llama(self.a, 11, ())
        finally:
            _suelta(*self.o[::-1])


def _saca(o, b, s, e):
    """Lo que el componente tenga listo; None si nada."""
    b.largo = 0
    s.buf, s.estado = b.ptr, 0
    _llama(o, 22, (W.DWORD, W.DWORD, P, P), 0, 1, C.byref(s), C.byref(e))
    return np.frombuffer(b.datos.raw[:b.largo], dtype=np.int16).copy() if b.largo else None


def crudo(eco=True):
    """Como con_eco_cancelado, pero sin los efectos del controlador, que con un ventilador cerca aplastan también la voz.

    Aquí el programa abre micrófono y altavoz y los alinea por su hora; Windows solo resta el eco. «eco=False» es para pruebas.
    """
    try:
        ole.CoInitializeEx(None, 0)
    except OSError:
        pass
    T, abiertos = HZ // 100, []
    try:
        mic = Flujo()
        abiertos.append(mic)
        alt = Flujo(True)
        abiertos.append(alt)
        o, ps = _cancelador(((2, 3, 0), (3, 11, 0)), 2)
        try:
            pool, k = [Bufer(T * 2) for _ in range(64)], 0       # el componente puede retener los últimos
            sal, s, e = Bufer(HZ * 2), SALIDA(), W.DWORD()
            mira = time.time()
            t0, m, ini = None, np.zeros(0, np.int16), 0          # m empieza en la muestra ini desde t0
            r, sig, ultimo = np.zeros(HZ * 4, np.int16), None, time.time()     # r[i] es la muestra ini + i de los altavoces
            while True:
                for t, x in mic.lee():
                    t0 = t if t0 is None else t0
                    fuera = (t - t0) - (ini + len(m)) * 1e7 / HZ
                    if abs(fuera) > 5e5:                         # se perdió audio: se corrige la hora
                        t0 += fuera
                    m, ultimo = np.concatenate([m, x]), time.time()
                if time.time() - ultimo > 3:
                    raise RuntimeError("el micrófono no entrega audio")
                if time.time() - mira > 2:                       # p. ej. se conectó un Bluetooth
                    mira = time.time()
                    if any(predeterminado(f.altavoz) != f.id for f in abiertos):
                        raise RuntimeError("cambió el micrófono o el altavoz")
                for t, x in alt.lee() if t0 is not None else ():
                    i = int((t - t0) * HZ / 1e7)
                    i = sig if sig is not None and abs(i - sig) < HZ * .03 else i
                    sig = i + len(x)
                    a, b = max(i - ini, 0), min(sig - ini, len(r))
                    if b > a and eco:
                        r[a:b] = x[a - (i - ini):b - (i - ini)]
                while len(m) >= T * 4:                           # 30 ms de margen para que llegue lo del altavoz
                    for q, z in ((0, m), (1, r)):
                        b, k = pool[k % 64], k + 1
                        C.memmove(b.datos, z[:T].tobytes(), T * 2)
                        b.largo = T * 2
                        _llama(o, 21, (W.DWORD, P, W.DWORD, C.c_longlong, C.c_longlong), q, b.ptr, 6, int(ini * 1e7 / HZ), 100000)
                    m, ini = m[T:], ini + T
                    r[:-T], r[-T:] = r[T:].copy(), 0
                    while True:
                        x = _saca(o, sal, s, e)
                        if x is not None:
                            yield x
                        if not s.estado & 0x01000000:
                            break
                time.sleep(.01)
        finally:
            _llama(o, 19, ())
            _suelta(ps, o)
    finally:
        for f in abiertos:
            f.cierra()


def con_eco_cancelado():
    """Generador de trozos int16 de 16 kHz sin el sonido de los altavoces. Se usa entero en un mismo hilo."""
    try:
        ole.CoInitializeEx(None, 0)
    except OSError:
        pass
    o, ps = _cancelador(((2, 3, 0), (3, 11, 0xFFFF)), 0)         # el componente abre los dispositivos
    try:
        b, ultimo = Bufer(HZ * 2), time.time()
        s, e = SALIDA(), W.DWORD()
        while True:
            x = _saca(o, b, s, e)
            if x is not None:
                ultimo = time.time()
                yield x
            elif time.time() - ultimo > 3:
                raise RuntimeError("el micrófono no entrega audio")
            if not s.estado & 0x01000000:
                time.sleep(0.01)
    finally:
        _llama(o, 19, ())
        _suelta(ps, o)
