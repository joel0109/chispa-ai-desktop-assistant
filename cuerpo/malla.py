"""Mallador común de los personajes: campos de distancia, ruido, redes de superficie y escritura de piezas.

Una pieza es una función f(p) que da la distancia con signo a la superficie (negativa dentro) y otra que da el color.
Ejes: x a la derecha del que mira, y hacia arriba, z hacia el que mira. El origen de cada pieza es su articulación.
Vértice de 48 bytes: posición, normal, uv (u = oclusión, v = brillo metálico), color (alfa = calor de brasa).
"""
import struct
from pathlib import Path

import numpy as np

F = np.float32


# ---------- operaciones ----------
def V(*a):
    return np.array(a, F)


def hexa(s):
    return np.array([int(s[i:i + 2], 16) / 255 for i in (1, 3, 5)], F)


def largo(a):
    return np.sqrt((a * a).sum(-1))


def une(a, b, k=0.0):
    if k <= 0:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * .25


def corta(a, b, k=0.0):
    return -une(-a, -b, k)


def paso(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def elip(p, c, r):
    q = p - V(*c)
    r = V(*r)
    k0, k1 = largo(q / r), largo(q / (r * r))
    return np.where(k1 > 1e-6, k0 * (k0 - 1) / np.maximum(k1, 1e-6), -r.min())


def caja(p, c, b, r=1.0):
    q = np.abs(p - V(*c)) - V(*b) + r
    return largo(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - r


def tubo(p, y0, y1, r0, r1, r=1.0, c=(0, 0)):
    """Cilindro cónico vertical con cantos redondeados."""
    R = np.sqrt((p[:, 0] - c[0]) ** 2 + (p[:, 2] - c[1]) ** 2)
    t = np.clip((p[:, 1] - y0) / (y1 - y0), 0, 1)
    q = np.stack([R - (r0 + (r1 - r0) * t) + r, np.abs(p[:, 1] - (y0 + y1) / 2) - abs(y1 - y0) / 2 + r], -1)
    return largo(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - r


def cono(p, a, b, ra, rb):
    """Cápsula de radio variable de a hasta b."""
    a, b = V(*a), V(*b)
    s = b - a
    t = np.clip(((p - a) @ s) / (s @ s), 0, 1)
    return largo(p - a - t[:, None] * s) - (ra + (rb - ra) * t)


def poli(x, y, pts):
    """Distancia con signo a un polígono."""
    P = np.array(pts, F)
    d = np.full(x.shape, 1e9, F)
    s = np.ones(x.shape, F)
    for i in range(len(P)):
        a, b = P[i], P[i - 1]
        ex, ey = b - a
        wx, wy = x - a[0], y - a[1]
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0, 1)
        d = np.minimum(d, (wx - ex * t) ** 2 + (wy - ey * t) ** 2)
        c1, c2, c3 = y >= a[1], y < b[1], ex * wy > ey * wx
        s = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s, s)
    return s * np.sqrt(d)


def mechones(p, base, lista, k=5.0, entre=1.6):
    """Une a la base una lista de mechones (a, b, ra) terminados en punta."""
    d = np.full(len(p), 1e3, F)
    for a, b, ra in lista:
        a, b = np.asarray(a, F), np.asarray(b, F)
        m = (a + b) / 2
        cerca = np.nonzero((np.abs(p - m) < np.abs(b - a) / 2 + ra + 9).all(1))[0]
        if len(cerca):
            q, s = p[cerca], b - a
            t = np.clip(((q - a) @ s) / (s @ s), 0, 1)
            e = largo(q - a - t[:, None] * s) - (ra * (1 - t * t) ** .62 * (1 - .30 * t) + .30)
            d[cerca] = une(d[cerca], e, entre)
    return une(base, d, k)


def azar(p, n):
    """Ruido por celda, de 0 a 1."""
    q = np.floor(p).astype(np.int64)
    h = (q[:, 0] * 73856093) ^ (q[:, 1] * 19349663) ^ (q[:, 2] * 83492791) ^ (n * 2654435761)
    return ((h * 1103515245 + 12345) >> 8 & 0xFFFF) / 65535.0


def ruido(p, n=0):
    i = np.floor(p)
    f = p - i
    f = f * f * (3 - 2 * f)
    s = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (f[:, 0] if a else 1 - f[:, 0]) * (f[:, 1] if b else 1 - f[:, 1]) * (f[:, 2] if c else 1 - f[:, 2])
                s = s + w * azar(i + np.array([a, b, c]), n)
    return s


def grietas(p, tam, n=0):
    """Distancia a la frontera entre celdas de Voronoi: 0 en la grieta."""
    q = p / tam
    i = np.floor(q)
    d1, d2 = np.full(len(p), 9.0), np.full(len(p), 9.0)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                e = i + np.array([a, b, c])
                o = np.stack([azar(e, n + k) for k in (1, 2, 3)], -1)
                d = largo(e + o - q)
                d2 = np.where(d < d1, d1, np.minimum(d2, d))
                d1 = np.minimum(d1, d)
    return d2 - d1


# ---------- malla ----------
def redes(f, lo, hi, h):
    """Redes de superficie: un vértice por celda cruzada y un cuadrilátero por arista cruzada."""
    lo, hi = np.array(lo, F), np.array(hi, F)
    n = np.ceil((hi - lo) / h).astype(int) + 1
    n += (-n + 1) % 4
    ejes = [lo[k] + np.arange(n[k], dtype=F) * h for k in range(3)]
    g = np.stack(np.meshgrid(*[e[::4] for e in ejes], indexing="ij"), -1).reshape(-1, 3)
    grueso = np.concatenate([f(q) for q in np.array_split(g, max(1, len(g) // 60000))])
    m = [len(e[::4]) for e in ejes]
    D = np.repeat(np.repeat(np.repeat(grueso.reshape(m), 4, 0), 4, 1), 4, 2)[:n[0], :n[1], :n[2]].astype(F)
    # solo se evalúa fino cerca de la superficie
    cerca = np.abs(D) < 4 * h * 2.6
    idx = np.argwhere(cerca)
    p = lo + idx.astype(F) * h
    D[cerca] = np.concatenate([f(q) for q in np.array_split(p, max(1, len(p) // 60000))])
    S = D < 0
    c = [S[a:n[0] - 1 + a, b:n[1] - 1 + b, d:n[2] - 1 + d] for a in (0, 1) for b in (0, 1) for d in (0, 1)]
    suma = sum(x.astype(np.int8) for x in c)
    celdas = np.argwhere((suma > 0) & (suma < 8))
    num = np.full(tuple(n - 1), -1, np.int64)
    num[tuple(celdas.T)] = np.arange(len(celdas))
    esq = np.array([[a, b, d] for a in (0, 1) for b in (0, 1) for d in (0, 1)])
    val = np.stack([D[tuple((celdas + e).T)] for e in esq], 1)
    pos, cta = np.zeros((len(celdas), 3)), np.zeros(len(celdas))
    for i in range(8):
        for j in range(i + 1, 8):
            if np.abs(esq[i] - esq[j]).sum() != 1:
                continue
            a, b = val[:, i], val[:, j]
            x = (a < 0) != (b < 0)
            t = np.where(x, a / np.where(x, a - b, 1), 0)
            pos += np.where(x[:, None], esq[i] + t[:, None] * (esq[j] - esq[i]), 0)
            cta += x
    v = lo + (celdas + pos / cta[:, None]) * h
    tri = []
    for k in range(3):
        u, w = (k + 1) % 3, (k + 2) % 3
        r = [slice(None)] * 3
        r1 = list(r); r1[k] = slice(0, -1)
        r2 = list(r); r2[k] = slice(1, None)
        A, B = S[tuple(r1)], S[tuple(r2)]
        e = np.argwhere(A != B)
        e = e[(e[:, u] > 0) & (e[:, w] > 0) & (e[:, u] < n[u] - 1) & (e[:, w] < n[w] - 1)]
        dentro = A[tuple(e.T)]
        du, dw = np.eye(3, dtype=int)[u], np.eye(3, dtype=int)[w]
        q = [num[tuple((e - o).T)] for o in (0 * du, du, du + dw, dw)]
        q = np.stack(q, 1)
        q[~dentro] = q[~dentro][:, ::-1]
        tri += [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
    return v.astype(F), np.concatenate(tri)


def grad(f, p, e):
    g = np.stack([f(p + V(*(e if i == k else 0 for i in range(3)))) - f(p - V(*(e if i == k else 0 for i in range(3)))) for k in range(3)], -1)
    return g / np.maximum(largo(g)[:, None], 1e-9)


def hacer(carpeta, nombre, f, lo, hi, color, h=1.0, e=.5):
    """Escribe carpeta/nombre.bin. f: campo de distancia; color(p, n) → (rgba, metal); h: tamaño de celda."""
    v, t = redes(f, lo, hi, h)
    for _ in range(2):
        d = np.clip(f(v), -h, h)
        v = v - (grad(f, v, e) * d[:, None] * .8).astype(F)
    n = grad(f, v, e)
    oc = np.zeros(len(v))
    for d, w in ((1.5, .30), (4, .34), (9, .36)):
        oc += w * np.clip(1 - f(v + (n * d).astype(F)) / d, 0, 1)
    c, metal = color(v, n)
    uv = np.stack([1 - oc, np.broadcast_to(metal, len(v))], 1)
    datos = np.concatenate([v, n, uv, np.clip(c, 0, 1)], 1).astype("<f4")
    lim = np.concatenate([v.min(0), v.max(0)]).astype("<f4")
    Path(carpeta).mkdir(parents=True, exist_ok=True)
    (Path(carpeta) / f"{nombre}.bin").write_bytes(struct.pack("<II", len(v), t.size) + lim.tobytes() + datos.tobytes() + t.astype("<u4").tobytes())
    return f"{nombre:12s}{len(t):7d} triángulos"


def pinta(n, base, calor=0.0):
    c = np.zeros((n, 4), F)
    c[:, :3] = base
    c[:, 3] = calor
    return c


def mezcla(c, m, col):
    c[:, :3] += (np.asarray(col, F) - c[:, :3]) * np.asarray(m)[:, None]


def calienta(c, m):
    c[:, 3] = np.maximum(c[:, 3], m)
