"""Đồ vật phẳng (flat) dùng cho kiểu Người que. Mỗi hàm vẽ trong ô vuông cạnh s, tâm (cx, cy)."""
from __future__ import annotations

import math

from . import brand
from .aa import AALayer

INK = brand.INK
G, O, W = brand.GREEN, brand.ORANGE, brand.WHITE
RED = (226, 68, 56)
BLUE = (64, 150, 230)
YEL = (250, 200, 40)
BROWN = (150, 95, 50)
AMBER = (196, 120, 30)
LBLUE = (190, 225, 250)
PINK = (240, 150, 150)
LW = 0.035  # độ dày nét theo s


def _w(s):
    return max(2.0, s * LW)


def chai_nuoc_mam(a: AALayer, cx, cy, s):
    w = _w(s)
    a.rect((cx - s * .1, cy - s * .48, cx + s * .1, cy - s * .36), fill=RED, outline=INK, width=w, radius=s * .02)
    a.polygon([(cx - s * .08, cy - s * .36), (cx + s * .08, cy - s * .36), (cx + s * .2, cy - s * .2),
               (cx - s * .2, cy - s * .2)], fill=AMBER, outline=INK, width=w)
    a.rect((cx - s * .2, cy - s * .21, cx + s * .2, cy + s * .48), fill=AMBER, outline=INK, width=w, radius=s * .05)
    a.rect((cx - s * .17, cy - s * .02, cx + s * .17, cy + s * .3), fill=W, outline=INK, width=w * .7, radius=s * .03)
    a.rect((cx - s * .12, cy + s * .06, cx + s * .12, cy + s * .12), fill=G)
    a.rect((cx - s * .12, cy + s * .17, cx + s * .05, cy + s * .21), fill=O)


def chai_dau_an(a, cx, cy, s):
    w = _w(s)
    a.rect((cx - s * .08, cy - s * .48, cx + s * .08, cy - s * .38), fill=G, outline=INK, width=w, radius=s * .02)
    a.polygon([(cx - s * .07, cy - s * .38), (cx + s * .07, cy - s * .38), (cx + s * .19, cy - s * .18),
               (cx - s * .19, cy - s * .18)], fill=YEL, outline=INK, width=w)
    a.rect((cx - s * .19, cy - s * .19, cx + s * .19, cy + s * .48), fill=YEL, outline=INK, width=w, radius=s * .06)
    a.rect((cx - s * .15, cy, cx + s * .15, cy + s * .26), fill=W, outline=INK, width=w * .7, radius=s * .03)


def goi_muoi(a, cx, cy, s):
    w = _w(s)
    a.polygon([(cx - s * .3, cy - s * .38), (cx + s * .3, cy - s * .38), (cx + s * .34, cy + s * .42),
               (cx - s * .34, cy + s * .42)], fill=W, outline=INK, width=w)
    a.rect((cx - s * .3, cy - s * .38, cx + s * .3, cy - s * .28), fill=BLUE, outline=INK, width=w * .8)
    a.text((cx, cy + s * .06), "MUỐI", brand.font("black", int(s * .16 * a.k)), BLUE)
    for i in range(5):
        a.circle(cx - s * .16 + i * s * .08, cy + s * .26, s * .018, fill=LBLUE)


def lo_muoi(a, cx, cy, s):
    w = _w(s)
    a.rect((cx - s * .17, cy - s * .2, cx + s * .17, cy + s * .45), fill=W, outline=INK, width=w, radius=s * .06)
    a.ellipse((cx - s * .17, cy - s * .42, cx + s * .17, cy - s * .08), fill=(200, 205, 210), outline=INK, width=w)
    for dx in (-.06, 0, .06):
        a.circle(cx + dx * s, cy - s * .27, s * .015, fill=INK)
    a.rect((cx - s * .17, cy + s * .05, cx + s * .17, cy + s * .2), fill=G)


def trung(a, cx, cy, s):
    a.ellipse((cx - s * .26, cy - s * .38, cx + s * .26, cy + s * .34), fill=(255, 244, 225), outline=INK, width=_w(s))
    a.ellipse((cx - s * .14, cy - s * .24, cx - s * .04, cy - s * .08), fill=W)


