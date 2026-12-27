"""Genera las piezas 3D de Chispa (piezas/*.bin). Las funciones comunes están en cuerpo/malla.py.

Solo se corre al cambiar la forma, desde la raíz: venv/Scripts/python.exe -X utf8 personajes/chispa/generar.py [pieza …]
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1] / "cuerpo"))
from malla import *


# ---------- colores de la hoja 1 ----------
CREMA, CLARA, TIBIA = hexa("#f4e6cd"), hexa("#fff7e6"), hexa("#d9b996")
CUERO, CUERO2, CUERO3 = hexa("#8a5c30"), hexa("#5e3b22"), hexa("#a9723c")
GUANTE, PUNO, PANT = hexa("#5f3829"), hexa("#93592f"), hexa("#4a4448")
BRONCE, ACERO, HIERRO = hexa("#c9964a"), hexa("#a9a49f"), hexa("#4d474c")
CUERNO, CUERNO2 = hexa("#84604a"), hexa("#4b3328")


def pelo(p, n, escala=1.0):
    """Crema con hebras finas en el sentido de caída."""
    c = pinta(len(p), CREMA)
    h = ruido(p * V(.42, .10, .42) * escala, 3)
    mezcla(c, .55 * paso(.55, .95, h), CLARA)
    mezcla(c, .22 * paso(.55, .95, 1 - h), TIBIA)
    return c


# ---------- cabeza: origen en el cuello, centro en (0,38,4) ----------
HC = V(0, 39, 4)
HR = V(47.5, 35, 36)


def base_cabeza(p):
    d = elip(p, HC, HR)
    d = une(d, elip(p, (0, 23, 12), (40, 23, 29)), 13)
    # Los dos mofletes pertenecen a la cabeza y reciben la misma boca proyectada.
    for x in (-10, 10):
        d = une(d, elip(p, (x, 29, 40), (12, 8.5, 10.5)), 3)
    d = une(d, elip(p, (0, 35, 38), (9, 8, 8)), 5)
    return d


def lista_cabeza():
    L = []
    # Tres mechones por mejilla, de 14 a 16 unidades; la cara interior queda lisa.
    for lado in (-1, 1):
        puntos = ((40, 49, 53, 43, 7), (42, 36, 57, 31, 8), (36, 24, 47, 13, 8)) if lado > 0 else ((40, 47, 54, 42, 7), (42, 33, 56, 26, 8), (35, 21, 45, 9, 7))
        for x, y, tx, ty, ra in puntos:
            for z in (-6, 9):
                L.append(((lado*x, y, z), (lado*tx, ty, z+1), ra))
        for x, y, tx, ty in ((9, 16, 9, -6), (20, 18, 21, 1)):
            L.append(((lado*x, y, 18), (lado*tx, ty, 22), 11))
    L.append(((0, 16, 18), (0, -13, 23), 14))
    for x in (-16, -6, 6, 16):
        L.append(((x, 66 - abs(x) * .25, 14), (x * 1.5, 78 - abs(x) * .4, 18), 7.5))
    return L


LC = lista_cabeza()


def cabeza(p):
    return mechones(p, base_cabeza(p), LC, 2.8, .8)


def color_cabeza(p, n):
    c = pinta(len(p), CREMA)
    mezcla(c, .06 * ruido(p * V(.12, .08, .12), 3), TIBIA)
    mezcla(c, .85 * paso(1.3, .45, largo((p - V(0, 28, 43)) / V(25, 12, 13))), CLARA)
    # luz de la llama en el copete
    ll = paso(1, .1, largo((p - V(0, 78, 16)) / V(22, 24, 24)))
    mezcla(c, .8 * ll, hexa("#ffd27a"))
    calienta(c, .30 * ll)
    return c, 0.0


# ---------- cuernos: origen en el centro de la cabeza ----------
def curva(pts, n=70):
    P = np.array(pts, float)
    P = np.concatenate([[2 * P[0] - P[1]], P, [2 * P[-1] - P[-2]]])
    out = []
    m = len(P) - 3
    for t in np.linspace(0, m, n):
        i = min(int(t), m - 1)
        u = t - i
        a, b, c, d = P[i:i + 4]
        out.append(.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3))
    return np.array(out, F)


# x, y, z, radio
CU = curva([(19, 27, 2, 14.0), (26, 47, -2, 13.6), (42, 57, -1, 12.6), (56, 46, 3, 11.0), (61, 30, 8, 9.2), (72, 24, 12, 7.2), (80, 34, 14, 4.6), (80, 50, 14, .5)])
SU = np.concatenate([[0], np.cumsum(largo(CU[1:, :3] - CU[:-1, :3]))])
LARGO = SU[-1]


def _cuerno(p):
    d, s = np.full(len(p), 1e3, F), np.zeros(len(p), F)
    for i in range(len(CU) - 1):
        a, b = CU[i, :3], CU[i + 1, :3]
        q = b - a
        t = np.clip(((p - a) @ q) / (q @ q), 0, 1)
        ss = SU[i] + t * (SU[i + 1] - SU[i])
        e = largo(p - a - t[:, None] * q) - (CU[i, 3] + t * (CU[i + 1, 3] - CU[i, 3]))
        m = e < d
        d, s = np.where(m, e, d), np.where(m, ss, s)
    return d, s


PASO_ANILLO = 12.0


def cuerno(p):
    d, s = _cuerno(p)
    f = (s / PASO_ANILLO) % 1
    vivo = paso(LARGO * .80, LARGO * .60, s)
    return d + vivo * (1.5 * np.exp(-((f - .5) / .11) ** 2) - .5 * np.sin(f * np.pi * 2 - 1.6))


def color_cuerno(p, n):
    _, s = _cuerno(p)
    f = (s / PASO_ANILLO) % 1
    c = pinta(len(p), CUERNO)
    mezcla(c, .55 * ruido(p * V(.25, .25, .25), 5), hexa("#a47c60"))
    mezcla(c, .9 * np.exp(-((f - .5) / .13) ** 2) * (s < LARGO * .7), CUERNO2)
    b = s / LARGO + .10 * (ruido(p * .16, 9) - .5)
    calienta(c, .98 * paso(.58, .93, b))
    calienta(c, .28 * paso(16, 2, s))
    return c, .12


# ---------- oreja derecha de la pantalla: origen en su base, apunta a +x ----------
def oreja(p):
    x = p[:, 0]
    t = np.clip(x / 53.75, 0, 1)
    ancho = 12.5 * np.maximum(0, np.sin(np.pi * np.clip(t * .86 + .14, 0, 1))) ** .85 + .2
    y = p[:, 1] + 1.5 * np.sin(t * np.pi)
    z = p[:, 2] + 2 * t
    fuera = np.maximum(-x - 6, 0) + np.maximum(x - 53.75, 0)
    d = (np.sqrt((y / ancho) ** 2 + (z / (ancho * .42)) ** 2) - 1) * ancho * .42
    d = np.sqrt(np.maximum(d, 0) ** 2 + fuera ** 2) + np.minimum(d, 0)
    hueco = elip(np.stack([x, y, z], -1), (26, -1, 7.5), (24, 8.2, 6.5))
    d = corta(d, -hueco, 1.5)
    return mechones(p, d, [((1, 3, 0), (12, 8, 0), 3.5)], 2)


def color_oreja(p, n):
    c = pelo(p, n)
    t = np.clip(p[:, 0] / 53.75, 0, 1)
    y = p[:, 1] + 1.5 * np.sin(t * np.pi)
    m = paso(1.12, .85, np.sqrt(((p[:, 0] - 26) / 24) ** 2 + ((y + 1) / 8.8) ** 2)) * (n[:, 2] > .05)
    mezcla(c, m, hexa("#dd8f7c"))
    mezcla(c, m * paso(14, 4, p[:, 0]) * .6, hexa("#9c4f45"))
    return c, 0.0


# ---------- cejas y nariz ----------
def ceja(p):   # lado derecho de la pantalla; de adentro (x<0) hacia afuera
    d = elip(p, (-1, 0, 0), (14, 6.2, 3.8))
    return mechones(p, d, [((1, 0, 0), (22, 5.5, -4), 5.4), ((0, 2, 0), (14, 10.5, -2), 4.0)], 1.8, .6)


def nariz(p):
    x, y = p[:, 0], p[:, 1]
    d2 = poli(x, y, [(-7.2, 2.0), (7.2, 2.0), (1.2, -3.5), (-1.2, -3.5)]) - 1.5
    return corta(d2, np.abs(p[:, 2]) - 4 + .03 * (x * x + y * y), 3.0)


# ---------- torso: origen en la cadera ----------
def base_torso(p):
    d = elip(p, (0, 20, 0), (29.5, 27, 23.5))
    return une(d, elip(p, (0, 40, -1), (25, 21, 19)), 12)


def torso(p):
    g = np.random.default_rng(3)
    L = []
    for i in range(30):
        a = i * 2.39996
        y = 58 - 30 * (i / 30)
        q = V(np.cos(a) * (18 + (58 - y) * .33), y, np.sin(a) * (14 + (58 - y) * .24))
        if q[2] > 2 and abs(q[0]) < 23:
            continue                    # bajo el peto
        fl = V(np.cos(a) * .45, -1, np.sin(a) * .45)
        L.append((q, q + fl * (12 + g.uniform(0, 3)), 7.5))
    return mechones(p, base_torso(p), L, 4)


def color_torso(p, n):
    c = pelo(p, n)
    mezcla(c, .45 * paso(44, 60, p[:, 1]), hexa("#b98d6c"))      # sombra de la cabeza
    mezcla(c, (p[:, 1] < 9) * 1.0, PANT)
    return c, 0.0


PETO = [(-29, 6), (29, 6), (27.5, 17), (23, 26), (19.5, 33), (18, 46), (-18, 46), (-19.5, 33), (-23, 26), (-27.5, 17)]


def _peto(p):
    return poli(p[:, 0], p[:, 1], PETO)


def peto(p):
    b = base_torso(p)
    delante = -p[:, 2] - 2
    d = corta(corta(b - 3.4, _peto(p), 1.4), delante, 1)
    d = np.where(True, une(d, corta(corta(corta(b - 4.0, -(_peto(p) + 2.4), .6), _peto(p) + .6, .6), delante, .6)), d)   # ribete
    x = np.abs(p[:, 0])
    t = corta(corta(b - 3.6, np.abs(x - 15.5 + .05 * (p[:, 1] - 42)) - 4.1, 1), 36 - p[:, 1], 1)
    return une(d, t)


def _broche(p):
    x = np.abs(p[:, 0]) - 15.5
    return poli(x, p[:, 1], [(-4.6, 46), (4.6, 46), (4.6, 39), (0, 34.5), (-4.6, 39)])


def color_peto(p, n):
    c = pinta(len(p), CUERO)
    mezcla(c, .5 * ruido(p * .14, 2), CUERO3)
    b = _peto(p)
    mezcla(c, .75 * paso(-3.0, -2.2, b), CUERO2)
    mezcla(c, (b > 0) * .85, CUERO2)
    return c, .10


def broche(p):
    b = base_torso(p)
    d = corta(corta(b - 5.4, _broche(p), 1), -p[:, 2], 1)
    x = np.abs(p[:, 0]) - 15.5
    return une(d, corta(b - 6.6, np.sqrt(x * x + (p[:, 1] - 41) ** 2) - 1.7, .8))


def cinto(p):
    b = base_torso(p)
    d = corta(b - 5.2, np.abs(p[:, 1] - 9 - .02 * p[:, 2]) - 4.4, 1.8)
    q = np.stack([np.abs(p[:, 0]) - 30.5, p[:, 1], p[:, 2] - 6], -1)
    d = une(d, caja(q, (0, -2.5, 0), (6.2, 9, 8), 2.6), .8)
    return une(d, caja(q, (0.7, 2.6, 0.8), (6.8, 4.6, 8.4), 2.2), .4)


def color_cinto(p, n):
    c = pinta(len(p), CUERO2)
    x = np.abs(p[:, 0]) - 30.5
    m = (x > -7) & (p[:, 1] < 4.6)
    mezcla(c, m * .75, CUERO)
    mezcla(c, paso(2.6, 1.8, np.sqrt((x - 1) ** 2 + (p[:, 1] + 1) ** 2)) * (n[:, 2] > .3), BRONCE)
    mezcla(c, .35 * paso(12.0, 13.2, p[:, 1]), CUERO3)
    return c, .16


FAL = [(-24, 3), (24, 3), (25, -15), (-25, -15)]


def faldon(p):   # origen en el cinto; cuelga al frente
    b = np.sqrt((p[:, 0] / 30) ** 2 + ((p[:, 2]) / 25.5) ** 2) * 27 - 27 + .10 * p[:, 1]
    tela = np.abs(b - 1.0) - 1.3
    r = poli(p[:, 0], p[:, 1], FAL)
    d = corta(corta(tela, r, 1.2), -p[:, 2], 1)
    bol = poli(p[:, 0], p[:, 1], [(-14, -1), (14, -1), (13, -11), (0, -16), (-13, -11)])
    return une(d, corta(corta(np.abs(b - 2.8) - 1.2, bol, 1.0), -p[:, 2], 1), .3)


def color_faldon(p, n):
    c = pinta(len(p), CUERO)
    mezcla(c, .5 * ruido(p * .14, 4), CUERO3)
    r = poli(p[:, 0], p[:, 1], FAL)
    mezcla(c, .7 * np.exp(-((r + 2.6) / .7) ** 2), CUERO2)
    bol = poli(p[:, 0], p[:, 1], [(-14, -1), (14, -1), (13, -11), (0, -16), (-13, -11)])
    mezcla(c, .8 * np.exp(-((bol - .2) / .9) ** 2), CUERO2)
    return c, .10


HEX = [(-10, 13), (10, 13), (18.5, 5), (16.5, -11), (-16.5, -11), (-18.5, 5)]


def _hex(p, k):
    return poli(p[:, 0], p[:, 1], [(x * k, y * k) for x, y in HEX])


def placa(p):   # origen en su centro
    z = p[:, 2] + .012 * p[:, 0] ** 2
    marco = corta(corta(_hex(p, 1), -_hex(p, .74), .8), np.abs(z) - 3.6, 1.2)
    fondo = corta(_hex(p, .8), np.abs(z + .8) - 2, .5)
    rem = np.full(len(p), 1e3, F)
    for x, y in HEX:
        rem = np.minimum(rem, largo(np.stack([p[:, 0] - x * .88, p[:, 1] - y * .88, z - 2.6], -1)) - 2.5)
    return une(une(marco, fondo), rem, .8)


def color_placa(p, n):
    c = pinta(len(p), BRONCE)
    mezcla(c, .35 * ruido(p * .3, 6), hexa("#8f6229"))
    d = _hex(p, .755)
    m = paso(.4, -.4, d) * (p[:, 2] + .012 * p[:, 0] ** 2 < 2.2)
    mezcla(c, m, hexa("#d9480f"))
    r = largo(p[:, :2] * V(1, 1.1) - V(0, -4))
    calienta(c, m * (.48 + .40 * paso(15, 1, r)))
    return c, np.where(m > .5, 0, .85)


# ---------- brazos: origen en el hombro y en el codo, apuntan a -y ----------
def brazo(p):
    g = np.random.default_rng(5)
    d = cono(p, (0, 0, 0), (0, -19, 0), 11.6, 9.8)
    L = []
    for i in range(22):
        a, y = i * 2.39996, 2 - i * .95
        q = V(np.cos(a) * 7.5, y, np.sin(a) * 7.5)
        L.append((q, q + V(np.cos(a) * 4.2, -8.5 - g.uniform(0, 3), np.sin(a) * 4.2), 3.8))
    return mechones(p, d, L, 3)


def color_brazo(p, n):
    c = pelo(p, n)
    m = paso(.60, .72, ruido(p * V(.17, .28, .17), 11)) * paso(-15, -5, p[:, 1])
    mezcla(c, m, hexa("#f2682a"))
    calienta(c, m * .42)
    return c, 0.0


def antebrazo(p):
    d = cono(p, (0, 0, 0), (0, -10, 0), 9.6, 8.0)
    puno = tubo(p, -15.5, -2.5, 9.6, 12.2, 1.6)
    puno = une(puno, tubo(p, -5.2, -1.6, 13.0, 13.4, 1.4))
    return une(d, puno)


def color_antebrazo(p, n):
    c = pelo(p, n)
    R = np.sqrt(p[:, 0] ** 2 + p[:, 2] ** 2)
    m = (p[:, 1] < -1.2) & (R > 6)
    mezcla(c, m * 1.0, PUNO)
    mezcla(c, m * .7 * np.exp(-((p[:, 1] + 12.4) / .8) ** 2), CUERO2)
    mezcla(c, m * .6 * paso(-6.4, -5.2, p[:, 1]) * paso(-4.0, -5.0, p[:, 1]), CUERO2)
    return c, .12


def palma(p):
    return elip(p, (0, -6.5, 0), (8.2, 8.4, 6.6))


def dedo(p):
    return cono(p, (0, 0, 0), (0, -7.5, 0), 3.7, 3.4)


def color_guante(p, n):
    c = pinta(len(p), GUANTE)
    mezcla(c, .4 * ruido(p * .3, 8), hexa("#744838"))
    return c, .10


# ---------- pierna: origen en la cadera, pie en y = -24 ----------
def pierna(p):
    d = elip(p, (0, -5, 0), (14.5, 13, 14.5))
    d = une(d, tubo(p, -18, -12.5, 10.4, 11.4, 1.6), .4)
    pie = elip(p, (0, -18.5, 4), (11.2, 7.2, 13.5))
    pie = corta(pie, -24 - p[:, 1], 2)
    surco = np.sqrt(p[:, 0] ** 2 + (np.maximum(0, 11 - p[:, 2]) * .8) ** 2) - 1.0
    return une(d, corta(pie, -surco, 1.4), .3)


def color_pierna(p, n):
    c = pinta(len(p), PANT)
    mezcla(c, .35 * ruido(p * .2, 1), hexa("#625a5e"))
    mezcla(c, (p[:, 1] < -11.9) * 1.0, PUNO)
    mezcla(c, ((p[:, 1] < -18.2) | (np.sqrt(p[:, 0] ** 2 + p[:, 2] ** 2) > 11.9) & (p[:, 1] < -12)) * 1.0, GUANTE)
    return c, .08


# ---------- cola: origen en la base ----------
COLA = [((0, 0, 0), (17, 25, 0), 8.5), ((2, 2, 2), (25, 16, 2), 7), ((0, 3, -2), (8, 24, -2), 6), ((3, 0, 1), (22, 7, 1), 5.5)]


def cola(p):
    return mechones(p, elip(p, (6, 6, 0), (10, 9, 8)), COLA, 4, 1.5)


# ---------- cuerpo dormido, hecho un ovillo: origen en el centro del yunque ----------
def base_ovillo(p):
    d = elip(p, (12, 19, -4), (36, 20, 22))
    d = une(d, elip(p, (32, 17, 4), (20, 17, 17)), 6)            # anca
    return une(d, elip(p, (-14, 15, 2), (20, 14, 17)), 8)        # hombro


def ovillo(p):
    g = np.random.default_rng(9)
    L = []
    for i in range(75):
        y = 1 - 1.75 * (i + .5) / 75
        a = i * 2.39996
        r = np.sqrt(max(0, 1 - y * y))
        u = V(r * np.cos(a), y, r * np.sin(a))
        q = V(12, 19, -4) + u * V(36, 20, 22)
        fl = u * .35 + V(.95, -.45, .1)
        fl /= np.linalg.norm(fl)
        L.append((q - u * 5, q + fl * (13 + g.uniform(-1, 3)), 8.0))
    d = mechones(p, base_ovillo(p), L, 5)
    return corta(d, -p[:, 1] + .3, 2)


def color_ovillo(p, n):
    c = pelo(p, n)
    m = paso(.62, .74, ruido(p * V(.12, .14, .12), 21)) * paso(18, 30, p[:, 1])
    mezcla(c, m * .8, hexa("#f2682a"))
    calienta(c, m * .3)
    return c, 0.0


# ---------- martillo: origen en la empuñadura, mango hacia +y ----------
def mango(p):
    d = tubo(p, -15, 26, 3.5, 3.1, 1)
    d = une(d, tubo(p, -19, -12.5, 5.0, 4.6, 1.4))
    return une(d, tubo(p, 20.5, 26, 5.2, 5.4, 1.2))


def color_mango(p, n):
    c = pinta(len(p), CUERO)
    f = (p[:, 1] * .26 + np.arctan2(p[:, 0], p[:, 2]) / 6.2832) % 1
    mezcla(c, .7 * paso(.22, .08, np.abs(f - .5)), CUERO2)
    m = (p[:, 1] < -12.2) | (p[:, 1] > 20.2)
    mezcla(c, m * 1.0, ACERO)
    return c, np.where(m, .9, .1)


def mazo(p):   # origen en el centro del bloque; caras en ±x
    q = np.abs(p)
    d = corta(caja(p, (0, 0, 0), (21, 12.5, 12.5), 1.0), ((q[:, 1] + q[:, 2]) - 20.5) / 1.4142, 1)
    cara = corta(caja(p, (0, 0, 0), (24, 14, 14), 1.0), ((q[:, 1] + q[:, 2]) - 23.5) / 1.4142, 1)
    cara = corta(cara, 13.5 - q[:, 0], .8)
    return une(d, cara, .4)


def color_mazo(p, n):
    c = pinta(len(p), ACERO)
    mezcla(c, .4 * ruido(p * .16, 13), hexa("#7f7a78"))
    x = np.abs(p[:, 0])
    m = paso(1.0, .4, np.abs(x - 12.7))
    mezcla(c, m, BRONCE)
    calienta(c, .72 * m)
    return c, .85


# ---------- yunque: origen en el centro de la cara superior ----------
YU = [(-66, 0), (36, 0), (36, -17), (30, -21), (22, -27), (18, -34), (20, -41), (28, -47), (40, -50), (40, -61), (14, -61),
      (10, -56), (2, -52.5), (-8, -52.5), (-16, -56), (-20, -61), (-46, -61), (-46, -50), (-34, -47), (-27, -41), (-26, -34), (-31, -27), (-40, -20), (-52, -14), (-66, -10)]


def yunque(p):
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    d2 = poli(x, y, YU)
    prof = 23 - 8.5 * paso(-15, -30, y) + 7 * paso(-42, -51, y)
    d = corta(d2, np.abs(z) - prof, 2.2)
    # cuerno del yunque
    t = np.clip((x - 34) / 45, 0, 1)
    R = 15.5 * np.sqrt(np.maximum(1 - t ** 1.7, 0)) + .4
    cy = -1.0 - R * .72 + 1.5 * t
    fuera = np.maximum(x - 79, 0) + np.maximum(30 - x, 0)
    c = (np.sqrt(((y - cy) / .72) ** 2 + z ** 2) - R) * .72
    c = np.sqrt(np.maximum(c, 0) ** 2 + fuera ** 2) + np.minimum(c, 0)
    c = corta(c, y + .3, 1)
    d = une(d, corta(c, 30 - x), .5)
    return d + .5 * (ruido(p * .22, 17) - .5)


def color_yunque(p, n):
    c = pinta(len(p), HIERRO)
    x, y = p[:, 0], p[:, 1]
    mezcla(c, .45 * ruido(p * .09, 19), hexa("#7a7071"))
    mezcla(c, .6 * paso(-1.5, 0, y) * (n[:, 1] > .5), hexa("#8d807c"))
    mezcla(c, .5 * paso(34, 36, x), hexa("#6d676b"))
    # calor en la cara superior y resplandor de la roca por debajo
    s = np.exp(-((x + 8) / 30) ** 2 - ((p[:, 2] - 4) / 13) ** 2) * (n[:, 1] > .6)
    calienta(c, .62 * s * (.55 + .9 * ruido(p * V(.10, .3, .22), 23)))
    calienta(c, .34 * paso(-50, -62, y))
    return c, .60


# ---------- roca fundida: origen en su borde superior ----------
def roca(p):
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    t = np.clip(-y / 36, 0, 1)
    a = np.arctan2(z * 1.7, np.abs(x))
    R = np.sqrt(x * x + (z * 1.7) ** 2)
    lim = (1 - t) ** .80 * (46 + 4 * np.cos(a * 6) + 3 * np.cos(x * .17 + 1)) + .5
    d = (R - lim) * .50
    d = corta(d, y - 2 - 3.0 * np.cos(a * 6 + .7), 2)
    d = corta(d, -y - 36, 1)
    return d + 1.6 * paso(.16, .0, grietas(p * V(1, 1, 1.3), 17, 31)) - 1.0


def color_roca(p, n):
    g = grietas(p * V(1, 1, 1.3), 17, 31)
    c = pinta(len(p), hexa("#5a2418"))
    y = p[:, 1]
    cal = .20 + .34 * paso(.55, .14, g) + .42 * paso(.17, .03, g)
    cal = np.maximum(cal, .92 * paso(-1, 2.5, y))
    cal = np.maximum(cal, .55 + .40 * paso(-24, -36, y))
    calienta(c, np.clip(cal, 0, 1))
    return c, 0.0


liso = lambda col, metal=0.0: (lambda p, n: (pinta(len(p), hexa(col) if isinstance(col, str) else col), metal))

PIEZAS = {
    "cabeza": (cabeza, (-70, -16, -50), (70, 88, 60), color_cabeza, 1.0),
    "cuerno": (cuerno, (-2, 6, -20), (92, 78, 28), color_cuerno, .8),
    "oreja": (oreja, (-12, -20, -10), (59, 20, 14), color_oreja, .8),
    "ceja": (ceja, (-18, -10, -10), (23, 15, 10), lambda p, n: (pinta(len(p), CLARA), 0.0), .65),
    "nariz": (nariz, (-11, -8, -7), (11, 7, 7), liso("#824c43", .6), .5),
    "torso": (torso, (-38, -12, -32), (38, 68, 32), color_torso, 1.0),
    "peto": (peto, (-40, 0, -34), (40, 68, 34), color_peto, .8),
    "broche": (broche, (-24, 30, 0), (24, 50, 34), liso(BRONCE, .85), .6),
    "cinto": (cinto, (-44, -18, -36), (44, 20, 36), color_cinto, .8),
    "faldon": (faldon, (-34, -26, -4), (34, 8, 36), color_faldon, .8),
    "placa": (placa, (-24, -17, -10), (24, 18, 10), color_placa, .55),
    "brazo": (brazo, (-18, -36, -18), (18, 16, 18), color_brazo, .8),
    "antebrazo": (antebrazo, (-17, -22, -17), (17, 13, 17), color_antebrazo, .7),
    "palma": (palma, (-11, -18, -10), (11, 5, 10), color_guante, .7),
    "dedo": (dedo, (-6, -13, -6), (6, 6, 6), color_guante, .55),
    "pierna": (pierna, (-18, -28, -19), (18, 12, 22), color_pierna, .8),
    "cola": (cola, (-12, -12, -14), (32, 32, 14), lambda p, n: (pelo(p, n), 0.0), .8),
    "ovillo": (ovillo, (-44, -4, -36), (66, 52, 34), color_ovillo, 1.0),
    "mango": (mango, (-8, -22, -8), (8, 29, 8), color_mango, .55),
    "mazo": (mazo, (-27, -17, -17), (27, 17, 17), color_mazo, .7),
    "yunque": (yunque, (-71, -66, -31), (85, 5, 31), color_yunque, .9),
    "roca": (roca, (-60, -42, -40), (60, 12, 40), color_roca, .9),
}


def una(n):
    f, lo, hi, col, h = PIEZAS[n]
    return hacer(AQUI / "piezas", n, f, lo, hi, col, h)


if __name__ == "__main__":
    lista = sys.argv[1:] or list(PIEZAS)
    with ProcessPoolExecutor(min(5, len(lista))) as ex:
        for r in ex.map(una, lista):
            print(r, flush=True)
