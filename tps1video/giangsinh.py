"""Truyện chibi Giáng sinh (HVE): "Món quà Giáng sinh của bé Na".

Na tự tay làm thiệp tặng mẹ, Bi ghé chơi phụ dán ngôi sao, mẹ về được tặng thiệp và ôm con.
Dùng lại phần dựng của truyen.py (nhân vật PNG, thoại 3 giọng, phụ đề có thẻ tên, màn kết HVE);
thêm: đèn cây thông nhấp nháy, ngôi sao đỉnh cây toả sáng, cận cảnh tấm thiệp, kim tuyến rơi,
nhạc "Jingle Bells" (dân gian, đã hết bản quyền) tự tổng hợp: hộp nhạc nhẹ lúc đầu, thêm chuông
xe trượt tuyết và bass từ khoảnh khắc tặng quà.

Dùng:  python -m tps1video.giangsinh examples/hve_giang_sinh.json [--xem t1 t2 ...] [--bia]
"""
from __future__ import annotations

import json
import math
import multiprocessing as mp
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

from . import chibi as C
from . import truyen as T
from .anim import back_out, clamp, ease_in_out, ease_out, prog

W, H, FPS = 1080, 1920, 30
XFADE = 0.3
G: dict = {}
STAR = (970, 130)          # ngôi sao đỉnh cây trong ảnh nền


# ---------------- nền: phòng khách + đèn nhấp nháy ----------------

@lru_cache(maxsize=1)
def room() -> np.ndarray:
    im = Image.open(G["base"] / G["room"]).convert("RGB")
    if im.size != (W, H):
        im = im.resize((W, H), Image.LANCZOS)
    return np.asarray(im).astype(np.float32)


@lru_cache(maxsize=1)
def light_layers():
    """Tách các bóng đèn trên cây thông thành 3 nhóm, mỗi nhóm nhấp nháy lệch pha."""
    a = room()
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    yy, xx = np.mgrid[0:H, 0:W]
    tree = (xx > 650) & (yy > 150) & (yy < 820)
    bright = (r > 235) & (g > 205) & (b < 190) & tree
    lab, n = ndimage.label(bright)
    rng = np.random.default_rng(3)
    grp = rng.integers(0, 3, n + 1)
    layers = []
    for k in range(3):
        m = np.isin(lab, [i for i in range(1, n + 1) if grp[i] == k]).astype(np.float32)
        core = ndimage.gaussian_filter(m, 2.0)
        halo = ndimage.gaussian_filter(m, 9.0)
        glow = np.clip(core * 1.6 + halo * 5.0, 0, 1.2)
        layers.append(glow[..., None] * np.array([255, 214, 120], np.float32))
    # quầng sáng của ngôi sao đỉnh cây
    d = np.sqrt((xx - STAR[0]) ** 2 + (yy - STAR[1]) ** 2)
    star = (np.clip(1 - d / 230, 0, 1) ** 2.2)[..., None] * np.array([255, 230, 150], np.float32)
    return layers, star


def room_frame(t: float, z: float = 1.0, cx: float = 540, cy: float = 1100, star_k: float = 0.25) -> np.ndarray:
    fr = room().copy()
    layers, star = light_layers()
    for k, L in enumerate(layers):
        a = 0.18 + 0.32 * (0.5 + 0.5 * math.sin(2 * math.pi * 0.55 * t + k * 2.1))
        fr += L * a
    fr += star * star_k * (0.85 + 0.15 * math.sin(t * 3))
    return T.zoom(np.clip(fr, 0, 255), z, cx, cy) if z > 1.001 else np.clip(fr, 0, 255)


# ---------------- hình vẽ thêm ----------------

def bulb(d, x, y, s, a=255):
    for k in range(8):
        ang = k * math.pi / 4
        d.line((x + s * 1.25 * math.cos(ang), y + s * 1.25 * math.sin(ang),
                x + s * 1.75 * math.cos(ang), y + s * 1.75 * math.sin(ang)), fill=(255, 214, 60, a), width=7)
    d.ellipse((x - s, y - s, x + s, y + s), fill=(255, 236, 120, a), outline=(120, 90, 20, a), width=5)
    d.rectangle((x - s * 0.45, y + s * 0.8, x + s * 0.45, y + s * 1.3), fill=(150, 150, 160, a))