def ca(a, cx, cy, s):
    w = _w(s)
    a.polygon([(cx + s * .22, cy), (cx + s * .46, cy - s * .2), (cx + s * .46, cy + s * .2)], fill=BLUE, outline=INK, width=w)
    a.ellipse((cx - s * .44, cy - s * .2, cx + s * .28, cy + s * .2), fill=BLUE, outline=INK, width=w)
    a.circle(cx - s * .28, cy - s * .04, s * .04, fill=W, outline=INK, width=w * .6)
    a.arc((cx - s * .1, cy - s * .16, cx + s * .1, cy + s * .16), 280, 80, INK, w * .7)


def thit(a, cx, cy, s):
    w = _w(s)
    a.ellipse((cx - s * .42, cy - s * .28, cx + s * .36, cy + s * .3), fill=(230, 95, 95), outline=INK, width=w)
    a.ellipse((cx - s * .3, cy - s * .16, cx + s * .2, cy + s * .16), fill=(250, 170, 160))
    a.line([(cx + s * .3, cy), (cx + s * .48, cy - s * .06)], W, s * .07)
    a.circle(cx + s * .48, cy - s * .06, s * .06, fill=W, outline=INK, width=w * .6)


def rau(a, cx, cy, s):
    w = _w(s)
    for dx, h in ((-.18, .38), (0, .46), (.18, .38)):
        a.ellipse((cx + dx * s - s * .13, cy - h * s, cx + dx * s + s * .13, cy + s * .1), fill=G, outline=INK, width=w)
        a.line([(cx + dx * s, cy - h * s + s * .1), (cx + dx * s, cy + s * .1)], brand.GREEN_DARK, w * .7)
    a.rect((cx - s * .12, cy + s * .08, cx + s * .12, cy + s * .44), fill=(230, 240, 220), outline=INK, width=w, radius=s * .04)


def ca_rot(a, cx, cy, s):
    w = _w(s)
    a.polygon([(cx - s * .16, cy - s * .26), (cx + s * .16, cy - s * .26), (cx, cy + s * .46)], fill=O, outline=INK, width=w)
    for dx in (-.08, 0, .08):
        a.line([(cx, cy - s * .26), (cx + dx * s * 2, cy - s * .46)], G, w * 1.4)


def ca_chua(a, cx, cy, s):
    a.circle(cx, cy + s * .04, s * .34, fill=RED, outline=INK, width=_w(s))
    a.polygon([(cx - s * .14, cy - s * .3), (cx, cy - s * .22), (cx + s * .14, cy - s * .3), (cx, cy - s * .36)],
              fill=G, outline=INK, width=_w(s) * .6)
    a.ellipse((cx - s * .2, cy - s * .14, cx - s * .08, cy - s * .02), fill=(255, 150, 140))


def tao(a, cx, cy, s):
    a.circle(cx - s * .1, cy + s * .06, s * .28, fill=RED, outline=INK, width=_w(s))
    a.circle(cx + s * .1, cy + s * .06, s * .28, fill=RED, outline=INK, width=_w(s))
    a.ellipse((cx - s * .3, cy - s * .16, cx + s * .3, cy + s * .34), fill=RED)
    a.line([(cx, cy - s * .2), (cx + s * .04, cy - s * .4)], BROWN, _w(s) * 1.2)
    a.ellipse((cx + s * .05, cy - s * .42, cx + s * .25, cy - s * .3), fill=G, outline=INK, width=_w(s) * .6)


def banh_mi(a, cx, cy, s):
    w = _w(s)
    a.ellipse((cx - s * .46, cy - s * .18, cx + s * .46, cy + s * .2), fill=(232, 170, 90), outline=INK, width=w)
    for k in range(3):
        x = cx - s * .2 + k * s * .2
        a.line([(x - s * .06, cy - s * .08), (x + s * .06, cy + s * .02)], (200, 130, 60), w)


