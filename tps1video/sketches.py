"""Hình vẽ tay dạng nét (cho kiểu Vẽ tay). Toạ độ trong ô 100x100, tâm (50, 50)."""
from __future__ import annotations

import math
from functools import lru_cache

G = (120, 205, 140)
O = (252, 170, 110)
R = (240, 120, 110)
B = (140, 195, 240)
Y = (250, 215, 110)
BR = (205, 160, 110)
GR = (200, 205, 210)
SK = (250, 215, 185)
W = (255, 255, 255)
AM = (230, 170, 90)


class Sk:
    def __init__(self):
        self.strokes: list[list[tuple[float, float]]] = []
        self.fills: list[tuple[list[tuple[float, float]], tuple]] = []

    def line(self, *pts):
        self.strokes.append([tuple(p) for p in pts])
        return self

    def poly(self, pts, fill=None, closed=True):
        pts = [tuple(p) for p in pts]
        self.strokes.append(pts + ([pts[0]] if closed else []))
        if fill:
            self.fills.append((pts, fill))
        return self

    def ellipse(self, cx, cy, rx, ry, fill=None, a0=0, a1=360, n=36):
        pts = [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
                cy + ry * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]
        self.strokes.append(pts)
        if fill and a1 - a0 >= 360:
            self.fills.append((pts[:-1], fill))
        return self

    def circle(self, cx, cy, r, fill=None):
        return self.ellipse(cx, cy, r, r, fill)

    def rect(self, x0, y0, x1, y1, fill=None, r=0):
        if r <= 0:
            return self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fill)
        pts = []
        for cx, cy, a in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            for k in range(7):
                ang = math.radians(a + 90 * k / 6)
                pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
        return self.poly(pts, fill)

    def arc(self, cx, cy, rx, ry, a0, a1):
        return self.ellipse(cx, cy, rx, ry, None, a0, a1, 20)


def chai():
    return Sk().rect(43, 8, 57, 18, G).poly([(43, 18), (57, 18), (66, 34), (66, 92), (34, 92), (34, 34)], AM) \
        .rect(38, 50, 62, 76, W)


def chai_nuoc_mam():
    s = chai()
    s.line((42, 58), (58, 58)).line((42, 66), (54, 66))
    return s


def ly():
    return Sk().poly([(30, 15), (70, 15), (64, 90), (36, 90)], None).poly([(32, 40), (68, 40), (64, 88), (36, 88)], B)


def bat_com():
    return Sk().ellipse(50, 45, 36, 9, W).poly([(14, 46), (86, 46), (70, 80), (30, 80)], B) \
        .line((44, 84), (56, 84)).line((62, 10), (84, 40)).line((70, 8), (90, 36))


def dua():
    return Sk().line((25, 90), (60, 10)).line((40, 92), (68, 12))


def trung():
    return Sk().ellipse(50, 54, 26, 34, (255, 240, 215)).arc(42, 40, 8, 10, 190, 260)


def ca():
    return Sk().ellipse(44, 50, 32, 18, B).poly([(72, 50), (92, 32), (92, 68)], B) \
        .circle(26, 46, 3.5).arc(56, 50, 8, 14, 300, 420)


def thit():
    return Sk().ellipse(46, 52, 34, 26, R).ellipse(42, 52, 20, 14, (250, 190, 180)) \
        .line((78, 50), (92, 44)).circle(93, 43, 4, W)


def rau():
    s = Sk()
    for dx, h in ((-14, 20), (0, 10), (14, 20)):
        s.ellipse(50 + dx, 40 + h / 2, 10, 30 - h / 2, G).line((50 + dx, 20 + h), (50 + dx, 70))
    return s.rect(40, 66, 60, 92, (225, 238, 215), 4)


def ca_rot():
    return Sk().poly([(38, 28), (62, 28), (50, 94)], O).line((50, 28), (40, 8)).line((50, 28), (50, 6)) \
        .line((50, 28), (60, 8)).line((44, 46), (52, 46)).line((47, 62), (53, 62))


def ca_chua():
    return Sk().circle(50, 56, 32, R).poly([(38, 26), (50, 32), (62, 26), (50, 20)], G).arc(38, 46, 8, 8, 190, 250)


def tao():
    return Sk().poly([(50, 30), (66, 24), (82, 40), (78, 72), (62, 90), (50, 84), (38, 90), (22, 72), (18, 40), (34, 24)], R) \
        .line((50, 30), (54, 10)).ellipse(64, 14, 9, 5, G)