def card_img(star_k: float, heart_k: float, scribble_k: float) -> Image.Image:
    """Tấm thiệp tự làm (cận cảnh): giấy kem viền đỏ, nét sáp màu, ngôi sao và trái tim dán lên."""
    cw, ch = 640, 780
    im = Image.new("RGBA", (cw + 40, ch + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((26, 30, cw + 26, ch + 30), 24, fill=(60, 30, 20, 70))
    im = im.filter(ImageFilter.GaussianBlur(8))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((14, 14, cw + 14, ch + 14), 22, fill=(255, 248, 228), outline=(214, 60, 60), width=14)
    d.rounded_rectangle((44, 44, cw - 16, ch - 16), 14, outline=(240, 170, 60), width=4)
    rng = np.random.default_rng(2)
    # nét sáp màu tô quanh (vàng, xanh lá)
    n = int(34 * scribble_k)
    for k in range(n):
        x0 = rng.uniform(80, cw - 60)
        y0 = rng.uniform(560, ch - 60)
        col = [(250, 200, 40), (90, 180, 90), (230, 90, 110)][k % 3]
        d.line((x0, y0, x0 + rng.uniform(30, 70), y0 + rng.uniform(-14, 14)), fill=col + (230,), width=9)
    cx, cy = (cw + 28) / 2, 330
    if star_k > 0:
        s = 190 * back_out(star_k) if star_k < 1 else 190
        pts = []
        for k in range(10):
            r = s if k % 2 == 0 else s * 0.42
            ang = -math.pi / 2 + k * math.pi / 5
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
        d.polygon(pts, fill=(255, 205, 40), outline=(200, 130, 20))
        for k in range(10):
            ang = -math.pi / 2 + k * math.pi / 5
            d.line((cx + (s + 22) * math.cos(ang), cy + (s + 22) * math.sin(ang),
                    cx + (s + 52) * math.cos(ang), cy + (s + 52) * math.sin(ang)), fill=(250, 200, 40), width=6)
    if heart_k > 0:
        s = 70 * (back_out(heart_k) if heart_k < 1 else 1)
        T.heart(d, cx, 600, s, col=(232, 60, 80))
    return im


@lru_cache(maxsize=1)
def glitter_pts():
    rng = np.random.default_rng(11)
    n = 90
    return rng.uniform(0, W, n), rng.uniform(0, H, n), rng.uniform(70, 160, n), rng.uniform(0, 6.28, n), \
        rng.uniform(3, 8, n)


def glitter(fr, t, t0, a=1.0):
    if t < t0:
        return
    k = clamp((t - t0) / 0.8) * a
    L, d = C.layer()
    xs, ys, vs, ph, rs = glitter_pts()
    lt = t - t0
    for x, y, v, p, r in zip(xs, ys, vs, ph, rs):
        yy = (y - 400 + v * lt) % (H + 100) - 50
        xx = x + 18 * math.sin(lt * 1.3 + p)
        tw = 0.5 + 0.5 * math.sin(lt * 6 + p)
        col = (255, 250, 230) if r < 6 else (255, 220, 120)
        d.ellipse((xx - r, yy - r, xx + r, yy + r), fill=col + (round(220 * k * (0.4 + 0.6 * tw)),))
    C.overlay(fr, L, 0, 0)


def walk(t, t0, t1, x0, x1):
    """Đi từ x0 tới x1 trong [t0, t1]; trả (x, nhún)."""
    u = clamp((t - t0) / max(t1 - t0, 1e-3))
    x = x0 + (x1 - x0) * ease_out(u)
    b = -12 * abs(math.sin(2 * math.pi * 1.7 * (t - t0))) if u < 1 else 0
    return x, b


# ---------------- các cảnh ----------------

def sc_think(t, lt):
    z = 1.22 - 0.06 * ease_in_out(clamp(lt / 7))
    fr = room_frame(t, z, 760, 1050)
    put = T.put
    bump = -26 * math.sin(math.pi * prog(lt, 4.0, 0.35)) if 4.0 < lt < 4.35 else 0
    put(fr, "na_think", 620, 1520 + T.bob("na", t, 4) + bump, 600, sy=T.breathe(lt))
    L, d = C.layer()
    if lt < 4.0:
        for k, (x, y, s) in enumerate([(830, 880, 120), (940, 760, 92)]):
            p = ease_out(prog(lt, 0.6 + k * 0.5, 0.4))
            if p > 0:
                q = C.scaled(C.qmark((232, 74, 95) if k == 0 else C.BLUE, s), p)
                L.alpha_composite(q, (round(x - q.width / 2), round(y - q.height / 2 + 6 * math.sin(lt * 3 + k))))
    else:
        p = back_out(prog(lt, 4.0, 0.4)) if lt < 4.4 else 1
        bulb(d, 840, 790 - 10 * math.sin(lt * 4), 70 * p)
    C.overlay(fr, L, 0, 0)
    T.burst(fr, 840, 790, lt, 4.0, n=12, dur=0.7, size=1.0, seed=2)
    return fr


def sc_craft(t, lt):
    fr = room_frame(t, 1.12, 540, 1300)
    T.put(fr, "na_craft", 590, 1500 + 3 * math.sin(lt * 5), 470)
    # sáp màu: lấp lánh nhỏ ở đầu bút
    L, d = C.layer()
    for k in range(3):
        ph = (lt * 1.4 + k / 3) % 1
        T.star(d, 700 + 40 * k + 30 * ph, 1360 - 70 * ph, 12 * (1 - ph), a=round(230 * (1 - ph)))
    C.overlay(fr, L, 0, 0)
    if t >= 9.7:
        x, b = walk(t, 9.7, 10.9, -300, 220)
        T.put(fr, "bi_gift", x, 1515 + b + T.bob("bi", t, 4), 580)
    return fr


def sc_card(t, lt):
    fr = room_frame(t, 2.0, 520, 1000)
    fr = np.asarray(Image.fromarray(fr.astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))).astype(np.float32)
    fr = fr * 0.85 + np.array([30, 20, 10], np.float32)
    sk = ease_out(prog(lt, 0.2, 0.9))
    st = prog(lt, 1.0, 0.4)
    hk = prog(lt, 2.0, 0.35)
    im = card_img(st, hk, sk)
    s = 1 + 0.03 * lt / 4
    im = C.scaled(im, s)
    C.overlay(fr, im, W // 2 - im.width // 2, 1020 - im.height // 2)
    T.burst(fr, 540, 360 + 1020 - 400, lt, 1.0, n=12, dur=0.8, size=1.1, seed=5)
    T.burst(fr, 540, 600 + 1020 - 400, lt, 2.0, n=10, dur=0.7, size=0.9, seed=6)
    T.sparkles(fr, 540, 900, t, G["t0"] + 2.4, n=8, rad=360, seed=7)
    return fr


def sc_mom_home(t, lt):
    fr = room_frame(t)
    if t < 27.3:
        x, b = walk(t, 21.3, 22.9, -320, 250)
        T.put(fr, "me_stand", x, 1530 + b + T.bob("me", t, 4), 800, sy=T.breathe(lt))
    else:
        T.put(fr, "me_cover", 250, 1530 - 14 * math.sin(math.pi * prog(t, 27.3, 0.3)), 800, sy=T.breathe(lt))
    T.put(fr, "bi_gift", 900, 1500 + T.bob("bi", t, 4) + T.hop(t, 27.5, 2, 0.35, 16), 580, sy=T.breathe(lt, 2))
    T.put(fr, "na_hide", 620, 1515 + T.bob("na", t, 6), 610, sy=T.breathe(lt, 1),
          rot=2.5 * math.sin(lt * 2.2))
    T.burst(fr, 250, 900, t, 27.3, n=8, dur=0.5, size=0.6, seed=9)
    return fr


def sc_reveal(t, lt):
    z = 1.0 + 0.08 * ease_in_out(clamp(lt / 7))
    fr = room_frame(t, z, 470, 1300)
    if t < 30.5:
        T.put(fr, "me_cover", 250, 1530, 800, sy=T.breathe(lt))
    else:
        T.put(fr, "me_touched", 265, 1530 + T.bob("me", t, 3), 805, sy=T.breathe(lt))
    T.put(fr, "bi_gift", 900, 1500 + T.hop(t, 31.2, 3, 0.36, 18), 580, sy=T.breathe(lt, 2))
    x = 620 - 60 * ease_out(prog(t, 30.3, 0.6))
    T.put(fr, "na_card", x, 1515 + T.bob("na", t, 6) + T.hop(t, 30.3, 1, 0.4, 24), 610, sy=T.breathe(lt, 1))
    T.burst(fr, x, 1130, t, 30.4, n=14, dur=1.0, size=1.1, seed=12)
    if t > 34.6:
        T.sparkles(fr, 265, 880, t, 34.6, n=6, rad=200, seed=14, col=(255, 200, 220))
    return fr


def sc_hug(t, lt):
    z = 1.12 + 0.05 * ease_in_out(clamp(lt / 6))
    fr = room_frame(t, z, 540, 1250)
    sq = 1 + 0.015 * math.sin(lt * 2.4)
    T.put(fr, "me_hug", 500, 1530, 860, sx=sq, sy=2 - sq)
    T.put(fr, "bi_gift", 930, 1500 + T.hop(t, 39.0, 2, 0.4, 14), 560, sy=T.breathe(lt, 2))
    L, d = C.layer()
    for k in range(7):
        p = ((lt * 0.45) + k / 7) % 1
        x = 360 + 60 * k + 25 * math.sin(lt * 2 + k)
        y = 1000 - 380 * p
        a = round(230 * math.sin(math.pi * p))
        T.heart(d, x, y, 16 + 8 * (k % 3), a=a)
    C.overlay(fr, L, 0, 0)
    return fr


STAR_AT = 2.0   # giây (tính từ đầu cảnh cuối) ngôi sao bừng sáng


def sc_finale(t, lt):
    s0 = G["t0"] + STAR_AT
    sk = 0.25 + 0.9 * ease_out(prog(t, s0, 0.8))
    fr = room_frame(t, 1.0, star_k=sk)
    T.put(fr, "me_wave", 255, 1530 + T.hop(t, s0 + 0.4, 2, 0.4, 16), 800, sy=T.breathe(lt))
    T.put(fr, "na_card", 560, 1515 + T.hop(t, s0 + 0.4, 3, 0.4, 30), 610, sy=T.breathe(lt, 1))
    T.put(fr, "bi_gift", 850, 1500 + T.hop(t, s0 + 0.5, 3, 0.4, 26), 580, sy=T.breathe(lt, 2))
    T.burst(fr, STAR[0], STAR[1], t, s0, n=16, dur=1.2, size=1.2, seed=17)
    T.sparkles(fr, STAR[0], STAR[1] + 30, t, s0 + 0.3, n=7, rad=150, seed=18)
    glitter(fr, t, s0 + 0.2)
    return fr


SCENES = {"think": sc_think, "craft": sc_craft, "card": sc_card, "mom_home": sc_mom_home,
          "reveal": sc_reveal, "hug": sc_hug, "finale": sc_finale}


def scene_frame(k: int, t: float) -> np.ndarray:
    sc = G["scenes"][k]
    G["t0"] = sc["start"]
    T.G["t0"] = sc["start"]
    return SCENES[sc["kind"]](t, t - sc["start"])


def frame(i: int) -> bytes:
    t = i / FPS
    scs = G["scenes"]
    if t >= G["end_card"]:
        fr = C.end_card(t - G["end_card"])
        tf = t - G["end_card"]
        if tf < XFADE:
            k = tf / XFADE
            fr = scene_frame(len(scs) - 1, t) * (1 - k) + fr * k
        return np.clip(fr, 0, 255).astype(np.uint8).tobytes()
    cur = 0
    for k, sc in enumerate(scs):
        if sc["start"] <= t:
            cur = k
    fr = scene_frame(cur, t)
    if cur > 0 and t - scs[cur]["start"] < XFADE:
        k = ease_in_out((t - scs[cur]["start"]) / XFADE)
        fr = scene_frame(cur - 1, t) * (1 - k) + fr * k
    C.overlay(fr, C.corner_logo(), 14, 44)
    if not G.get("no_subs"):
        T.draw_subs(fr, t)
    return np.clip(fr, 0, 255).astype(np.uint8).tobytes()


def _init(g):
    G.update(g)
    T.G.update(g)
    C.G.update(g)


def load(path: Path):
    raw = json.loads(path.read_text(encoding="utf-8"))
    base = path.parent.parent if path.parent.name == "examples" else path.parent
    cache = Path.home() / ".cache" / "tps1-video" / "thoai"
    cache.mkdir(parents=True, exist_ok=True)
    lines, audio = [], []
    for ln in raw["lines"]:
        a = T.voice_line(ln, raw["voices"], cache)
        d = dict(ln)
        d["dur"] = len(a) / 48000
        d["chunks"] = T.sub_chunks(d)
        lines.append(d)
        audio.append(a)
    scenes = raw["scenes"]
    g = {"base": base, "chars": raw["characters"], "logo": raw["logo"], "logo_text": raw.get("logo_text"),
         "room": raw["room"], "voices": raw["voices"], "lines": lines, "scenes": scenes,
         "end_card": raw["end_card"], "total": raw["total"]}
    return raw, base, lines, audio, g


# ---------------- âm thanh ----------------

def sleigh(sr, dur=0.16, seed=0, amp=1.0):
    """Chuông xe trượt tuyết: chùm lục lạc kim loại tần số cao tắt nhanh."""
    n = int(sr * dur)
    t = np.arange(n) / sr
    rng = np.random.default_rng(seed)
    y = np.zeros(n, np.float32)
    for _ in range(7):
        f = rng.uniform(4200, 8800)
        y += np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * np.exp(-t * rng.uniform(25, 45))
    y += rng.standard_normal(n) * np.exp(-t * 60) * 0.3
    return (y / (np.abs(y).max() + 1e-6) * amp).astype(np.float32)


def jingle(total, switch, sr=44100):
    """'Jingle Bells' (điệp khúc, nhạc dân gian đã hết bản quyền) — hộp nhạc + piano; sau `switch`
    thêm chuông trượt tuyết, bass và giai điệu chuông sáng hơn."""
    out = np.zeros(int(sr * (total + 3)), np.float32)
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    beat = 60 / 104
    E, F, G_, Cn, D = 76, 77, 79, 72, 74
    mel = [[(E, 1), (E, 1), (E, 2)], [(E, 1), (E, 1), (E, 2)], [(E, 1), (G_, 1), (Cn, 1.5), (D, .5)], [(E, 4)],
           [(F, 1), (F, 1), (F, 1.5), (F, .5)], [(F, 1), (E, 1), (E, 1), (E, .5), (E, .5)],
           [(E, 1), (D, 1), (D, 1), (E, 1)], [(D, 2), (G_, 2)],
           [(E, 1), (E, 1), (E, 2)], [(E, 1), (E, 1), (E, 2)], [(E, 1), (G_, 1), (Cn, 1.5), (D, .5)], [(E, 4)],
           [(F, 1), (F, 1), (F, 1.5), (F, .5)], [(F, 1), (E, 1), (E, 1), (E, .5), (E, .5)],
           [(G_, 1), (G_, 1), (F, 1), (D, 1)], [(Cn, 4)]]
    ch_c, ch_f, ch_g, ch_d = [48, 55, 60, 64], [53, 57, 60, 65], [43, 55, 59, 62], [50, 54, 57, 60]
    chords = [ch_c, ch_c, ch_c, ch_c, ch_f, ch_c, ch_d, ch_g, ch_c, ch_c, ch_c, ch_c, ch_f, ch_c, ch_g, ch_c]
    t = 0.5
    bar = 0
    while t < total + 1:
        b = bar % 16
        full = t >= switch - 0.01
        # giai điệu: hộp nhạc (chuông nhỏ, quãng 8 trên) + chuông sáng khi vào đoạn vui
        x = t
        for m, dur in mel[b]:
            C_add(out, C._bell(hz(m + 12), sr, 1.2, 0.10), x, sr)
            if full:
                C_add(out, C._bell(hz(m), sr, 1.4, 0.09), x, sr)
            x += dur * beat
        # hợp âm piano rải nhẹ
        ch = chords[b]
        C_add(out, C._piano(hz(ch[0]), sr, 2.6, 0.20 if full else 0.13), t, sr)
        for k, m in enumerate(ch[1:]):
            C_add(out, C._piano(hz(m), sr, 1.8, 0.08), t + beat * (1 + k * 0.5 if not full else 1), sr)
            if full:
                C_add(out, C._piano(hz(m), sr, 1.2, 0.07), t + beat * 3, sr)
        if full:
            C_add(out, C._piano(hz(ch[0] - 12), sr, 2.0, 0.22), t, sr)
            C_add(out, C._piano(hz(ch[0] - 5), sr, 1.5, 0.14), t + 2 * beat, sr)
            for k in range(8):
                C_add(out, sleigh(sr, seed=bar * 8 + k, amp=0.10 if k % 2 == 0 else 0.06), t + k * beat / 2, sr)
        t += 4 * beat
        bar += 1
    out = out[: int(sr * total)]
    fi, fo = int(sr * 0.5), int(sr * 2.2)
    out[:fi] *= np.linspace(0, 1, fi)
    out[-fo:] *= np.linspace(1, 0, fo)
    return out / (np.abs(out).max() + 1e-6) * 0.9


def C_add(buf, clip, at, sr, g=1.0):
    T.C_add(buf, clip, at, sr, g)


def scribble(sr, dur, seed=0):
    n = int(sr * dur)
    rng = np.random.default_rng(seed)
    y = rng.standard_normal(n).astype(np.float32)
    y = y - np.convolve(y, np.ones(6) / 6, mode="same")      # cao tần: tiếng sột soạt
    t = np.arange(n) / sr
    env = (0.5 + 0.5 * np.sin(2 * np.pi * 5.5 * t)) ** 2
    fade = min(n // 2, int(sr * 0.15))
    env[:fade] *= np.linspace(0, 1, fade)
    env[-fade:] *= np.linspace(1, 0, fade)
    return y * env / (np.abs(y).max() + 1e-6)


def footsteps(sr, n=4, per=0.36):
    out = np.zeros(int(sr * (n * per + 0.3)), np.float32)
    for k in range(n):
        t = np.arange(int(sr * 0.12)) / sr
        y = np.sin(2 * np.pi * 110 * t) * np.exp(-t * 45) + np.random.default_rng(k).standard_normal(len(t)) * \
            np.exp(-t * 80) * 0.25
        C_add(out, y.astype(np.float32), k * per, sr, 0.8 if k % 2 else 1.0)
    return out


def shimmer(sr):
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    out = np.zeros(int(sr * 2.2), np.float32)
    for k, m in enumerate([72, 76, 79, 84, 88, 91]):
        C_add(out, C._bell(hz(m), sr, 1.5, 0.5), k * 0.07, sr)
    return out / np.abs(out).max()


def build_audio(raw, lines, audio, g, out: Path):
    import soundfile as sf
    sr = 48000
    total = g["total"]
    voice = np.zeros(int((total + 1) * sr), np.float32)
    for ln, a in zip(lines, audio):
        C_add(voice, a * ln.get("gain", 1.0), ln["at"], sr)
    voice *= 0.89 / np.abs(voice).max()
    fx = np.zeros_like(voice)
    C_add(fx, C.sfx_pop(sr, 900), 4.0, sr, 0.28)                 # bóng đèn ý tưởng
    C_add(fx, C.sfx_ting(sr), 4.05, sr, 0.14)
    for a, b, sd in [(8.0, 9.6, 1), (12.3, 13.4, 2), (17.6, 18.5, 3)]:
        C_add(fx, scribble(sr, b - a, sd), a, sr, 0.05)          # tô sáp màu
    C_add(fx, C.sfx_pop(sr, 700), 18.6, sr, 0.30)                 # dán ngôi sao
    C_add(fx, C.sfx_pop(sr, 820), 19.6, sr, 0.26)                 # dán trái tim
    C_add(fx, C.sfx_ting(sr), 18.65, sr, 0.14)
    C_add(fx, footsteps(sr, 4), 21.3, sr, 0.10)                   # mẹ bước vào
    C_add(fx, footsteps(sr, 3, 0.34), 9.7, sr, 0.07)              # Bi bước vào
    C_add(fx, C.sfx_pop(sr, 600), 27.3, sr, 0.18)
    C_add(fx, shimmer(sr), 30.35, sr, 0.20)                       # khoảnh khắc tặng thiệp
    s0 = [s["start"] for s in g["scenes"] if s["kind"] == "finale"][0] + STAR_AT
    C_add(fx, shimmer(sr), s0, sr, 0.22)                          # ngôi sao bừng sáng
    for k in range(6):
        C_add(fx, sleigh(sr, 0.2, 90 + k, 1.0), s0 + 0.4 + k * 0.14, sr, 0.10)
    from .sfx import whoosh
    C_add(fx, whoosh(sr, 0.5), 17.6 - 0.25, sr, 0.07)
    C_add(fx, C.sfx_pop(sr, 520), g["end_card"] + 0.05, sr, 0.22)
    vo, fxw, mus = out.with_suffix(".giong.wav"), out.with_suffix(".fx.wav"), out.with_suffix(".nhac.wav")
    sf.write(vo, voice, sr)
    sf.write(fxw, fx, sr)
    sf.write(mus, jingle(total, raw["music_switch"]), 44100)
    return vo, fxw, mus


# ---------------- chính ----------------

def render(path: str, preview: list | None = None):
    path = Path(path)
    raw, base, lines, audio, g = load(path)
    out = base / "out" / (path.stem + "_9x16.mp4")
    out.parent.mkdir(exist_ok=True)
    _init(g)
    if preview is not None:
        outs = []
        for k, tt in enumerate(preview):
            p = out.with_name(out.stem + f"_xem_{k}.jpg")
            Image.frombytes("RGB", (W, H), frame(int(round(tt * FPS)))).save(p, quality=88)
            outs.append(p)
        return outs
    vo, fxw, mus = build_audio(raw, lines, audio, g, out)
    total = g["total"]
    n = int(total * FPS)
    mg = raw.get("music_gain", 0.32)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", str(mus), "-i", str(vo), "-i", str(fxw),
           "-filter_complex",
           f"[1:a]volume={mg}[m];[2:a]aresample=44100,acompressor=threshold=0.12:ratio=3:attack=5:release=120,"
           f"volume=1.1,asplit=2[v][sc];"
           f"[m][sc]sidechaincompress=threshold=0.04:ratio=3:attack=40:release=500:makeup=1[md];"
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
            if k % 300 == 0:
                print(f"  🎞  {k}/{n}", flush=True)
    ff.stdin.close()
    ff.wait()
    print(f"✅ {out} ({total:.1f}s, {time.time() - t0:.0f}s dựng)")
    for ln in lines:
        print(f"   {ln['at']:6.2f}+{ln['dur']:.2f}  {ln['who']:3s} {ln['text']}")
    return out


def cover(path: str):
    path = Path(path)
    raw, base, lines, audio, g = load(path)
    g["no_subs"] = True
    _init(g)
    p = base / "out" / (path.stem + "_cover.jpg")
    Image.frombytes("RGB", (W, H), frame(int(raw["cover_t"] * FPS))).save(p, quality=92)
    return p


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--xem" in args:
        i = args.index("--xem")
        for p in render(args[0], preview=[float(x) for x in args[i + 1:]]):
            print(p)
    elif "--bia" in args:
        print(cover(args[0]))
    else:
        render(args[0])
