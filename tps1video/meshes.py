"""Mô hình khung lưới 3D (đỉnh + cạnh) cho kiểu Neon. Mọi mô hình nằm gọn trong khối bán kính ~1."""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np


class Mesh:
    def __init__(self, v, e, dots=None):
        self.v = np.asarray(v, np.float32).reshape(-1, 3)
        self.e = np.asarray(e, np.int32).reshape(-1, 2)
        self.dots = list(dots or [])  # (chỉ số đỉnh, bán kính tương đối) – vẽ chấm tròn (nguyên tử)

    def __add__(self, o: "Mesh") -> "Mesh":
        n = len(self.v)
        return Mesh(np.vstack([self.v, o.v]) if len(o.v) else self.v,
                    np.vstack([self.e, o.e + n]) if len(o.e) else self.e,
                    self.dots + [(i + n, r) for i, r in o.dots])

    def moved(self, dx=0, dy=0, dz=0, s=1.0) -> "Mesh":
        return Mesh(self.v * s + np.array([dx, dy, dz], np.float32), self.e.copy(), list(self.dots))

    def normalized(self, r=1.0) -> "Mesh":
        if not len(self.v):
            return self
        c = (self.v.max(0) + self.v.min(0)) / 2
        v = self.v - c
        m = np.abs(v).max() or 1
        return Mesh(v / m * r, self.e, self.dots)


def ring(r, y, seg, z_axis=False):
    pts = []
    for k in range(seg):
        a = 2 * math.pi * k / seg
        pts.append((r * math.cos(a), y, r * math.sin(a)) if not z_axis else (r * math.cos(a), r * math.sin(a), y))
    e = [(k, (k + 1) % seg) for k in range(seg)]
    return Mesh(pts, e)