def banh_mi():
    return Sk().ellipse(50, 52, 44, 20, AM).line((30, 46), (38, 56)).line((46, 44), (54, 56)).line((62, 44), (70, 56))


def lo_muoi():
    return Sk().ellipse(50, 26, 18, 14, GR).rect(32, 26, 68, 90, W, 6).rect(32, 48, 68, 64, B) \
        .circle(44, 22, 1.5).circle(50, 20, 1.5).circle(56, 22, 1.5)


def tu_lanh():
    return Sk().rect(26, 6, 74, 94, (225, 238, 248), 6).line((26, 38), (74, 38)).line((34, 18), (34, 30)) \
        .line((34, 48), (34, 66))


def noi():
    return Sk().rect(18, 40, 82, 86, GR, 6).rect(12, 34, 88, 42, (175, 182, 190), 3).line((4, 50), (18, 50)) \
        .line((82, 50), (96, 50)).arc(36, 22, 4, 8, 90, 270).arc(50, 20, 4, 8, 90, 270).arc(64, 22, 4, 8, 90, 270)


def chao():
    return Sk().ellipse(40, 54, 32, 16, (110, 115, 125)).line((70, 52), (96, 42)).circle(38, 52, 9, W).circle(38, 52, 4, Y)


def dao():
    return Sk().poly([(6, 56), (56, 40), (58, 60), (16, 62)], GR).rect(56, 42, 94, 58, BR, 6)


def dong_ho():
    s = Sk().circle(50, 50, 40, W).line((50, 50), (50, 22)).line((50, 50), (68, 58))
    for k in range(12):
        a = k * math.pi / 6
        s.line((50 + 34 * math.sin(a), 50 - 34 * math.cos(a)), (50 + 38 * math.sin(a), 50 - 38 * math.cos(a)))
    return s


def nhiet_ke():
    return Sk().rect(43, 6, 57, 72, W, 7).circle(50, 80, 13, R).rect(47, 40, 53, 76, R) \
        .line((57, 20), (63, 20)).line((57, 34), (63, 34)).line((57, 48), (63, 48))


def bong_den():
    s = Sk().circle(50, 40, 26, Y).rect(40, 66, 60, 86, GR, 3).line((40, 74), (60, 74))
    for k in range(5):
        a = math.radians(-160 + k * 35)
        s.line((50 + 32 * math.cos(a), 40 + 32 * math.sin(a)), (50 + 42 * math.cos(a), 40 + 42 * math.sin(a)))
    return s


def tim():
    pts = []
    for k in range(40):
        t = 2 * math.pi * k / 40
        pts.append((50 + 16 * math.sin(t) ** 3 * 2.4,
                    48 - (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) * 2.4))
    return Sk().poly(pts, R)


def ngoi_sao():
    pts = []
    for k in range(10):
        r = 42 if k % 2 == 0 else 18
        a = -math.pi / 2 + k * math.pi / 5
        pts.append((50 + r * math.cos(a), 54 + r * math.sin(a)))
    return Sk().poly(pts, Y)


def mui_ten():
    return Sk().poly([(8, 42), (62, 42), (62, 26), (92, 50), (62, 74), (62, 58), (8, 58)], O)


def dau_tick():
    return Sk().circle(50, 50, 40, G).line((30, 50), (45, 66), (72, 36))


def dau_x():
    return Sk().circle(50, 50, 40, R).line((34, 34), (66, 66)).line((66, 34), (34, 66))


def kinh_lup():
    return Sk().circle(42, 42, 28, (225, 240, 250)).line((62, 62), (90, 90)).line((66, 58), (94, 86))


def nguoi():
    return Sk().circle(50, 18, 12, SK).line((50, 30), (50, 64)).line((50, 40), (30, 56)).line((50, 40), (70, 56)) \
        .line((50, 64), (36, 92)).line((50, 64), (64, 92))


def nha():
    return Sk().poly([(14, 46), (50, 14), (86, 46)], R, closed=False).rect(22, 44, 78, 90, (250, 235, 200)) \
        .rect(42, 62, 58, 90, BR)


def mat_troi():
    s = Sk().circle(50, 50, 20, Y)
    for k in range(10):
        a = k * math.pi / 5
        s.line((50 + 27 * math.cos(a), 50 + 27 * math.sin(a)), (50 + 40 * math.cos(a), 50 + 40 * math.sin(a)))
    return s