def bat_com(a, cx, cy, s):
    w = _w(s)
    a.ellipse((cx - s * .36, cy - s * .2, cx + s * .36, cy + s * .02), fill=W, outline=INK, width=w)
    for i in range(7):
        a.ellipse((cx - s * .3 + i * s * .09, cy - s * .2, cx - s * .24 + i * s * .09, cy - s * .12), fill=(240, 240, 235))
    a.polygon([(cx - s * .4, cy - s * .08), (cx + s * .4, cy - s * .08), (cx + s * .24, cy + s * .3), (cx - s * .24, cy + s * .3)],
              fill=BLUE, outline=INK, width=w)
    a.line([(cx + s * .1, cy - s * .5), (cx + s * .4, cy - s * .12)], BROWN, w)
    a.line([(cx + s * .18, cy - s * .52), (cx + s * .44, cy - s * .16)], BROWN, w)


def ly_nuoc(a, cx, cy, s):
    w = _w(s)
    a.polygon([(cx - s * .24, cy - s * .4), (cx + s * .24, cy - s * .4), (cx + s * .18, cy + s * .42), (cx - s * .18, cy + s * .42)],
              fill=(235, 245, 252), outline=INK, width=w)
    a.polygon([(cx - s * .215, cy - s * .1), (cx + s * .215, cy - s * .1), (cx + s * .18, cy + s * .4), (cx - s * .18, cy + s * .4)],
              fill=LBLUE)


def dong_ho(a, cx, cy, s):
    a.circle(cx, cy, s * .38, fill=W, outline=INK, width=_w(s) * 1.3)
    for k in range(12):
        ang = k * math.pi / 6
        a.circle(cx + math.sin(ang) * s * .3, cy - math.cos(ang) * s * .3, s * .02, fill=INK)
    a.line([(cx, cy), (cx, cy - s * .24)], INK, _w(s))
    a.line([(cx, cy), (cx + s * .16, cy + s * .06)], O, _w(s))
    a.circle(cx, cy, s * .03, fill=INK)


def tu_lanh(a, cx, cy, s):
    w = _w(s)
    a.rect((cx - s * .28, cy - s * .48, cx + s * .28, cy + s * .48), fill=(235, 244, 250), outline=INK, width=w, radius=s * .05)
    a.line([(cx - s * .28, cy - s * .12), (cx + s * .28, cy - s * .12)], INK, w)
    a.line([(cx - s * .2, cy - s * .36), (cx - s * .2, cy - s * .22)], INK, w * 1.2)
    a.line([(cx - s * .2, cy), (cx - s * .2, cy + s * .2)], INK, w * 1.2)
    fx, fy, r = cx + s * .06, cy - s * .3, s * .07
    for k in range(3):
        ang = k * math.pi / 3
        a.line([(fx - math.cos(ang) * r, fy - math.sin(ang) * r), (fx + math.cos(ang) * r, fy + math.sin(ang) * r)],
               BLUE, w * .8)


def noi(a, cx, cy, s):
    w = _w(s)
    a.rect((cx - s * .36, cy - s * .16, cx + s * .36, cy + s * .34), fill=(170, 180, 190), outline=INK, width=w, radius=s * .06)
    a.rect((cx - s * .42, cy - s * .22, cx + s * .42, cy - s * .12), fill=(140, 150, 160), outline=INK, width=w, radius=s * .03)
    a.line([(cx - s * .46, cy - s * .04), (cx - s * .36, cy - s * .04)], INK, w * 1.5)
    a.line([(cx + s * .36, cy - s * .04), (cx + s * .46, cy - s * .04)], INK, w * 1.5)
    for dx in (-.14, 0, .14):
        a.arc((cx + dx * s - s * .05, cy - s * .5, cx + dx * s + s * .05, cy - s * .28), 90, 270, (180, 190, 200), w)


def chao_chien(a, cx, cy, s):
    w = _w(s)
    a.ellipse((cx - s * .36, cy - s * .16, cx + s * .2, cy + s * .14), fill=(60, 64, 70), outline=INK, width=w)
    a.line([(cx + s * .18, cy), (cx + s * .48, cy - s * .08)], BROWN, s * .07)
    a.circle(cx - s * .08, cy - s * .01, s * .08, fill=W)
    a.circle(cx - s * .08, cy - s * .01, s * .035, fill=YEL)


