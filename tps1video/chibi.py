"""Video hoạt hình chibi (nhân vật vẽ sẵn từ Canva, tách nền) cho Reel giáo dục.

Nhân vật là ảnh PNG trong suốt; chuyển động làm bằng code: nhún, thở, lắc đầu, đi,
chìm dần xuống nước (phần dưới mặt nước được phủ lớp nước), bong bóng, nước bắn "tõm",
dấu hỏi, biển báo, phao. Mỗi kỹ năng có vòng số vàng + tiêu đề; phụ đề chạy theo giọng đọc.
Nhạc nền ukulele + chuông tự tổng hợp, tiếng động tự tổng hợp (tõm, còi, ting).

Dùng:  python -m tps1video.chibi examples/hve_an_toan_duoi_nuoc.json [--xem]
"""
from __future__ import annotations

import json
import math
import multiprocessing as mp
import re
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import brand
from .anim import back_out, clamp, ease_in_out, ease_out, prog

W, H, FPS = 1080, 1920, 30
FONT_XB = str(brand.FONT_DIR / "BeVietnamPro_800ExtraBold.ttf")
FONT_B = str(brand.FONT_DIR / "BeVietnamPro_700Bold.ttf")
BLUE = (55, 87, 182)        # #3757B6
YELLOW = (239, 196, 61)     # #EFC43D
NAVY = (22, 36, 84)
XFADE = 0.3
LEAD = 0.3                   # cảnh mới vào trước câu đọc


@lru_cache(maxsize=64)
def _font(path: str, size: int):
    return ImageFont.truetype(path, size)


# ---------------- tài nguyên ----------------

G: dict = {}   # dữ liệu dùng chung cho tiến trình con


@lru_cache(maxsize=64)
def sprite(name: str, height: int, flip: bool = False) -> Image.Image:
    im = Image.open(G["base"] / G["chars"][name]).convert("RGBA")
    w = max(1, round(im.width * height / im.height))
    im = im.resize((w, height), Image.LANCZOS)
    return im.transpose(Image.FLIP_LEFT_RIGHT) if flip else im


@lru_cache(maxsize=8)
def background(key: str) -> np.ndarray:
    """Nền cắt đúng khung 1080x1920: ảnh gốc nhân scale, dịch (ox, oy)."""
    spec = G["backgrounds"][key]
    im = Image.open(G["base"] / spec["image"]).convert("RGB")
    s = spec.get("scale", 1.0)
    big = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    canvas = Image.new("RGB", (W, H), (170, 225, 240))
    canvas.paste(big, (round(spec.get("ox", 0)), round(spec.get("oy", 0))))
    return np.asarray(canvas)


def bg_frame(key: str, z: float) -> np.ndarray:
    """Zoom rất chậm (tối đa 2.5%) quanh điểm neo trên mặt nước để nhân vật không bị lệch."""
    big = background(key)
    spec = G["backgrounds"][key]
    ax, ay = W / 2, spec.get("anchor", 1340)
    k = 1 + 0.025 * z
    im = Image.fromarray(big)
    # ánh xạ: điểm khung (x,y) lấy từ nền tại ax + (x-ax)/k
    a = 1 / k
    out = im.transform((W, H), Image.AFFINE, (a, 0, ax - ax * a, 0, a, ay - ay * a), resample=Image.BILINEAR)
    return np.asarray(out).astype(np.float32)