def giot_nuoc():
    pts = []
    for k in range(30):
        t = 2 * math.pi * k / 30
        x = 50 + 26 * math.sin(t) * (1 - math.cos(t)) / 2 * 1.6
        y = 54 - 36 * math.cos(t)
        pts.append((x, y))
    return Sk().poly(pts, B)


def xe():
    return Sk().poly([(26, 46), (36, 26), (64, 26), (74, 46)], (210, 235, 250)).rect(6, 44, 94, 70, O, 8) \
        .circle(28, 72, 9, (80, 80, 90)).circle(72, 72, 9, (80, 80, 90))


def thung_rac():
    return Sk().rect(22, 18, 78, 28, (90, 160, 110)).poly([(26, 28), (74, 28), (68, 92), (32, 92)], G) \
        .line((40, 38), (42, 82)).line((50, 38), (50, 82)).line((60, 38), (58, 82)).line((44, 18), (44, 12), (56, 12), (56, 18))


def gio_hang():
    return Sk().line((4, 18), (18, 18), (30, 70), (82, 70)).poly([(22, 28), (92, 28), (84, 58), (28, 58)], G) \
        .circle(36, 82, 6).circle(76, 82, 6)


def la_chan():
    return Sk().poly([(50, 8), (86, 22), (82, 58), (50, 92), (18, 58), (14, 22)], G).line((34, 50), (46, 62), (68, 38))


def vi_khuan():
    s = Sk().ellipse(50, 50, 28, 20, (170, 215, 110)).circle(42, 46, 3).circle(58, 46, 3).arc(50, 54, 6, 4, 20, 160)
    for k in range(8):
        a = k * math.pi / 4
        s.line((50 + 30 * math.cos(a), 50 + 22 * math.sin(a)), (50 + 42 * math.cos(a), 50 + 34 * math.sin(a)))
    return s


def bang_kiem():
    s = Sk().rect(18, 8, 82, 94, W, 4).rect(38, 4, 62, 14, GR, 3)
    for k in range(3):
        y = 30 + k * 22
        s.rect(26, y - 6, 38, y + 6).line((44, y), (74, y))
        s.line((27, y), (31, y + 4), (38, y - 6))
    return s


def dau_hoi():
    return Sk().circle(50, 50, 40, O).arc(50, 38, 12, 12, 180, 400).line((50, 50), (50, 60)).circle(50, 72, 2.5)


def muong():
    return Sk().ellipse(50, 26, 14, 20, GR).line((50, 46), (50, 94))


def can():
    return Sk().rect(14, 70, 86, 90, GR, 4).rect(22, 56, 78, 70, W, 3).line((40, 63), (60, 63)).ellipse(50, 50, 28, 8, (235, 240, 245))


LG = (95, 190, 110)     # xanh lá tươi
LY = (214, 196, 110)    # vàng úa
DK = (110, 90, 70)      # thâm


def _leaf(cx, cy, rx, ry, tilt=0.0, droop=0.0):
    pts = []
    for k in range(32):
        t = 2 * math.pi * k / 32
        x = rx * math.sin(t)
        y = -ry * math.cos(t)
        x += droop * (y + ry) ** 2 / (4 * ry)
        a = math.radians(tilt)
        pts.append((cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)))
    return pts


def la():
    s = Sk().poly(_leaf(50, 46, 24, 38), LG)
    s.line((50, 90), (50, 10))
    for k in range(4):
        y = 26 + k * 14
        s.line((50, y + 8), (36, y)).line((50, y + 8), (64, y))
    return s


def la_heo():
    s = Sk().poly(_leaf(46, 52, 20, 34, tilt=28, droop=18), LY)
    s.line((30, 92), (40, 70), (54, 44), (72, 30))
    s.circle(42, 58, 4, (170, 140, 80)).circle(58, 42, 3, (170, 140, 80))
    return s


def cong_rau():
    s = Sk().rect(42, 30, 58, 94, LG, 6)
    s.line((46, 36), (46, 88)).line((54, 36), (54, 88))
    s.poly(_leaf(36, 22, 12, 18, tilt=-30), LG).poly(_leaf(64, 22, 12, 18, tilt=30), LG)
    return s


def cong_tham():
    s = Sk().poly([(42, 30), (58, 30), (60, 94), (44, 94)], (150, 150, 90))
    s.rect(43, 66, 59, 94, DK, 4)
    s.poly(_leaf(34, 26, 11, 16, tilt=-50, droop=10), LY).poly(_leaf(66, 26, 11, 16, tilt=50, droop=-10), LY)
    s.circle(51, 50, 3, DK).circle(48, 76, 3)
    return s