def dao(a, cx, cy, s):
    w = _w(s)
    a.polygon([(cx - s * .44, cy + s * .04), (cx + s * .08, cy - s * .12), (cx + s * .1, cy + s * .08), (cx - s * .3, cy + s * .1)],
              fill=(210, 215, 220), outline=INK, width=w)
    a.rect((cx + s * .08, cy - s * .09, cx + s * .44, cy + s * .07), fill=BROWN, outline=INK, width=w, radius=s * .04)


def thot(a, cx, cy, s):
    a.rect((cx - s * .44, cy - s * .2, cx + s * .44, cy + s * .2), fill=(214, 168, 110), outline=INK, width=_w(s), radius=s * .08)
    a.circle(cx + s * .34, cy - s * .08, s * .04, fill=(180, 130, 80))


def xe_o_to(a, cx, cy, s):
    w = _w(s)
    a.polygon([(cx - s * .26, cy - s * .08), (cx - s * .14, cy - s * .3), (cx + s * .16, cy - s * .3), (cx + s * .3, cy - s * .08)],
              fill=LBLUE, outline=INK, width=w)
    a.rect((cx - s * .48, cy - s * .1, cx + s * .48, cy + s * .16), fill=O, outline=INK, width=w, radius=s * .07)
    for dx in (-.28, .28):
        a.circle(cx + dx * s, cy + s * .18, s * .1, fill=INK)
        a.circle(cx + dx * s, cy + s * .18, s * .04, fill=(200, 200, 200))


def thung_rac(a, cx, cy, s):
    w = _w(s)
    a.polygon([(cx - s * .26, cy - s * .26), (cx + s * .26, cy - s * .26), (cx + s * .2, cy + s * .46), (cx - s * .2, cy + s * .46)],
              fill=G, outline=INK, width=w)
    a.rect((cx - s * .32, cy - s * .36, cx + s * .32, cy - s * .26), fill=brand.GREEN_DARK, outline=INK, width=w, radius=s * .03)
    for dx in (-.1, 0, .1):
        a.line([(cx + dx * s, cy - s * .14), (cx + dx * s * .8, cy + s * .34)], brand.GREEN_DARK, w)


def nhiet_ke(a, cx, cy, s, level=0.6):
    w = _w(s)
    a.rect((cx - s * .07, cy - s * .46, cx + s * .07, cy + s * .26), fill=W, outline=INK, width=w, radius=s * .07)
    a.circle(cx, cy + s * .32, s * .13, fill=RED, outline=INK, width=w)
    top = cy + s * .26 - level * s * .66
    a.rect((cx - s * .03, top, cx + s * .03, cy + s * .3), fill=RED)
    for k in range(5):
        y = cy - s * .38 + k * s * .14
        a.line([(cx + s * .07, y), (cx + s * .14, y)], INK, w * .6)


def kinh_lup(a, cx, cy, s):
    w = _w(s)
    a.line([(cx + s * .12, cy + s * .12), (cx + s * .42, cy + s * .42)], BROWN, s * .1)
    a.circle(cx - s * .08, cy - s * .08, s * .28, fill=(225, 242, 252), outline=INK, width=w * 1.6)
    a.arc((cx - s * .26, cy - s * .26, cx + s * .1, cy + s * .1), 200, 250, W, w * 1.4)


def dau_hoi(a, cx, cy, s):
    a.circle(cx, cy, s * .4, fill=O)
    a.text((cx, cy + s * .02), "?", brand.font("black", int(s * .56 * a.k)), W)


def dau_cham_than(a, cx, cy, s):
    a.circle(cx, cy, s * .4, fill=RED)
    a.text((cx, cy + s * .02), "!", brand.font("black", int(s * .56 * a.k)), W)


def bong_den(a, cx, cy, s):
    w = _w(s)
    for k in range(7):
        ang = -math.pi / 2 + (k - 3) * 0.42
        a.line([(cx + math.cos(ang) * s * .36, cy - s * .08 + math.sin(ang) * s * .36),
                (cx + math.cos(ang) * s * .48, cy - s * .08 + math.sin(ang) * s * .48)], O, w)
    a.circle(cx, cy - s * .08, s * .26, fill=YEL, outline=INK, width=w)
    a.rect((cx - s * .12, cy + s * .14, cx + s * .12, cy + s * .34), fill=(170, 180, 190), outline=INK, width=w, radius=s * .03)


