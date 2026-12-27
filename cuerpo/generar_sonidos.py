"""Genera los sonidos cortos del robot en cuerpo/sonidos. Volumen bajo a propósito."""
import wave
from pathlib import Path

import numpy as np

HZ = 44100
D = Path(__file__).with_name("sonidos")


def tono(f0, f1, s, a=1.0, caida=5.0):
    t = np.linspace(0, s, int(HZ * s), endpoint=False)
    f = np.geomspace(f0, f1, t.size)
    x = np.sin(2 * np.pi * np.cumsum(f) / HZ) + .25 * np.sin(4 * np.pi * np.cumsum(f) / HZ)
    return a * x * np.minimum(1, t / .006) * np.exp(-caida * t / s)


def guardar(n, *partes):
    """partes: (inicio en s, señal)."""
    x = np.zeros(int(HZ * max(i + len(p) / HZ for i, p in partes)) + 400)
    for i, p in partes:
        k = int(i * HZ)
        x[k:k + len(p)] += p
    x = x / np.abs(x).max() * .22
    with wave.open(str(D / f"{n}.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(HZ)
        w.writeframes((x * 32767).astype("<i2").tobytes())


D.mkdir(exist_ok=True)
guardar("clic", (0, tono(1500, 2100, .07)))
guardar("menu", (0, tono(620, 1240, .12, .8)), (.05, tono(930, 1860, .12, .6)))
guardar("escucha", (0, tono(700, 700, .10)), (.09, tono(1050, 1050, .16)))
guardar("escaner", (0, tono(260, 1500, .55, .7, 2.5)), (.12, tono(520, 3000, .45, .25, 3)))
guardar("exito", (0, tono(784, 784, .12)), (.09, tono(988, 988, .12)), (.18, tono(1319, 1319, .32)))
guardar("error", (0, tono(420, 330, .18)), (.15, tono(330, 240, .28)))
guardar("absorbe", (0, tono(1800, 220, .45, .8, 2.5)))
al = np.random.default_rng(7)
n = int(HZ * .55)                         # soplo de fragua: ruido suave que sube y se apaga
soplo = np.convolve(al.standard_normal(n), np.hanning(60) / 30, "same") * np.sin(np.linspace(0, np.pi, n)) ** 1.5
guardar("ignicion", (0, soplo), (.02, tono(110, 260, .45, .8, 3)))
for i, f in enumerate((523, 587, 659, 784, 880, 1047, 1175, 1319)):       # pentatónica: cualquier recorrido suena bien
    guardar(f"runa{i}", (0, tono(f * 2, f * 2, .11, .5, 7)), (0, tono(f * 5.4, f * 5.4, .05, .15, 8)))
guardar("martillo", (0, tono(1900, 1880, .35, .7, 8)), (0, tono(3170, 3150, .28, .4, 9)), (0, tono(190, 120, .12, .9, 6)))
print(sorted(p.name for p in D.glob("*.wav")))