def bo_rau():
    s = Sk()
    for dx, h, t in ((-18, 0, -18), (0, -6, 0), (18, 0, 18)):
        s.poly(_leaf(50 + dx, 30 + h, 13, 24, tilt=t), LG)
    for dx in (-8, 0, 8):
        s.line((50 + dx * 1.6, 50), (50 + dx * .5, 94))
    s.rect(38, 62, 62, 72, O, 3)
    return s


def ot():
    """Quả ớt: thân cong, to ở cuống, thon dần về đầu."""
    n = 24
    center, width = [], []
    for k in range(n + 1):
        t = k / n
        center.append((26 + 58 * t, 30 + 52 * t ** 1.7))
        width.append(11 * (1 - t) ** 0.8 + 1)
    up, down = [], []
    for k in range(n + 1):
        (x0, y0) = center[max(0, k - 1)]
        (x1, y1) = center[min(n, k + 1)]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy) or 1
        nx, ny = -dy / ln, dx / ln
        cx, cy = center[k]
        up.append((cx + nx * width[k], cy + ny * width[k]))
        down.append((cx - nx * width[k], cy - ny * width[k]))
    s = Sk().poly(up + down[::-1], R)
    s.ellipse(24, 28, 9, 7, G).line((22, 22), (18, 12), (24, 6))
    s.line((34, 30), (46, 34))
    return s


def mat_cat():
    s = Sk().rect(36, 30, 64, 94, LG, 4)
    s.ellipse(50, 30, 14, 7, (205, 235, 200))
    for dx in (-6, 0, 6):
        s.circle(50 + dx, 30, 1.6)
    return s


def mat_cat_tham():
    s = Sk().rect(36, 30, 64, 94, (150, 150, 90), 4)
    s.ellipse(50, 30, 14, 7, DK)
    s.line((40, 38), (41, 48)).line((50, 38), (50, 52)).line((60, 38), (59, 46))
    return s


SKETCHES = {
    "la": la, "la_heo": la_heo, "cong_rau": cong_rau, "cong_tham": cong_tham, "bo_rau": bo_rau, "ot": ot,
    "mat_cat": mat_cat, "mat_cat_tham": mat_cat_tham,
    "chai": chai, "chai_nuoc_mam": chai_nuoc_mam, "ly": ly, "bat_com": bat_com, "dua": dua, "trung": trung,
    "ca": ca, "thit": thit, "rau": rau, "ca_rot": ca_rot, "ca_chua": ca_chua, "tao": tao, "banh_mi": banh_mi,
    "lo_muoi": lo_muoi, "tu_lanh": tu_lanh, "noi": noi, "chao": chao, "dao": dao, "dong_ho": dong_ho,
    "nhiet_ke": nhiet_ke, "bong_den": bong_den, "tim": tim, "ngoi_sao": ngoi_sao, "mui_ten": mui_ten,
    "dau_tick": dau_tick, "dau_x": dau_x, "kinh_lup": kinh_lup, "nguoi": nguoi, "nha": nha, "mat_troi": mat_troi,
    "giot_nuoc": giot_nuoc, "xe": xe, "thung_rac": thung_rac, "gio_hang": gio_hang, "la_chan": la_chan,
    "vi_khuan": vi_khuan, "bang_kiem": bang_kiem, "dau_hoi": dau_hoi, "muong": muong, "can": can,
}


def _wobble(pts, seed):
    """Làm nét hơi run như vẽ tay (cố định theo seed)."""
    out = []
    for i, (x, y) in enumerate(pts):
        j = math.sin(i * 1.7 + seed * 3.1) * 0.6 + math.sin(i * 0.53 + seed) * 0.5
        out.append((x + j, y + math.cos(i * 1.3 + seed * 2.3) * 0.6))
    return out


def _densify(pts, step=3.0):
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        d = math.dist(a, b)
        n = max(1, int(d / step))
        for k in range(1, n + 1):
            out.append((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n))
    return out


@lru_cache(maxsize=64)
def get(name: str):
    """Trả (strokes, fills, tổng độ dài nét). Nét đã làm dày điểm và rung nhẹ."""
    sk = SKETCHES[name]()
    strokes = [_wobble(_densify(s), i) for i, s in enumerate(sk.strokes) if len(s) >= 2]
    lengths = [sum(math.dist(a, b) for a, b in zip(s, s[1:])) for s in strokes]
    return strokes, sk.fills, lengths