@lru_cache(maxsize=1)
def corner_logo() -> Image.Image:
    """Logo HVE (đã tách nền) + dòng chữ, đặt thẳng lên hình: không khung nền,
    chỉ viền trắng mảnh kiểu sticker và bóng mờ để nổi trên mọi nền."""
    logo = Image.open(G["base"] / G["logo"]).convert("RGBA")
    lh = 112
    logo = logo.resize((round(logo.width * lh / logo.height), lh), Image.LANCZOS)
    f = _font(FONT_XB, 27)
    text = G.get("logo_text", "Huy Võ Education")
    tw = f.getbbox(text)[2]
    pad = 24
    cw, ch = max(tw, logo.width) + 2 * pad, lh + 52 + 2 * pad
    art = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    art.alpha_composite(logo, ((cw - logo.width) // 2, pad))
    d = ImageDraw.Draw(art)
    d.text((cw // 2, pad + lh + 8), text, font=f, fill=BLUE, anchor="mt",
           stroke_width=5, stroke_fill=(255, 255, 255))
    # viền trắng quanh hình logo (giãn kênh alpha)
    a = art.getchannel("A")
    ring = a.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(1))
    edge = Image.new("RGBA", art.size, (255, 255, 255, 0))
    edge.putalpha(ring)
    # bóng mờ phía dưới
    sh = Image.new("RGBA", art.size, (10, 30, 60, 0))
    sh.putalpha(ring.point(lambda v: v * 0.45).filter(ImageFilter.GaussianBlur(7)))
    out = Image.new("RGBA", art.size, (0, 0, 0, 0))
    out.alpha_composite(sh, (0, 4))
    out.alpha_composite(edge)
    out.alpha_composite(art)
    return out


# ---------------- tiện ích vẽ ----------------

def paste_char(fr: np.ndarray, bg: np.ndarray, name: str, cx: float, foot: float, height: int,
               flip=False, sx=1.0, sy=1.0, rot=0.0, water=None, under_a=0.55, alpha=1.0):
    """Dán nhân vật (chân tại foot, giữa tại cx). water(x)->y mặt nước: phần dưới bị phủ nước."""
    sp = sprite(name, height, flip)
    if sx != 1.0 or sy != 1.0:
        sp = sp.resize((max(1, round(sp.width * sx)), max(1, round(sp.height * sy))), Image.BILINEAR)
    if rot:
        # xoay quanh chân
        pad = Image.new("RGBA", (sp.width, sp.height * 2), (0, 0, 0, 0))
        pad.paste(sp, (0, 0))
        pad = pad.rotate(rot, resample=Image.BICUBIC, expand=True, center=(sp.width / 2, sp.height))
        x0 = round(cx - pad.width / 2)
        y0 = round(foot - pad.height / 2)
        sp = pad
    else:
        x0 = round(cx - sp.width / 2)
        y0 = round(foot - sp.height)
    a = np.asarray(sp).astype(np.float32)
    # cắt vào khung
    fx0, fy0 = max(0, x0), max(0, y0)
    fx1, fy1 = min(W, x0 + sp.width), min(H, y0 + sp.height)
    if fx1 <= fx0 or fy1 <= fy0:
        return
    a = a[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0]
    ca = a[..., 3:4] / 255 * alpha
    reg = fr[fy0:fy1, fx0:fx1]
    reg[:] = reg * (1 - ca) + a[..., :3] * ca
    if water is not None:
        xs = np.arange(fx0, fx1)
        wl = water(xs)  # mặt nước theo cột
        ys = np.arange(fy0, fy1)[:, None]
        below = (ys > wl[None, :]).astype(np.float32)[..., None]
        edge = (np.abs(ys - wl[None, :]) < 3.5).astype(np.float32)[..., None] * (ca > 0.3)
        tint = bg[fy0:fy1, fx0:fx1] * 0.75 + np.array([120, 210, 235], np.float32) * 0.25
        k = below * under_a * np.minimum(1, ca * 3)
        reg[:] = reg * (1 - k) + tint * k
        reg[:] = reg * (1 - edge * 0.7) + 255 * edge * 0.7


def overlay(fr: np.ndarray, im: Image.Image, x: int, y: int, alpha=1.0):
    a = np.asarray(im).astype(np.float32)
    fx0, fy0 = max(0, x), max(0, y)
    fx1, fy1 = min(W, x + im.width), min(H, y + im.height)
    if fx1 <= fx0 or fy1 <= fy0:
        return
    a = a[fy0 - y:fy1 - y, fx0 - x:fx1 - x]
    ca = a[..., 3:4] / 255 * alpha
    reg = fr[fy0:fy1, fx0:fx1]
    reg[:] = reg * (1 - ca) + a[..., :3] * ca


def layer() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def scaled(im: Image.Image, s: float) -> Image.Image:
    if s <= 0.01:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    return im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.BICUBIC)


def wave_fn(y0: float, t: float, amp=6.0):
    return lambda xs: y0 + amp * np.sin(xs / 70 + t * 2.6) + amp * 0.5 * np.sin(xs / 31 - t * 3.7)


def wrap(text: str, f, max_w: int) -> list[str]:
    if "\n" in text:
        return [ln for part in text.split("\n") for ln in wrap(part, f, max_w)]
    words, lines, cur = text.split(), [], ""
    for w in words:
        nxt = (cur + " " + w).strip()
        if f.getbbox(nxt)[2] <= max_w or not cur:
            cur = nxt
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


# ---------------- thành phần giao diện ----------------

@lru_cache(maxsize=32)
def heading_card(num: str, text: str, big: bool = False, size: int = 60) -> Image.Image:
    """Vòng số vàng + thẻ trắng chữ xanh HVE (hoặc tiêu đề lớn hook khi num='')."""
    if big:
        f = _font(FONT_XB, 76)
        lines = wrap(text, f, 920)
        lh = 94
        cw, ch = 980, lh * len(lines) + 70
        im = Image.new("RGBA", (cw + 40, ch + 50), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((26, 34, cw + 26, ch + 34), 44, fill=(10, 30, 70, 80))
        im = im.filter(ImageFilter.GaussianBlur(10))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((20, 20, cw + 20, ch + 20), 44, fill=(255, 255, 255, 250))
        d.rounded_rectangle((20, ch + 8, cw + 20, ch + 20), 8, fill=YELLOW)
        for i, ln in enumerate(lines):
            col = BLUE if i < len(lines) - 1 else (233, 120, 30)
            d.text((20 + cw // 2, 20 + 38 + i * lh), ln, font=f, fill=col, anchor="mt")
        return im
    f = _font(FONT_XB, size)
    lines = wrap(text, f, 740)
    lh = round(size * 1.2)
    r = 82
    th = lh * len(lines) + 48
    cw = 850
    total_w = r * 2 + cw - 30
    hh = max(th, r * 2)
    im = Image.new("RGBA", (total_w + 50, hh + 50), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cy = 20 + hh // 2
    d.rounded_rectangle((20 + r * 2 - 40, cy - th // 2 + 8, 20 + total_w, cy + th // 2 + 8), 34,
                        fill=(10, 30, 70, 80))
    d.ellipse((24, cy - r + 8, 24 + 2 * r, cy + r + 8), fill=(10, 30, 70, 80))
    im = im.filter(ImageFilter.GaussianBlur(9))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((20 + r * 2 - 40, cy - th // 2, 20 + total_w, cy + th // 2), 34, fill=(255, 255, 255, 250))
    tx = 20 + r * 2 + 20
    for i, ln in enumerate(lines):
        d.text((tx, cy - lh * len(lines) / 2 + i * lh + 6), ln, font=f, fill=BLUE)
    d.ellipse((20, cy - r, 20 + 2 * r, cy + r), fill=YELLOW, outline=(255, 255, 255), width=8)
    d.text((20 + r, cy + 4), num, font=_font(FONT_XB, 104), fill=NAVY, anchor="mm")
    return im


@lru_cache(maxsize=64)
def subtitle_img(text: str) -> Image.Image:
    f = _font(FONT_B, 50)
    lines = wrap(text, f, 900)
    lh = 64
    tw = max(f.getbbox(ln)[2] for ln in lines)
    cw, ch = tw + 64, lh * len(lines) + 34
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, cw - 1, ch - 1), 26, fill=BLUE + (205,))
    for i, ln in enumerate(lines):
        d.text((cw // 2, 17 + i * lh + lh // 2), ln, font=f, fill=(255, 255, 255), anchor="mm")
    return im


@lru_cache(maxsize=16)
def pill(text: str, good: bool) -> Image.Image:
    f = _font(FONT_XB, 42)
    mark = "✓" if good else "✗"
    col = (46, 160, 90) if good else (222, 64, 64)
    tw = f.getbbox(text)[2]
    cw, ch = tw + 130, 84
    im = Image.new("RGBA", (cw + 20, ch + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((10, 14, cw + 10, ch + 14), 42, fill=(10, 30, 70, 70))
    im = im.filter(ImageFilter.GaussianBlur(6))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((10, 10, cw + 10, ch + 10), 42, fill=(255, 255, 255, 250), outline=col, width=5)
    d.ellipse((22, 20, 86, 84), fill=col)
    _mark(d, 54, 52, good)
    d.text((104, 10 + ch // 2), text, font=f, fill=col, anchor="lm")
    return im


def _mark(d, cx, cy, good, s=1.0, col=(255, 255, 255), w=8):
    if good:
        d.line([(cx - 16 * s, cy + 1 * s), (cx - 4 * s, cy + 13 * s), (cx + 17 * s, cy - 12 * s)],
               fill=col, width=round(w * s), joint="curve")
    else:
        d.line([(cx - 13 * s, cy - 13 * s), (cx + 13 * s, cy + 13 * s)], fill=col, width=round(w * s))
        d.line([(cx - 13 * s, cy + 13 * s), (cx + 13 * s, cy - 13 * s)], fill=col, width=round(w * s))


@lru_cache(maxsize=4)
def check_stamp() -> Image.Image:
    im = Image.new("RGBA", (220, 220), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((14, 18, 206, 210), fill=(10, 40, 30, 70))
    im = im.filter(ImageFilter.GaussianBlur(6))
    d = ImageDraw.Draw(im)
    d.ellipse((10, 10, 200, 200), fill=(46, 170, 96), outline=(255, 255, 255), width=10)
    _mark(d, 105, 108, True, s=3.0, w=9)
    return im


@lru_cache(maxsize=8)
def qmark(col: tuple, size: int) -> Image.Image:
    f = _font(FONT_XB, size)
    im = Image.new("RGBA", (size + 30, round(size * 1.35)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.text((im.width // 2, im.height // 2), "?", font=f, fill=col, anchor="mm",
           stroke_width=8, stroke_fill=(255, 255, 255))
    return im


@lru_cache(maxsize=4)
def deep_sign() -> Image.Image:
    im = Image.new("RGBA", (380, 560), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((176, 200, 204, 560), 10, fill=(150, 160, 175), outline=(90, 100, 115), width=4)
    d.rounded_rectangle((10, 10, 370, 270), 30, fill=(255, 216, 60), outline=(205, 40, 40), width=14)
    # tam giác cảnh báo
    d.polygon([(190, 34), (238, 112), (142, 112)], fill=(205, 40, 40))
    d.text((190, 80), "!", font=_font(FONT_XB, 58), fill=(255, 230, 90), anchor="mm")
    d.text((190, 160), "KHU VỰC", font=_font(FONT_XB, 50), fill=(170, 25, 25), anchor="mm")
    d.text((190, 218), "SÂU", font=_font(FONT_XB, 62), fill=(170, 25, 25), anchor="mm")
    return im


@lru_cache(maxsize=4)
def bubble_speech(text: str) -> Image.Image:
    f = _font(FONT_XB, 50)
    lines = text.split("\n")
    tw = max(f.getbbox(ln)[2] for ln in lines)
    cw, ch = tw + 70, 66 * len(lines) + 40
    im = Image.new("RGBA", (cw + 20, ch + 70), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((10, 10, cw + 10, ch + 10), 40, fill=(255, 255, 255), outline=BLUE, width=6)
    d.polygon([(60, ch + 4), (110, ch + 4), (44, ch + 62)], fill=(255, 255, 255), outline=None)
    d.line([(60, ch + 10), (44, ch + 62), (110, ch + 10)], fill=BLUE, width=6)
    for i, ln in enumerate(lines):
        d.text((10 + cw // 2, 30 + i * 66 + 33), ln, font=f, fill=(222, 64, 64), anchor="mm")
    return im


@lru_cache(maxsize=2)
def ring_float(size: int) -> Image.Image:
    s = 4
    R = size * s
    im = Image.new("RGBA", (R, R), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((0, 0, R - 1, R - 1), fill=(255, 255, 255), outline=(60, 70, 90), width=3 * s)
    for k in range(4):
        a0 = k * 90 + 20
        d.pieslice((0, 0, R - 1, R - 1), a0, a0 + 45, fill=(240, 90, 70))
    hole = R * 0.42
    d.ellipse((R / 2 - hole / 2, R / 2 - hole / 2, R / 2 + hole / 2, R / 2 + hole / 2), fill=(0, 0, 0, 0),
              outline=(60, 70, 90), width=3 * s)
    d.ellipse((R * 0.18, R * 0.12, R * 0.42, R * 0.24), fill=(255, 255, 255, 140))
    return im.resize((size, size), Image.LANCZOS)


def draw_friend(L: Image.Image, cx: float, wl: float, t: float, wave_amt: float):
    """Bạn nhỏ chibi dưới nước: đầu đội mũ bơi vàng + tay giơ vẫy. Vẽ trên lớp L (chưa phủ nước)."""
    s = 4
    sz, szw = 300, 400
    im = Image.new("RGBA", (szw * s, sz * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    S = lambda *v: tuple(round(x * s) for x in v)
    skin, line = (255, 222, 196), (70, 50, 45)
    # tay giơ (vẫy)
    ang = math.radians(2 + 14 * math.sin(t * 9) * wave_amt)
    ax0, ay0 = 222, 236
    ax1, ay1 = ax0 + 170 * math.sin(ang), ay0 - 170 * math.cos(ang)
    d.line([S(ax0, ay0), S(ax1, ay1)], fill=line, width=34 * s)
    d.line([S(ax0, ay0), S(ax1, ay1)], fill=skin, width=26 * s)
    d.ellipse(S(ax1 - 24, ay1 - 26, ax1 + 24, ay1 + 22), fill=skin, outline=line, width=3 * s)
    # đầu
    d.ellipse(S(70, 110, 210, 250), fill=skin, outline=line, width=4 * s)
    # mũ bơi
    d.chord(S(66, 100, 214, 230), 180, 360, fill=(255, 205, 40), outline=line, width=4 * s)
    d.line([S(70, 165), S(210, 165)], fill=line, width=3 * s)
    d.arc(S(100, 116, 150, 150), 200, 300, fill=(255, 245, 170), width=6 * s)
    # mắt lo lắng
    for ex in (112, 168):
        d.ellipse(S(ex - 13, 182, ex + 13, 212), fill=(60, 40, 35))
        d.ellipse(S(ex - 6, 187, ex + 3, 196), fill=(255, 255, 255))
    d.line([S(98, 176), S(122, 170)], fill=line, width=4 * s)
    d.line([S(182, 176), S(158, 170)], fill=line, width=4 * s)
    d.ellipse(S(132, 220, 148, 238), fill=(200, 70, 80), outline=line, width=2 * s)
    d.ellipse(S(88, 205, 104, 215), fill=(255, 160, 160))
    d.ellipse(S(176, 205, 192, 215), fill=(255, 160, 160))
    k = 1.45
    im = im.resize((round(szw * k), round(sz * k)), Image.LANCZOS)
    # chìm tới cằm: mặt nước ở y ~ 232 của hình
    L.alpha_composite(im, (round(cx - 140 * k), round(wl - 232 * k)))


def ripple(d: ImageDraw.ImageDraw, cx, cy, t, n=3, rx=120, ry=26, period=1.4, col=(255, 255, 255)):
    for k in range(n):
        p = ((t / period) + k / n) % 1.0
        a = round(200 * (1 - p))
        rr = 0.35 + p
        d.ellipse((cx - rx * rr, cy - ry * rr, cx + rx * rr, cy + ry * rr), outline=col + (a,), width=4)


def bubbles(d: ImageDraw.ImageDraw, t: float, seed: int, n: int, x0, x1, y_from, y_to, rate=1.0, rmax=26,
            t0=0.0, life=2.4):
    rng = np.random.default_rng(seed)
    for i in range(n):
        st = t0 + rng.uniform(0, life) / rate
        bx = rng.uniform(x0, x1)
        r = rng.uniform(rmax * 0.35, rmax)
        sp = rng.uniform(0.7, 1.2)
        tt = (t - st) % life if t >= st else -1
        if tt < 0:
            continue
        p = tt / life * sp
        if p > 1:
            continue
        y = y_from + (y_to - y_from) * p
        x = bx + 14 * math.sin(tt * 3 + i)
        a = round(230 * min(1, (1 - p) * 3) * min(1, p * 8))
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, a // 4), outline=(255, 255, 255, a), width=3)
        d.ellipse((x - r * 0.45, y - r * 0.55, x - r * 0.05, y - r * 0.2), fill=(255, 255, 255, a))


def splash(d: ImageDraw.ImageDraw, cx, cy, t, t0, size=1.0, seed=3):
    p = (t - t0) / 0.9
    if p < 0 or p > 1:
        return
    rng = np.random.default_rng(seed)
    a = round(255 * (1 - p))
    rx, ry = 60 + 200 * size * ease_out(p), 14 + 34 * size * ease_out(p)
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), outline=(255, 255, 255, a), width=6)
    for i in range(16):
        ang = rng.uniform(-2.6, -0.5)
        v = rng.uniform(380, 720) * size
        x = cx + math.cos(ang) * v * p * 0.9
        y = cy + math.sin(ang) * v * p + 900 * p * p
        r = rng.uniform(7, 16) * size * (1 - 0.5 * p)
        d.ellipse((x - r, y - r * 1.3, x + r, y + r), fill=(235, 250, 255, a), outline=(120, 200, 235, a), width=2)


# ---------------- các cảnh ----------------

def scene_t(sc, t):
    return t - sc["start"]


def fade_in(t, t0, d=0.35):
    return ease_out(prog(t, t0, d))


def draw_heading(fr, sc, lt, y=236):
    if sc.get("big"):
        card = heading_card("", sc["big"], True)
        s = back_out(prog(lt, 0.15, 0.5)) if lt < 0.65 else 1.0
        im = scaled(card, s)
        overlay(fr, im, W // 2 - im.width // 2, y + card.height // 2 - im.height // 2)
        return
    card = heading_card(str(sc["step"]), sc["title"], size=sc.get("title_size", 60))
    p = ease_out(prog(lt, 0.1, 0.45))
    x = round(40 - (1 - p) * 1100)
    overlay(fr, card, x, y)


def draw_subs(fr, sc, t):
    for c in sc.get("subs", []):
        if c[0] <= t < c[1]:
            im = subtitle_img(c[2])
            k = clamp((t - c[0]) / 0.12)
            overlay(fr, im, W // 2 - im.width // 2, 1585 - im.height // 2 + round(10 * (1 - k)), alpha=k)
            return


def render_scene(sc, t) -> np.ndarray:
    lt = scene_t(sc, t)
    dur = sc["end"] - sc["start"]
    z = clamp(lt / max(dur, 1))
    kind = sc["kind"]
    bg = bg_frame(sc["bg"], z)
    fr = bg.copy()
    fn = SCENES[kind]
    fn(fr, bg, sc, lt, t)
    return fr


def hook(fr, bg, sc, lt, t):
    wl = 1340
    L, d = layer()
    ripple(d, 560, wl + 70, lt, n=3, rx=170, ry=24)
    overlay(fr, L, 0, 0)
    bob = 6 * math.sin(lt * 2.2)
    sy = 1 + 0.012 * math.sin(lt * 3.1)
    paste_char(fr, bg, "na_ref", 420, 1235 + bob * 0, 700, sy=sy, rot=2.5 * math.sin(lt * 1.3))
    # dấu hỏi bay quanh đầu
    L, d = layer()
    for i, (dx, dy, col, sz, st) in enumerate([(-250, -560, BLUE, 120, 0.6), (250, -600, (233, 120, 30), 150, 1.0),
                                               (300, -400, BLUE, 96, 1.4), (-280, -380, (46, 160, 90), 90, 1.8)]):
        s = back_out(prog(lt, st, 0.4)) if lt < st + 0.4 else 1.0
        if lt < st:
            continue
        im = scaled(qmark(col, sz), s)
        x = 420 + dx + 10 * math.sin(lt * 2 + i)
        y = 1235 + dy + 14 * math.sin(lt * 2.4 + i * 1.7)
        L.alpha_composite(im, (round(x - im.width / 2), round(y - im.height / 2)))
    overlay(fr, L, 0, 0)
    draw_heading(fr, sc, lt, y=226)


def ladder(fr, bg, sc, lt, t):
    wl = 1340
    wf = wave_fn(wl, lt)
    # cô giáo trên bờ, giơ ngón cái
    tin = ease_out(prog(lt, 0.3, 0.5))
    paste_char(fr, bg, "teacher", 185 - (1 - tin) * 400, 1230, 700, sy=1 + 0.01 * math.sin(lt * 2.7))
    # bé Na xuống thang từ từ: 3 bước, mỗi bước nhún; thở sâu (phồng/xẹp)
    steps = [(0.8, 0), (2.2, 150), (3.6, 300), (5.0, 420)]
    drop = 0.0
    for st, dv in steps:
        if lt >= st:
            p = ease_in_out(prog(lt, st, 0.8))
            drop = drop + (dv - drop) * p if dv > drop else drop
    breathe = 1 + 0.03 * max(0, math.sin(lt * 1.6))
    paste_char(fr, bg, "na_ref", 790, 1190 + drop, 650, sx=breathe, sy=1 + 0.012 * math.sin(lt * 1.6),
               water=wf, under_a=0.6)
    L, d = layer()
    if lt > 5.0:
        ripple(d, 790, wl + 6, lt, n=3, rx=150, ry=20, period=1.6)
    splash(d, 790, wl, lt, 5.1, size=0.7)
    # nhãn thở
    if 1.0 < lt < 6.8:
        ph = math.sin(lt * 1.6)
        txt = "Hít vào…" if ph > 0 else "Thở ra…"
        f = _font(FONT_XB, 44)
        d.rounded_rectangle((350, 660, 640, 740), 40, fill=(255, 255, 255, 230))
        d.text((495, 700), txt, font=f, fill=BLUE, anchor="mm")
    overlay(fr, L, 0, 0)
    draw_heading(fr, sc, lt)
    stamp(fr, sc, lt)


def floating(fr, bg, sc, lt, t):
    # mặt nước nhìn từ trên: bé Na nổi như sao biển
    L, d = layer()
    cx, cy = 540, 1080
    for k in range(3):
        p = ((lt / 2.2) + k / 3) % 1
        a = round(150 * (1 - p))
        r = 380 + 360 * p
        d.ellipse((cx - r, cy - r * 0.9, cx + r, cy + r * 0.9), outline=(255, 255, 255, a), width=6)
    overlay(fr, L, 0, 0)
    rot = 4 * math.sin(lt * 0.9)
    s = 1 + 0.015 * math.sin(lt * 1.8)
    paste_char(fr, bg, "na_star", cx, cy + 470 + 12 * math.sin(lt * 1.2), 940, sx=s, sy=s, rot=rot)
    # lớp nước mỏng phủ tay chân (độ trong) + vệt sáng
    L, d = layer()
    for i in range(7):
        x = (i * 190 + lt * 40) % (W + 300) - 150
        y = 640 + i * 190 + 18 * math.sin(lt + i)
        d.arc((x - 160, y - 30, x + 160, y + 30), 200, 340, fill=(255, 255, 255, 110), width=5)
    # mây trôi (bóng mây phản chiếu)
    for i, (y, sp, sc_) in enumerate([(560, 55, 1.0), (1330, 38, 0.8)]):
        x = (lt * sp + i * 500) % (W + 700) - 350
        for dx, dy, r in [(0, 0, 80), (70, -30, 95), (150, 0, 75), (80, 25, 70)]:
            rr = r * sc_
            d.ellipse((x + dx * sc_ - rr, y + dy * sc_ - rr * 0.8, x + dx * sc_ + rr, y + dy * sc_ + rr * 0.8),
                      fill=(255, 255, 255, 95))
    L = L.filter(ImageFilter.GaussianBlur(3))
    overlay(fr, L, 0, 0)
    draw_heading(fr, sc, lt)
    stamp(fr, sc, lt)


def breathing(fr, bg, sc, lt, t):
    wl = 1180
    wf = wave_fn(wl, lt, amp=7)
    # chu kỳ 2.2s: ngẩng (hít) — úp (thổi bong bóng)
    per = 2.2
    ph = ((lt - 0.6) % per) / per if lt > 0.6 else 0.0
    # 0..0.45 úp xuống, 0.45..1 ngẩng lên
    if lt <= 0.6:
        dip = 0.0
    elif ph < 0.12:
        dip = ease_in_out(ph / 0.12)
    elif ph < 0.45:
        dip = 1.0
    elif ph < 0.58:
        dip = 1 - ease_in_out((ph - 0.45) / 0.13)
    else:
        dip = 0.0
    foot = wl + 520 + dip * 420
    paste_char(fr, bg, "na_ref", 540, foot, 980, water=wf, under_a=0.62)
    L, d = layer()
    ripple(d, 540, wl + 8, lt, n=2, rx=260, ry=26, period=1.1)
    cyc = int((lt - 0.6) // per) if lt > 0.6 else -1
    if dip > 0.6:
        bubbles(d, lt, seed=11 + cyc, n=10, x0=470, x1=610, y_from=wl + 260, y_to=wl - 10, rate=1.0,
                rmax=22, t0=0.6 + cyc * per, life=0.9)
    # nhãn nhịp: THỔI RA / HÍT VÀO + đếm 1-2-3
    f = _font(FONT_XB, 50)
    if lt > 0.6:
        txt = "Thổi ra 🫧" if dip > 0.5 else "Hít vào"
        txt = txt.replace(" 🫧", "")
        col = BLUE if dip > 0.5 else (46, 160, 90)
        d.rounded_rectangle((330, 560, 750, 650), 45, fill=(255, 255, 255, 235))
        d.text((540, 605), txt, font=f, fill=col, anchor="mm")
        n = min(3, cyc + 1)
        for k in range(3):
            cx_ = 420 + k * 120
            on = k < n
            d.ellipse((cx_ - 40, 680, cx_ + 40, 760), fill=(YELLOW + (255,)) if on else (255, 255, 255, 150),
                      outline=(255, 255, 255), width=5)
            d.text((cx_, 721), str(k + 1), font=_font(FONT_XB, 46), fill=NAVY if on else (150, 160, 180),
                   anchor="mm")
    overlay(fr, L, 0, 0)
    draw_heading(fr, sc, lt)
    stamp(fr, sc, lt)


def deep(fr, bg, sc, lt, t):
    wl = 1340
    # vùng nước sâu tô đậm dần (bên phải)
    p = ease_out(prog(lt, 0.4, 1.0))
    if p > 0:
        xs = np.arange(W, dtype=np.float32)
        k = np.clip((xs - 470) / 160, 0, 1)[None, :, None]
        ys = np.arange(H, dtype=np.float32)[:, None, None]
        kv = np.clip((ys - wl) / 40, 0, 1) * np.clip(0.55 + (ys - wl) / 1400, 0, 0.85)
        m = k * kv * p * (0.9 + 0.1 * math.sin(lt * 3))
        fr[:] = fr * (1 - m) + np.array([18, 50, 120], np.float32) * m
    L, d = layer()
    if p > 0.5:
        f = _font(FONT_XB, 46)
        d.text((790, wl + 90), "NƯỚC SÂU", font=f, fill=(255, 255, 255, round(220 * p)), anchor="mm")
        d.line([(480, wl + 8), (480, 1920)], fill=(255, 255, 255, 120), width=4)
    overlay(fr, L, 0, 0)
    # biển báo
    s = back_out(prog(lt, 0.2, 0.5)) if lt < 0.7 else 1.0
    sign = scaled(deep_sign(), s * 0.95)
    overlay(fr, sign, 830 - sign.width // 2, 1250 - sign.height)
    # bé Na: chỉ tay -> lắc đầu -> đi tránh sang trái
    if lt < 3.4:
        rot = 0.0
        if lt > 1.8:
            rot = 5 * math.sin((lt - 1.8) * 16) * clamp((3.4 - lt) * 2)
        paste_char(fr, bg, "na_point", 360, 1240, 680, rot=rot, sy=1 + 0.01 * math.sin(lt * 3))
        if lt > 1.8:
            L, d = layer()
            ripple_x(d, 360, 590, lt)
            overlay(fr, L, 0, 0)
    else:
        w = lt - 3.4
        x = 360 - 140 * w
        hop = abs(math.sin(w * 7)) * 16
        paste_char(fr, bg, "na_ref", x, 1240 - hop, 680, flip=True, rot=3 * math.sin(w * 7))
    if lt > 3.5:
        im = pill("Tránh xa vùng nước sâu", False)
        k = ease_out(prog(lt, 3.5, 0.35))
        overlay(fr, im, W // 2 - im.width // 2, 1440 + round(30 * (1 - k)), alpha=k)
    draw_heading(fr, sc, lt)
    stamp(fr, sc, lt)


def ripple_x(d, cx, cy, lt):
    """dấu 'lắc đầu' hai bên đầu."""
    a = round(200 * (0.5 + 0.5 * math.sin(lt * 16)))
    for sgn in (-1, 1):
        x = cx + sgn * 190
        d.arc((x - 40, cy - 50, x + 40, cy + 50), 300 if sgn > 0 else 120, 60 if sgn > 0 else 240,
              fill=(255, 255, 255, a), width=6)


def rescue(fr, bg, sc, lt, t):
    wl = 1340
    # bạn ở giữa hồ, giơ tay
    L, d = layer()
    FY = wl + 105
    ripple(d, 730, FY, lt, n=3, rx=200, ry=30, period=0.9)
    bobf = 10 * math.sin(lt * 4)
    draw_friend(L, 730, FY + bobf, lt, 1.0)
    overlay(fr, L, 0, 0)
    # phủ nước dưới cằm bạn
    wf = wave_fn(FY + bobf, lt, amp=5)
    xs = np.arange(600, 1080)
    ya, yb = FY - 60, FY + 140
    ys = np.arange(ya, yb)[:, None]
    below = (ys > wf(xs)[None, :]).astype(np.float32)[..., None]
    reg = fr[ya:yb, 600:1080]
    reg[:] = reg * (1 - below * 0.6) + bg[ya:yb, 600:1080] * below * 0.6
    L, d = layer()
    if lt > 0.4:
        for i in range(3):
            a = round(255 * (0.5 + 0.5 * math.sin(lt * 10 + i)))
            d.line([(860 + i * 30, FY - 300 - i * 26), (890 + i * 34, FY - 340 - i * 34)], fill=(222, 64, 64, a), width=8)
    overlay(fr, L, 0, 0)
    # bé Na trên bờ (đứng yên, không nhảy) gọi cô
    paste_char(fr, bg, "na_point", 250, 1240, 640, flip=False, sy=1 + 0.012 * math.sin(lt * 5),
               rot=2 * math.sin(lt * 6))
    if lt > 0.7:
        b = bubble_speech("CÔ ƠI!\nCỨU BẠN VỚI!")
        s = back_out(prog(lt, 0.7, 0.4)) if lt < 1.1 else 1.0 + 0.03 * math.sin(lt * 8)
        im = scaled(b, s)
        overlay(fr, im, 330, 640 - im.height // 2)
    # cô giáo chạy tới từ bên phải, ném phao
    if lt > 2.6:
        p = ease_out(prog(lt, 2.6, 0.7))
        x = 1250 - 330 * p
        hop = abs(math.sin(lt * 9)) * 14 * (1 - p)
        paste_char(fr, bg, "teacher_wave", x, 1240 - hop, 720)
    if lt > 3.6:
        p = clamp((lt - 3.6) / 0.9)
        x0, y0, x1, y1 = 860, 860, 950, FY + 10
        x = x0 + (x1 - x0) * p
        y = y0 + (y1 - y0) * p - 420 * math.sin(math.pi * p)
        rimg = ring_float(170).rotate(-400 * p, resample=Image.BICUBIC)
        if p >= 1:
            y = y1 + 8 * math.sin(lt * 4)
        overlay(fr, rimg, round(x - 85), round(y - 85))
        L, d = layer()
        splash(d, x1, FY + 20, lt, 4.5, size=0.5, seed=5)
        overlay(fr, L, 0, 0)
    if lt > 1.4:
        im = pill("Kêu cứu, gọi người lớn", True)
        k = ease_out(prog(lt, 1.4, 0.35))
        overlay(fr, im, 20, 1352 + round(30 * (1 - k)), alpha=k)
    if lt > 2.2:
        im = pill("Không tự ý nhảy xuống", False)
        k = ease_out(prog(lt, 2.2, 0.35))
        overlay(fr, im, 20, 1446 + round(30 * (1 - k)), alpha=k)
    draw_heading(fr, sc, lt)
    stamp(fr, sc, lt)


def goodbye(fr, bg, sc, lt, t):
    wl = 1340
    L, d = layer()
    bubbles(d, lt, seed=21, n=26, x0=60, x1=1020, y_from=1920, y_to=wl - 400, rmax=30, life=3.2)
    overlay(fr, L, 0, 0)
    paste_char(fr, bg, "teacher_wave", 720, 1240, 780, rot=3 * math.sin(lt * 3.2))
    paste_char(fr, bg, "na_ref", 330, 1240 - abs(math.sin(lt * 3.2)) * 18, 640, rot=-3 * math.sin(lt * 3.2))
    L, d = layer()
    f = _font(FONT_XB, 66)
    k = ease_out(prog(lt, 0.2, 0.4))
    d.rounded_rectangle((170, 330, 910, 450), 60, fill=(255, 255, 255, round(240 * k)))
    d.text((540, 392), "Hẹn gặp lại nhé!", font=f, fill=BLUE + (round(255 * k),), anchor="mm")
    overlay(fr, L, 0, 0)


@lru_cache(maxsize=1)
def end_card_static() -> np.ndarray:
    im = Image.new("RGB", (W, H), (255, 255, 255))
    return np.asarray(im).astype(np.float32)


def end_card(t_local: float) -> np.ndarray:
    fr = end_card_static().copy()
    logo = Image.open(G["base"] / G["logo"]).convert("RGBA")
    s = back_out(prog(t_local, 0.05, 0.55)) if t_local < 0.6 else 1.0
    lh = round(430 * s)
    if lh > 2:
        im = logo.resize((round(logo.width * lh / logo.height), lh), Image.LANCZOS)
        overlay(fr, im, W // 2 - im.width // 2, 560 - im.height // 2)
    L, d = layer()
    k1 = ease_out(prog(t_local, 0.4, 0.4))
    k2 = ease_out(prog(t_local, 0.7, 0.4))
    k3 = ease_out(prog(t_local, 1.0, 0.4))
    d.text((W // 2, 880 + 20 * (1 - k1)), "HUY VÕ EDUCATION", font=_font(FONT_XB, 82),
           fill=BLUE + (round(255 * k1),), anchor="mm")
    d.text((W // 2, 975 + 20 * (1 - k2)), "Cùng con khám phá và trưởng thành", font=_font(FONT_B, 46),
           fill=(70, 80, 100, round(255 * k2)), anchor="mm")
    y = 1120 + 20 * (1 - k3)
    d.rounded_rectangle((150, y - 56, 930, y + 56), 56, fill=YELLOW + (round(255 * k3),))
    d.text((W // 2, y), "Hotline/Zalo: 0907 828 939", font=_font(FONT_XB, 52),
           fill=NAVY + (round(255 * k3),), anchor="mm")
    overlay(fr, L, 0, 0)
    return fr


def stamp(fr, sc, lt):
    """dấu ✓ khi xong kỹ năng (đi kèm tiếng 'ting')."""
    tt = sc.get("ting")
    if tt is None:
        return
    tl = tt - sc["start"]
    if lt < tl:
        return
    s = back_out(prog(lt, tl, 0.35)) if lt < tl + 0.35 else 1.0
    im = scaled(check_stamp(), s * 0.85)
    overlay(fr, im, 900 - im.width // 2, 1240 - im.height // 2)


SCENES = {"hook": hook, "ladder": ladder, "floating": floating, "breathing": breathing,
          "deep": deep, "rescue": rescue, "goodbye": goodbye}


# ---------------- dựng khung ----------------

def frame(i: int) -> bytes:
    t = i / FPS
    scs = G["scenes"]
    if t >= G["end_card"]:
        fr = end_card(t - G["end_card"])
        tf = t - G["end_card"]
        if tf < XFADE:
            prev = scene_frame(scs[-1], t)
            k = tf / XFADE
            fr = prev * (1 - k) + fr * k
        draw_global(fr, t, logo=False)
        return np.clip(fr, 0, 255).astype(np.uint8).tobytes()
    cur = 0
    for k, sc in enumerate(scs):
        if sc["start"] <= t:
            cur = k
    sc = scs[cur]
    fr = scene_frame(sc, t)
    if cur > 0 and t - sc["start"] < XFADE:
        prev = scene_frame(scs[cur - 1], t)
        k = ease_in_out((t - sc["start"]) / XFADE)
        fr = prev * (1 - k) + fr * k
    draw_global(fr, t)
    return np.clip(fr, 0, 255).astype(np.uint8).tobytes()


def scene_frame(sc, t):
    return render_scene(sc, t)


def draw_global(fr, t, logo=True):
    if logo:
        lg = corner_logo()
        overlay(fr, lg, 14, 44)
    if G.get("no_subs"):
        return
    for sc in G["scenes"]:
        if sc["vo_t"] - 0.2 <= t < sc["vo_t"] + sc["vo_dur"] + 0.3:
            draw_subs(fr, sc, t)
            break


def _init(g):
    G.update(g)


# ---------------- thời gian, phụ đề ----------------

def chunk_subs(text: str, t0: float, dur: float, max_chars=46) -> list:
    """Chia câu thành cụm ≤ max_chars, thời lượng theo số ký tự (+ nghỉ ở dấu câu)."""
    parts = re.split(r"(?<=[,.:;!?])\s+", text.strip())
    chunks: list[str] = []
    for p in parts:
        if len(p) <= max_chars:
            chunks.append(p)
            continue
        words = p.split()
        cur = ""
        for w in words:
            if len(cur) + len(w) + 1 > max_chars * 0.62 and cur:
                chunks.append(cur)
                cur = w
            else:
                cur = (cur + " " + w).strip()
        if cur:
            chunks.append(cur)
    weights = [len(c) + (6 if c[-1] in ",.:;!?" else 0) for c in chunks]
    tot = sum(weights)
    out, acc = [], t0
    for c, w_ in zip(chunks, weights):
        d = dur * w_ / tot
        out.append((acc, acc + d, c.rstrip(",;")))
        acc += d
    return out


def load(path: Path):
    raw = json.loads(path.read_text(encoding="utf-8"))
    base = path.parent.parent if (path.parent.name == "examples") else path.parent
    from . import tts
    voice, speed, gap = raw.get("voice", "Mỹ Duyên"), raw.get("speed", 1.15), raw.get("gap", 0.35)
    scenes = []
    vt = raw.get("vo_start", 0.35)
    sr = None
    for k, s in enumerate(raw["scenes"]):
        a, sr = tts.synth(s["vo"], voice, speed)
        d = len(a) / sr
        sc = dict(s)
        sc["vo_audio"] = a
        sc["vo_t"] = vt
        sc["vo_dur"] = d
        sc["start"] = 0.0 if k == 0 else vt - LEAD
        sc["subs"] = chunk_subs(s["vo"], vt, d)
        if s.get("step"):
            sc["ting"] = vt + d + 0.05
        scenes.append(sc)
        vt += d + gap + s.get("extra_gap", 0.0)
    for k in range(len(scenes) - 1):
        scenes[k]["end"] = scenes[k + 1]["start"] + XFADE
    last = scenes[-1]
    total = last["vo_t"] + last["vo_dur"] + raw.get("tail", 0.8)
    end_card_t = last["vo_t"] + raw.get("end_card_after", 2.6)
    total = max(total, end_card_t + raw.get("end_card_min", 3.2))
    last["end"] = end_card_t + XFADE
    g = {"base": base, "chars": raw["characters"], "backgrounds": raw["backgrounds"], "logo": raw["logo"],
         "logo_text": raw.get("logo_text", "Huy Võ Education"),
         "scenes": [{k: v for k, v in s.items() if k != "vo_audio"} for s in scenes], "end_card": end_card_t}
    return raw, base, scenes, total, sr, g


# ---------------- âm thanh ----------------

def _ks_pluck(freq: float, sr: int, dur: float, bright=0.6, decay=0.996, seed=0) -> np.ndarray:
    n = int(sr * dur)
    N = max(2, int(sr / freq))
    rng = np.random.default_rng(seed)
    buf = rng.uniform(-1, 1, N).astype(np.float32)
    # lọc nhẹ cho tiếng gảy dây nylon
    for _ in range(int(3 * (1 - bright)) + 1):
        buf = 0.5 * (buf + np.roll(buf, 1))
    out = np.empty(n, np.float32)
    pos = 0
    prev = buf.copy()
    while pos < n:
        m = min(N, n - pos)
        out[pos:pos + m] = prev[:m]
        nxt = decay * 0.5 * (prev + np.roll(prev, -1))
        prev = nxt
        pos += N
    env = np.minimum(1, np.arange(n) / (sr * 0.003))
    return out * env


def _bell(freq, sr, dur, amp=1.0):
    t = np.arange(int(sr * dur)) / sr
    y = (np.sin(2 * np.pi * freq * t) * np.exp(-t * 3.2) + 0.35 * np.sin(2 * np.pi * freq * 2.76 * t) * np.exp(-t * 7)
         + 0.18 * np.sin(2 * np.pi * freq * 5.4 * t) * np.exp(-t * 12))
    return (y * np.minimum(1, t / 0.004) * amp).astype(np.float32)


def _piano(freq, sr, dur, amp=1.0):
    t = np.arange(int(sr * dur)) / sr
    y = sum(np.sin(2 * np.pi * freq * h * t) * np.exp(-t * (1.6 + h * 0.9)) / h for h in (1, 2, 3, 4))
    return (y * np.minimum(1, t / 0.006) * amp).astype(np.float32)


def music(total: float, sr: int = 44100) -> np.ndarray:
    bpm = 104
    beat = 60 / bpm
    out = np.zeros(int(sr * (total + 2)), np.float32)

    def add(clip, at, g):
        i = int(at * sr)
        if i >= len(out):
            return
        j = min(len(out), i + len(clip))
        out[i:j] += clip[: j - i] * g

    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    # ukulele GCEA re-entrant: hợp âm C G Am F
    chords = [[67, 60, 64, 72], [67, 62, 67, 71], [69, 60, 64, 69], [69, 60, 65, 69]]
    bass = [48, 43, 45, 41]
    # giai điệu chuông (mỗi ô nhịp 8 nốt móc đơn, có nghỉ)
    mel = [[76, None, 79, None, 76, 74, 72, None], [74, None, 71, None, 74, 76, 74, None],
           [72, None, 76, None, 79, 76, 72, None], [77, None, 76, None, 74, None, 72, None]]
    strum = [(0, 1, 0.9), (1, -1, 0.5), (1.5, 1, 0.55), (2.5, -1, 0.45), (3, 1, 0.7), (3.5, -1, 0.45)]
    bar = 0
    t = 0.0
    seed = 0
    while t < total + 1:
        ch = chords[bar % 4]
        for b, direction, g in strum:
            notes = ch if direction > 0 else ch[::-1]
            for k, m in enumerate(notes):
                seed += 1
                add(_ks_pluck(hz(m), sr, 1.4, bright=0.5, decay=0.995, seed=seed), t + b * beat + k * 0.012, 0.11 * g)
        add(_piano(hz(bass[bar % 4]), sr, 2.0, 0.22), t, 1.0)
        add(_piano(hz(bass[bar % 4] + 7), sr, 1.5, 0.12), t + 2 * beat, 1.0)
        if bar >= 1:
            for k, m in enumerate(mel[bar % 4]):
                if m:
                    add(_bell(hz(m), sr, 1.2, 0.10), t + k * beat / 2, 1.0)
        t += 4 * beat
        bar += 1
    out = out[: int(sr * total)]
    # vào/ra mượt
    fi, fo = int(sr * 0.6), int(sr * 2.5)
    out[:fi] *= np.linspace(0, 1, fi)
    out[-fo:] *= np.linspace(1, 0, fo)
    return out / (np.abs(out).max() + 1e-6) * 0.9


def sfx_tom(sr):
    n = int(sr * 0.55)
    t = np.arange(n) / sr
    f = 520 * np.exp(-t * 9) + 140
    ph = 2 * np.pi * np.cumsum(f) / sr
    body = np.sin(ph) * np.exp(-t * 9)
    rng = np.random.default_rng(1)
    noise = rng.standard_normal(n) * np.exp(-t * 14) * 0.35
    lp = np.convolve(noise, np.ones(12) / 12, mode="same")
    blip = np.sin(2 * np.pi * (900 + 1600 * t) * t) * np.exp(-((t - 0.09) ** 2) / 0.0006) * 0.4
    y = body + lp + blip
    return (y / np.abs(y).max()).astype(np.float32)


def sfx_whistle(sr, dur=0.42):
    t = np.arange(int(sr * dur)) / sr
    f = 2900 + 90 * np.sin(2 * np.pi * 38 * t)
    ph = 2 * np.pi * np.cumsum(f) / sr
    rng = np.random.default_rng(2)
    y = np.sin(ph) * 0.8 + rng.standard_normal(len(t)) * 0.08
    env = np.minimum(1, t / 0.02) * np.minimum(1, (dur - t) / 0.05)
    return (y * env).astype(np.float32)


def sfx_ting(sr):
    y = _bell(2093, sr, 1.0, 1.0)
    y[: int(sr * 0.8)] += _bell(3136, sr, 0.8, 0.5)[: int(sr * 0.8)]
    return (y / np.abs(y).max()).astype(np.float32)


def sfx_pop(sr, f0=700):
    from .sfx import pop
    return pop(sr, 0.12, f0)


def build_audio(raw, scenes, total, sr, out: Path):
    import soundfile as sf
    voice = np.zeros(int((total + 1) * sr), np.float32)
    for sc in scenes:
        a = sc["vo_audio"].astype(np.float32)
        i0 = int(sc["vo_t"] * sr)
        voice[i0:i0 + len(a)] += a[: len(voice) - i0]
    pk = np.abs(voice).max()
    voice *= 0.89 / pk
    fx = np.zeros_like(voice)

    def add(clip, at, g):
        i = int(at * sr)
        if i < 0 or i >= len(fx):
            return
        j = min(len(fx), i + len(clip))
        fx[i:j] += clip[: j - i] * g

    from .sfx import whoosh
    tom, whis, ting = sfx_tom(sr), sfx_whistle(sr), sfx_ting(sr)
    for sc in scenes:
        st = sc["start"]
        if st > 0:
            add(whoosh(sr, 0.5), st - 0.2, 0.10)
        k = sc["kind"]
        if k == "hook":
            for q in (0.6, 1.0, 1.4, 1.8):
                add(sfx_pop(sr, 650 + q * 200), st + q, 0.22)
        if k == "ladder":
            add(whis, st + 0.35, 0.16)
            add(tom, st + 5.1, 0.42)
        if k == "breathing":
            per = 2.2
            tt = 0.6
            while tt < sc["end"] - st - 0.4:
                add(tom, st + tt + 0.08, 0.14)
                tt += per
        if k == "deep":
            add(sfx_pop(sr, 500), st + 0.25, 0.25)
        if k == "rescue":
            add(whis, st + 2.6, 0.18)
            add(tom, st + 4.5, 0.36)
        if sc.get("ting"):
            add(ting, sc["ting"], 0.20)
    add(sfx_pop(sr, 520), scenes[-1]["end"] - XFADE + 0.05, 0.25)
    vo = out.with_suffix(".giong.wav")
    fxw = out.with_suffix(".fx.wav")
    mus = out.with_suffix(".nhac.wav")
    sf.write(vo, voice, sr)
    sf.write(fxw, fx, sr)
    sf.write(mus, music(total, 44100), 44100)
    return vo, fxw, mus


# ---------------- chính ----------------

def render(path: str, preview: list | None = None):
    path = Path(path)
    raw, base, scenes, total, sr, g = load(path)
    out = base / "out" / (path.stem + "_9x16.mp4")
    out.parent.mkdir(exist_ok=True)
    _init(g)
    if preview is not None:
        outs = []
        for k, tt in enumerate(preview):
            p = out.with_name(out.stem + f"_xem_{k}.jpg")
            Image.frombytes("RGB", (W, H), frame(int(tt * FPS))).save(p, quality=88)
            outs.append(p)
        return outs, scenes, total
    vo, fxw, mus = build_audio(raw, scenes, total, sr, out)
    n = int(total * FPS)
    mg = raw.get("music_gain", 0.32)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", str(mus), "-i", str(vo), "-i", str(fxw),
           "-filter_complex",
           f"[1:a]volume={mg}[m];[2:a]aresample=44100,acompressor=threshold=0.12:ratio=3:attack=5:release=120,"
           f"volume=1.1,asplit=2[v][sc];"
           f"[m][sc]sidechaincompress=threshold=0.04:ratio=4:attack=40:release=500:makeup=1[md];"
           f"[3:a]aresample=44100[f];"
           f"[md][v][f]amix=inputs=3:normalize=0:duration=first,loudnorm=I=-15:TP=-1.5:LRA=9,aresample=44100[a]",
           "-map", "0:v", "-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.2f}",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "18", "-movflags", "+faststart",
           str(out)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    with mp.get_context("fork").Pool(min(8, mp.cpu_count()), initializer=_init, initargs=(g,)) as pool:
        for k, buf in enumerate(pool.imap(frame, range(n), chunksize=2)):
            ff.stdin.write(buf)
            if k % 150 == 0:
                print(f"  🎞  {k}/{n}", flush=True)
    ff.stdin.close()
    ff.wait()
    print(f"✅ {out} ({total:.1f}s, {time.time() - t0:.0f}s dựng)")
    for sc in scenes:
        print(f"   {sc['kind']:10s} {sc['start']:6.2f}–{sc['end']:6.2f}  giọng {sc['vo_t']:6.2f}+{sc['vo_dur']:.2f}")
    print(f"   end card {g['end_card']:.2f} → {total:.2f}")
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--xem" in args:
        args.remove("--xem")
        raw, base, scenes, total, sr, g = load(Path(args[0]))
        ts = []
        for sc in scenes:
            ts.append(sc["start"] + min(3.2, (sc["end"] - sc["start"]) * 0.5))
        ts.append(g["end_card"] + 1.5)
        extra = [float(x) for x in args[1:]]
        outs, _, _ = render(args[0], preview=ts + extra)
        for p in outs:
            print(p)
    else:
        render(args[0])