def tim(a, cx, cy, s):
    pts = []
    for k in range(60):
        t = k / 60 * 2 * math.pi
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * s * .026, cy - y * s * .026))
    a.polygon(pts, fill=RED, outline=INK, width=_w(s))


def canh_bao(a, cx, cy, s):
    a.polygon([(cx, cy - s * .42), (cx + s * .46, cy + s * .38), (cx - s * .46, cy + s * .38)], fill=YEL, outline=INK, width=_w(s) * 1.3)
    a.text((cx, cy + s * .1), "!", brand.font("black", int(s * .44 * a.k)), INK)


def dau_tick(a, cx, cy, s):
    a.circle(cx, cy, s * .4, fill=G)
    a.line([(cx - s * .18, cy), (cx - s * .04, cy + s * .14), (cx + s * .2, cy - s * .14)], W, s * .08)


def dau_x(a, cx, cy, s):
    a.circle(cx, cy, s * .4, fill=RED)
    a.line([(cx - s * .15, cy - s * .15), (cx + s * .15, cy + s * .15)], W, s * .08)
    a.line([(cx + s * .15, cy - s * .15), (cx - s * .15, cy + s * .15)], W, s * .08)


def vi_khuan(a, cx, cy, s):
    w = _w(s)
    for k in range(8):
        ang = k * math.pi / 4
        a.line([(cx + math.cos(ang) * s * .26, cy + math.sin(ang) * s * .2),
                (cx + math.cos(ang) * s * .4, cy + math.sin(ang) * s * .34)], (120, 170, 60), w)
    a.ellipse((cx - s * .3, cy - s * .22, cx + s * .3, cy + s * .22), fill=(150, 200, 80), outline=INK, width=w)
    a.circle(cx - s * .1, cy - s * .04, s * .05, fill=W)
    a.circle(cx + s * .1, cy - s * .04, s * .05, fill=W)
    a.circle(cx - s * .1, cy - s * .04, s * .02, fill=INK)
    a.circle(cx + s * .1, cy - s * .04, s * .02, fill=INK)


def gio_hang(a, cx, cy, s):
    w = _w(s)
    a.line([(cx - s * .46, cy - s * .32), (cx - s * .34, cy - s * .32), (cx - s * .22, cy + s * .16), (cx + s * .32, cy + s * .16)], INK, w * 1.3)
    a.polygon([(cx - s * .3, cy - s * .2), (cx + s * .42, cy - s * .2), (cx + s * .34, cy + s * .06), (cx - s * .24, cy + s * .06)],
              fill=G, outline=INK, width=w)
    a.circle(cx - s * .16, cy + s * .28, s * .07, fill=INK)
    a.circle(cx + s * .26, cy + s * .28, s * .07, fill=INK)


PROPS = {
    "chai_nuoc_mam": chai_nuoc_mam, "chai_dau_an": chai_dau_an, "goi_muoi": goi_muoi, "lo_muoi": lo_muoi,
    "trung": trung, "ca": ca, "thit": thit, "rau": rau, "ca_rot": ca_rot, "ca_chua": ca_chua, "tao": tao,
    "banh_mi": banh_mi, "bat_com": bat_com, "ly_nuoc": ly_nuoc, "dong_ho": dong_ho, "tu_lanh": tu_lanh,
    "noi": noi, "chao_chien": chao_chien, "dao": dao, "thot": thot, "xe_o_to": xe_o_to, "thung_rac": thung_rac,
    "nhiet_ke": nhiet_ke, "kinh_lup": kinh_lup, "dau_hoi": dau_hoi, "dau_cham_than": dau_cham_than,
    "bong_den": bong_den, "tim": tim, "canh_bao": canh_bao, "dau_tick": dau_tick, "dau_x": dau_x,
    "vi_khuan": vi_khuan, "gio_hang": gio_hang,
}


def draw_prop(a: AALayer, name: str, cx: float, cy: float, s: float) -> None:
    PROPS[name](a, cx, cy, s)