def revolve(profile, seg=18, meridians=None) -> Mesh:
    """Xoay một đường (r, y) quanh trục y."""
    v, e = [], []
    n = len(profile)
    for i, (r, y) in enumerate(profile):
        for k in range(seg):
            a = 2 * math.pi * k / seg
            v.append((r * math.cos(a), y, r * math.sin(a)))
            if r > 1e-4:
                e.append((i * seg + k, i * seg + (k + 1) % seg))
    step = max(1, seg // (meridians or seg))
    for i in range(n - 1):
        for k in range(0, seg, step):
            e.append((i * seg + k, (i + 1) * seg + k))
    return Mesh(v, e)


def extrude(poly, depth=0.4, every=1) -> Mesh:
    n = len(poly)
    v = [(x, y, -depth / 2) for x, y in poly] + [(x, y, depth / 2) for x, y in poly]
    e = [(k, (k + 1) % n) for k in range(n)] + [(n + k, n + (k + 1) % n) for k in range(n)]
    e += [(k, n + k) for k in range(0, n, every)]
    return Mesh(v, e)


def box(w=1, h=1, d=1) -> Mesh:
    v = [(x * w / 2, y * h / 2, z * d / 2) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    e = [(i, j) for i in range(8) for j in range(i + 1, 8) if bin(i ^ j).count("1") == 1]
    return Mesh(v, e)


def sphere(r=1, lat=9, lon=16) -> Mesh:
    prof = [(r * math.sin(math.pi * i / lat), -r * math.cos(math.pi * i / lat)) for i in range(lat + 1)]
    return revolve(prof, lon)


def torus(R=0.7, r=0.25, seg=28, tube=10) -> Mesh:
    v, e = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        for j in range(tube):
            b = 2 * math.pi * j / tube
            v.append(((R + r * math.cos(b)) * math.cos(a), r * math.sin(b), (R + r * math.cos(b)) * math.sin(a)))
            e.append((i * tube + j, i * tube + (j + 1) % tube))
            e.append((i * tube + j, ((i + 1) % seg) * tube + j))
    return Mesh(v, e)


def polyline(pts, closed=False) -> Mesh:
    n = len(pts)
    e = [(k, k + 1) for k in range(n - 1)] + ([(n - 1, 0)] if closed else [])
    return Mesh(pts, e)


def atom_ball(x, y, z, r) -> Mesh:
    m = sphere(r, 5, 8).moved(x, y, z)
    return m


# ---------------- các mô hình ----------------

def _heart2d(n=40, s=1.0):
    pts = []
    for k in range(n):
        t = 2 * math.pi * k / n
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((x / 17 * s, y / 17 * s))
    return pts


def m_chai():
    return revolve([(0, -1), (.42, -1), (.45, -.9), (.45, .25), (.3, .5), (.17, .62), (.15, .85), (.17, .88),
                    (.17, 1), (0, 1)], 16)


def m_ly():
    return revolve([(0, -.9), (.36, -.9), (.5, .9)], 18) + ring(.43, .45, 18)


def m_bat():
    return revolve([(0, -.45), (.38, -.45), (.4, -.5), (.6, -.3), (.9, .15), (1, .45)], 20)


def m_trung():
    prof = []
    for i in range(13):
        a = math.pi * i / 12
        y = -math.cos(a)
        r = math.sin(a) * (0.68 + 0.08 * y)
        prof.append((r, y))
    return revolve(prof, 16)


def m_giot_nuoc():
    prof = []
    for i in range(13):
        a = math.pi * i / 12
        y = -math.cos(a)
        r = math.sin(a) * 0.6 * ((1 - y) / 2) ** 0.7
        prof.append((r, y * 1.0 - 0.0))
    return revolve(prof, 16)


def m_nhiet_ke():
    tube = revolve([(.12, -.55), (.12, .95), (.0, 1.05)], 12, 6)
    bulb = sphere(.26, 6, 12).moved(0, -.75, 0)
    marks = Mesh([], [])
    for k in range(6):
        y = -.4 + k * .25
        marks = marks + polyline([(.14, y, 0), (.3, y, 0)])
    return tube + bulb + marks


def m_phan_tu_nuoc():
    o = (0, .15, 0)
    h1 = (-.75, -.45, 0)
    h2 = (.75, -.45, 0)
    m = Mesh([o, h1, h2], [(0, 1), (0, 2)], dots=[(0, .3), (1, .18), (2, .18)])
    return m + sphere(.3, 6, 12).moved(*o) + sphere(.18, 4, 10).moved(*h1) + sphere(.18, 4, 10).moved(*h2)


def m_tinh_the_muoi():
    v, e, dots = [], [], []
    idx = {}
    for x in range(3):
        for y in range(3):
            for z in range(3):
                idx[(x, y, z)] = len(v)
                v.append(((x - 1) * .7, (y - 1) * .7, (z - 1) * .7))
                dots.append((len(v) - 1, .14 if (x + y + z) % 2 else .09))
    for (x, y, z), i in idx.items():
        for dx, dy, dz in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
            j = idx.get((x + dx, y + dy, z + dz))
            if j is not None:
                e.append((i, j))
    return Mesh(v, e, dots)


def m_adn():
    v, e, dots = [], [], []
    n = 28
    for k in range(n):
        t = k / (n - 1)
        a = t * 4 * math.pi
        y = -1 + 2 * t
        p1 = (.5 * math.cos(a), y, .5 * math.sin(a))
        p2 = (.5 * math.cos(a + math.pi), y, .5 * math.sin(a + math.pi))
        v += [p1, p2]
        i = 2 * k
        if k:
            e += [(i - 2, i), (i - 1, i + 1)]
        if k % 2 == 0:
            e.append((i, i + 1))
            dots += [(i, .05), (i + 1, .05)]
    return Mesh(v, e, dots)


def m_nguyen_tu():
    nuc = sphere(.2, 5, 10)
    m = nuc
    for tilt in (0, 60, 120):
        r = ring(.95, 0, 40, z_axis=True)
        a = math.radians(tilt)
        rv = r.v.copy()
        y = rv[:, 1] * math.cos(a) - rv[:, 2] * math.sin(a)
        z = rv[:, 1] * math.sin(a) + rv[:, 2] * math.cos(a)
        rv[:, 1], rv[:, 2] = y, z
        m = m + Mesh(rv, r.e, dots=[(5 + tilt // 10, .07)])
    return m


def m_tim():
    return extrude(_heart2d(36), .4, 3)


def m_la():
    pts = []
    for k in range(30):
        t = 2 * math.pi * k / 30
        pts.append((.45 * math.sin(t) * (1 - .1 * math.cos(t)), math.cos(t)))
    m = extrude(pts, .08, 5)
    vein = polyline([(0, -1.1, 0), (0, .95, 0)])
    for k in range(4):
        y = -.6 + k * .4
        vein = vein + polyline([(0, y, 0), (.32, y + .25, 0)]) + polyline([(0, y, 0), (-.32, y + .25, 0)])
    return m + vein


def m_ca():
    body = []
    for k in range(32):
        t = 2 * math.pi * k / 32
        body.append((.8 * math.cos(t), .38 * math.sin(t) * (1 + .3 * math.cos(t))))
    tail = [(.75, 0), (1.15, .4), (1.05, 0), (1.15, -.4)]
    m = extrude(body, .3, 4) + extrude(tail, .1)
    m = m + sphere(.06, 3, 6).moved(-.5, .1, .16)
    return m


def m_tu_lanh():
    m = box(1.1, 2, 1)
    m = m + polyline([(-.55, .35, .5), (.55, .35, .5)]) + polyline([(-.4, .55, .52), (-.4, .85, .52)])
    m = m + polyline([(-.4, .1, .52), (-.4, -.35, .52)])
    return m


def m_xe_o_to():
    side = [(-1, -.2), (-1, .15), (-.55, .2), (-.3, .55), (.35, .55), (.6, .2), (1, .12), (1, -.2)]
    m = extrude(side, .9, 1)
    for x in (-.6, .6):
        for z in (-.46, .46):
            w = ring(.2, 0, 14, z_axis=True).moved(x, -.22, z)
            m = m + w
    return m


def m_te_bao():
    m = sphere(1, 8, 16) + sphere(.32, 5, 10).moved(.2, .1, .1)
    for k in range(5):
        a = k * 1.3
        m = m + Mesh([], []) + extrude([(math.cos(t) * .12, math.sin(t) * .06) for t in np.linspace(0, 6.28, 10)],
                                       .04).moved(.55 * math.cos(a), .45 * math.sin(a), .3)
    return m


def m_vi_khuan():
    prof = [(0, -1)] + [(.35 * math.sin(math.pi / 2 * i / 4), -1 + .35 * (1 - math.cos(math.pi / 2 * i / 4))) for i in range(1, 5)]
    prof += [(.35, .6)] + [(.35 * math.cos(math.pi / 2 * i / 4), .65 + .35 * math.sin(math.pi / 2 * i / 4)) for i in range(1, 5)]
    m = revolve(prof, 12)
    for k in range(6):
        a = k * math.pi / 3
        pts = [(math.cos(a) * (.35 + .12 * j), -.2 + .25 * math.sin(j * 1.4), math.sin(a) * (.35 + .12 * j)) for j in range(7)]
        m = m + polyline(pts)
    return m


def m_mui_ten():
    pts = [(-1, -.18), (.3, -.18), (.3, -.42), (1, 0), (.3, .42), (.3, .18), (-1, .18)]
    return extrude(pts, .3)


def m_hat_gao():
    prof = [(math.sin(math.pi * i / 10) * .38, -math.cos(math.pi * i / 10)) for i in range(11)]
    return revolve(prof, 12)


def m_dong_ho():
    m = ring(1, 0, 40, z_axis=True) + ring(.9, .08, 40, z_axis=True)
    for k in range(12):
        a = k * math.pi / 6
        m = m + polyline([(.75 * math.sin(a), .75 * math.cos(a), .05), (.85 * math.sin(a), .85 * math.cos(a), .05)])
    m = m + polyline([(0, 0, .06), (0, .6, .06)]) + polyline([(0, 0, .06), (.4, -.15, .06)])
    return m


def m_chuoi_dam():
    """Chuỗi axit amin cuộn xoắn (protein)."""
    v, dots = [], []
    n = 30
    for k in range(n):
        t = k / (n - 1)
        a = t * 5 * math.pi
        v.append((.45 * math.cos(a), -1 + 2 * t, .45 * math.sin(a)))
        dots.append((k, .07))
    e = [(k, k + 1) for k in range(n - 1)]
    return Mesh(v, e, dots)


def m_tai_trong():
    """Ba ống bán khuyên vuông góc của tai trong (cảm nhận thăng bằng)."""
    m = Mesh([], [])
    for axis in range(3):
        r = ring(.62, 0, 30)
        v = r.v.copy()
        if axis == 1:
            v = v[:, [1, 0, 2]]
        elif axis == 2:
            v = v[:, [0, 2, 1]]
        offs = [(.25, 0, 0), (0, .25, 0), (0, 0, .25)][axis]
        m = m + Mesh(v + np.array(offs, np.float32), r.e)
    m = m + sphere(.28, 5, 10).moved(-.25, -.25, -.25)
    return m


def m_chop():
    v = [(-1, -.8, -1), (1, -.8, -1), (1, -.8, 1), (-1, -.8, 1), (0, 1, 0)]
    e = [(0, 1), (1, 2), (2, 3), (3, 0), (0, 4), (1, 4), (2, 4), (3, 4)]
    return Mesh(v, e)


def m_non():
    return revolve([(0, -1), (.8, -1), (0, 1)], 18)


def m_tru():
    return revolve([(0, -1), (.6, -1), (.6, 1), (0, 1)], 18)


def m_noi():
    return revolve([(0, -.6), (.85, -.6), (.9, -.5), (.9, .4), (.97, .45)], 20) + \
        polyline([(-.9, .2, 0), (-1.25, .25, 0)]) + polyline([(.9, .2, 0), (1.25, .25, 0)])


MODELS = {
    "lap_phuong": lambda: box(1.4, 1.4, 1.4),
    "hop": lambda: box(1.8, .8, 1.2),
    "cau": lambda: sphere(1, 10, 18),
    "tru": m_tru, "non": m_non, "chop": m_chop,
    "vong": lambda: torus(),
    "chai": m_chai, "ly": m_ly, "bat": m_bat, "noi": m_noi, "trung": m_trung, "giot_nuoc": m_giot_nuoc,
    "nhiet_ke": m_nhiet_ke, "phan_tu_nuoc": m_phan_tu_nuoc, "tinh_the_muoi": m_tinh_the_muoi,
    "adn": m_adn, "nguyen_tu": m_nguyen_tu, "tim": m_tim, "la": m_la, "ca": m_ca,
    "tu_lanh": m_tu_lanh, "xe_o_to": m_xe_o_to, "te_bao": m_te_bao, "vi_khuan": m_vi_khuan,
    "mui_ten": m_mui_ten, "hat_gao": m_hat_gao, "dong_ho": m_dong_ho, "chuoi_dam": m_chuoi_dam,
    "tai_trong": m_tai_trong,
}


@lru_cache(maxsize=64)
def get(name: str) -> Mesh:
    return MODELS[name]().normalized(1.0)
