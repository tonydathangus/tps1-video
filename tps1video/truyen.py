"""Truyện ngắn chibi có thoại (HVE Reel 03 "Bé Na tập xe đạp").

Nhân vật là ảnh PNG trong suốt vẽ từ Canva; chuyển động bằng code: đạp xe (bánh xe quay,
nền công viên trượt ngang), loạng choạng, mẹ chạy theo giữ yên rồi buông tay, ngoái lại,
nhảy cẫng. Thoại 3 giọng (Na, Mẹ, Bi) đổi cao độ bằng rubberband; phụ đề có thẻ tên màu
theo nhân vật. Nhạc piano nhẹ lúc con còn sợ, chuyển ukulele vui khi con tự đi được.
Tiếng động tự tổng hợp: chuông xe "kính coong", bánh xe lăn, chim chiều, tiếng "cạch".

Dùng:  python -m tps1video.truyen examples/hve_be_na_tap_xe_dap.json [--xem t1 t2 ...] [--bia]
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
from PIL import Image, ImageDraw, ImageFilter

from . import chibi as C
from .anim import back_out, clamp, ease_in_out, ease_out, prog

W, H, FPS = 1080, 1920, 30
XFADE = 0.3
SUB_Y = 1600
G: dict = {}

# tâm bánh xe (toạ độ trong ảnh gốc của sprite) và bán kính vành trong
WHEELS = {
    "na_ride": ([(166, 879), (751, 882)], 108),
    "na_ride_look": ([(165, 882), (833, 883)], 116),
    "bi_ride": ([(156, 871), (764, 873)], 110),
    "bike": ([(229, 550), (1140, 556)], 158),
}


# ---------------- tài nguyên ----------------

@lru_cache(maxsize=1)
def park() -> np.ndarray:
    im = Image.open(G["base"] / G["park"]).convert("RGB")
    s = H / im.height
    im = im.resize((round(im.width * s), H), Image.LANCZOS)
    x0 = (im.width - W) // 2
    return np.asarray(im.crop((x0, 0, x0 + W, H)))


@lru_cache(maxsize=1)
def panorama() -> np.ndarray:
    """Dải nền ngang: ảnh toàn cảnh + bản lật gương nối liền, lặp vô hạn khi cuộn."""
    im = Image.open(G["base"] / G["panorama"]).convert("RGB")
    s = H / im.height
    im = im.resize((round(im.width * s), H), Image.LANCZOS)
    im = im.filter(ImageFilter.UnsharpMask(2, 40, 2))
    a = np.asarray(im)
    return np.concatenate([a, a[:, ::-1]], axis=1)


def pan_frame(x: float) -> np.ndarray:
    strip = panorama()
    n = strip.shape[1]
    x0 = int(x) % n
    if x0 + W <= n:
        return strip[:, x0:x0 + W].astype(np.float32)
    return np.concatenate([strip[:, x0:], strip[:, : W - (n - x0)]], axis=1).astype(np.float32)


def native_size(name: str) -> tuple[int, int]:
    return _native(name)


@lru_cache(maxsize=32)
def _native(name):
    return Image.open(G["base"] / G["chars"][name]).size


# ---------------- vẽ nhân vật ----------------

def put(fr, name, cx, foot, h, flip=False, rot=0.0, sx=1.0, sy=1.0, alpha=1.0):
    C.paste_char(fr, None, name, cx, foot, round(h), flip=flip, sx=sx, sy=sy, rot=rot, alpha=alpha)


def _rot_pt(x, y, cx, foot, rot):
    th = math.radians(rot)
    dx, dy = x - cx, y - foot
    return cx + dx * math.cos(th) + dy * math.sin(th), foot - dx * math.sin(th) + dy * math.cos(th)


def wheel_pts(name, cx, foot, h, flip=False, rot=0.0):
    nw, nh = native_size(name)
    s = h / nh
    pts, r = WHEELS[name]
    out = []
    for wx, wy in pts:
        if flip:
            wx = nw - wx
        x = cx - nw * s / 2 + wx * s
        y = foot - nh * s + wy * s
        out.append(_rot_pt(x, y, cx, foot, rot))
    return out, r * s


def spokes(fr, name, cx, foot, h, ang, flip=False, rot=0.0):
    """Nan hoa quay (vẽ SAU nền, TRƯỚC sprite: lòng bánh xe trong suốt nên nan hiện qua)."""
    pts, r = wheel_pts(name, cx, foot, h, flip, rot)
    L, d = C.layer()
    for (x, y) in pts:
        for k in range(12):
            a = ang + k * math.pi / 6
            d.line((x, y, x + r * 0.97 * math.cos(a), y + r * 0.97 * math.sin(a)), fill=(150, 156, 165, 235),
                   width=max(2, round(r / 34)))
        d.ellipse((x - r * 0.16, y - r * 0.16, x + r * 0.16, y + r * 0.16), fill=(120, 126, 136, 255))
    C.overlay(fr, L, 0, 0)


def rider(fr, name, cx, foot, h, dist, flip=False, rot=0.0, alpha=1.0):
    """Người + xe: nan hoa quay theo quãng đường dist (px trên màn hình)."""
    _, r = wheel_pts(name, cx, foot, h, flip, rot)
    ang = dist / max(r * 1.25, 1) * (-1 if flip else 1)
    spokes(fr, name, cx, foot, h, ang, flip, rot)
    put(fr, name, cx, foot, h, flip=flip, rot=rot, alpha=alpha)


def training_wheels(d, ax, ay, R, ground, k_near=1.0, off=(0, 0), far=False, rot=0.0):
    """Bánh phụ: thanh giằng từ trục sau xuống bánh nhỏ chạm đất."""
    r = R * 0.36
    tx, ty = ax - R * 0.30 + off[0], ground - r + off[1]
    col = (40, 42, 48) if not far else (70, 72, 80)
    rim = (226, 230, 236) if not far else (180, 184, 192)
    if off == (0, 0):
        d.line((ax, ay, tx, ty), fill=(30, 30, 34), width=round(R * 0.16))
        d.line((ax, ay, tx, ty), fill=(176, 182, 192), width=round(R * 0.10))
    d.ellipse((tx - r, ty - r, tx + r, ty + r), fill=col, outline=(20, 20, 24), width=3)
    d.ellipse((tx - r * 0.62, ty - r * 0.62, tx + r * 0.62, ty + r * 0.62), fill=rim)
    for k in range(6):
        a = rot + k * math.pi / 3
        d.line((tx, ty, tx + r * 0.6 * math.cos(a), ty + r * 0.6 * math.sin(a)), fill=(150, 156, 165), width=3)
    d.ellipse((tx - r * 0.2, ty - r * 0.2, tx + r * 0.2, ty + r * 0.2), fill=(130, 136, 146), outline=(40, 40, 44),
              width=2)


def parked_bike(fr, cx, foot, h, flip=False, rot=0.0, trainers=False, alpha=1.0):
    pts, R = wheel_pts("bike", cx, foot, h, flip, rot)
    rear = pts[0]
    if trainers:
        L, d = C.layer()
        training_wheels(d, rear[0] + R * 0.12, rear[1] - R * 0.05, R, foot, far=True)
        C.overlay(fr, L, 0, 0, alpha)
    spokes(fr, "bike", cx, foot, h, 0.3, flip, rot)
    put(fr, "bike", cx, foot, h, flip=flip, rot=rot, alpha=alpha)
    if trainers:
        L, d = C.layer()
        training_wheels(d, rear[0], rear[1], R, foot)
        C.overlay(fr, L, 0, 0, alpha)


# ---------------- hiệu ứng nhỏ ----------------

def star(d, x, y, s, col=(255, 236, 140), a=255):
    pts = []
    for k in range(8):
        r = s if k % 2 == 0 else s * 0.32
        ang = -math.pi / 2 + k * math.pi / 4
        pts.append((x + r * math.cos(ang), y + r * math.sin(ang)))
    d.polygon(pts, fill=col + (a,))


def heart(d, x, y, s, col=(255, 110, 140), a=255):
    c = col + (a,)
    d.ellipse((x - s, y - s * 0.6, x, y + s * 0.3), fill=c)
    d.ellipse((x, y - s * 0.6, x + s, y + s * 0.3), fill=c)
    d.polygon([(x - s * 0.97, y - s * 0.05), (x + s * 0.97, y - s * 0.05), (x, y + s * 1.05)], fill=c)


def sparkles(fr, cx, cy, t, t0, n=8, rad=170, seed=1, col=(255, 230, 120)):
    if t < t0:
        return
    L, d = C.layer()
    rng = np.random.default_rng(seed)
    for k in range(n):
        ph = rng.uniform(0, 1)
        lt = (t - t0) * 0.9 + ph
        a = 0.5 + 0.5 * math.sin(lt * 5 + k)
        ang = 2 * math.pi * k / n + rng.uniform(-0.3, 0.3)
        r = rad * rng.uniform(0.75, 1.15)
        s = 14 + 10 * a
        star(d, cx + r * math.cos(ang), cy + r * math.sin(ang) * 0.8, s * ease_out(prog(t, t0, 0.4)), col,
             round(255 * (0.45 + 0.55 * a)))
    C.overlay(fr, L, 0, 0)


def burst(fr, cx, cy, t, t0, n=12, dur=0.9, size=1.0, seed=4):
    """Pháo sáng nhỏ: ngôi sao bung ra rồi mờ dần."""
    if not (t0 <= t < t0 + dur):
        return
    p = (t - t0) / dur
    L, d = C.layer()
    rng = np.random.default_rng(seed)
    cols = [(255, 214, 80), (255, 130, 150), (120, 200, 255), (150, 230, 140)]
    for k in range(n):
        ang = 2 * math.pi * k / n + rng.uniform(-0.2, 0.2)
        r = (90 + 230 * ease_out(p)) * size * rng.uniform(0.8, 1.1)
        star(d, cx + r * math.cos(ang), cy + r * math.sin(ang), 18 * size * (1 - p * 0.5), cols[k % 4],
             round(255 * (1 - p) ** 0.7))
    C.overlay(fr, L, 0, 0)


def speed_lines(fr, x, y0, y1, t, a=1.0):
    L, d = C.layer()
    rng = np.random.default_rng(9)
    for k in range(6):
        yy = y0 + (y1 - y0) * (k + 0.5) / 6 + rng.uniform(-12, 12)
        ln = 90 + 60 * rng.uniform()
        sh = ((t * 3 + rng.uniform()) % 1) * 60
        d.line((x - sh - ln, yy, x - sh, yy), fill=(255, 255, 255, round(170 * a)), width=6)
    C.overlay(fr, L, 0, 0)


def zoom(fr: np.ndarray, z: float, cx: float, cy: float) -> np.ndarray:
    if z <= 1.001:
        return fr
    im = Image.fromarray(np.clip(fr, 0, 255).astype(np.uint8))
    a = 1 / z
    out = im.transform((W, H), Image.AFFINE, (a, 0, cx - cx * a, 0, a, cy - cy * a), resample=Image.BILINEAR)
    return np.asarray(out).astype(np.float32)


def talk(who: str, t: float) -> float:
    """Độ 'đang nói' 0..1 của nhân vật (để nhún nhẹ khi thoại)."""
    for ln in G["lines"]:
        if ln["who"] == who and ln["at"] - 0.05 <= t < ln["at"] + ln["dur"]:
            return min(1.0, (t - ln["at"] + 0.05) / 0.15, (ln["at"] + ln["dur"] - t) / 0.15)
    return 0.0


def bob(who, t, amp=7.0):
    return -amp * abs(math.sin(2 * math.pi * 2.6 * t)) * talk(who, t)


def breathe(t, ph=0.0):
    return 1 + 0.008 * math.sin(2 * math.pi * 0.45 * t + ph)


def hop(t, t0, n=2, per=0.42, amp=34):
    if t < t0 or t > t0 + n * per:
        return 0.0
    return -amp * abs(math.sin(math.pi * (t - t0) / per))


# ---------------- các cảnh ----------------

def sc_bi_pass(t, lt):
    fr = park().astype(np.float32).copy()
    # xe của Na còn bánh phụ, Na đứng cạnh
    parked_bike(fr, 380, 1478, 300, trainers=True)
    # Bi đạp ngang phía sau (xa hơn)
    if 0.4 <= lt <= 5.6:
        p = (lt - 0.4) / 5.2
        x = -380 + 1860 * p
        rider(fr, "bi_ride", x, 1310 + 4 * math.sin(lt * 9), 470, x * 1.2, rot=1.2 * math.sin(lt * 4))
    put(fr, "na_stand", 735, 1500 + bob("na", t, 4), 610, sy=breathe(lt))
    if lt > 3.4:
        sparkles(fr, 735, 1000, t, G["t0"] + 3.4, n=6, rad=190, seed=3)
    # tiến gần Na khi Na thì thầm
    z = 1 + 0.16 * ease_in_out(prog(lt, 4.4, 1.6))
    return zoom(fr, z, 735, 1180)


def sc_ask_mom(t, lt):
    fr = park().astype(np.float32).copy()
    fr = zoom(fr, 1.06, 540, 1450)
    parked_bike(fr, 330, 1492, 300, trainers=True)
    me_y = 1500
    nod = 0.0
    tn = t - 12.0
    if 0 <= tn < 2.6:
        nod = 14 * max(0, math.sin(2 * math.pi * tn / 0.85)) * (1 - tn / 2.6)
    put(fr, "me_crouch", 865, me_y + nod * 0.4, 520, sy=breathe(lt, 1) - nod / 900)
    put(fr, "na_stand", 590, 1496 + bob("na", t, 6), 600, sy=breathe(lt))
    if t > 12.6:
        L, d = C.layer()
        k = ease_out(prog(t, 12.6, 0.4))
        heart(d, 860, 930 - 30 * k, 22 * k, a=round(230 * k))
        heart(d, 905, 880 - 40 * k, 15 * k, a=round(200 * k))
        C.overlay(fr, L, 0, 0)
    return fr


def sc_wheels_off(t, lt):
    fr = park().astype(np.float32).copy()
    fr = zoom(fr, 1.7, 540, 1420)
    fr = np.asarray(Image.fromarray(fr.astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))).astype(np.float32)
    cx, foot, h = 640, 1330, 620
    z = 1 + 0.03 * lt / 3
    pts, R = wheel_pts("bike", cx, foot, h)
    rear = pts[0]
    # (lúc bật ra, phía xa?, điểm đáp xuống phía trước xe)
    pops = [(0.75, True, (rear[0] + 330, foot + 190)), (1.45, False, (rear[0] + 560, foot + 250))]
    L0, d0 = C.layer()
    L1, d1 = C.layer()
    for (tp, far, (gx, gy)) in pops:
        ax, ay = (rear[0] + R * 0.12, rear[1] - R * 0.05) if far else rear
        if lt < tp:
            j = 6 * math.sin((lt - tp) * 60) if lt > tp - 0.25 else 0
            training_wheels(d0 if far else d1, ax + j, ay, R, foot, far=far)
            continue
        # bánh đã tháo: bay vòng cung ra phía trước rồi nằm yên trên nền gạch
        r0 = R * 0.36
        sx, sy = ax - R * 0.30, foot - r0
        u = min(1, (lt - tp) / 0.6)
        p = ease_out(u)
        settle = 10 * math.sin(max(0, lt - tp - 0.6) * 18) * math.exp(-max(0, lt - tp - 0.6) * 6)
        x = sx + (gx - sx) * p
        y = sy + (gy - r0 * 1.2 - sy) * p - 170 * math.sin(math.pi * u) + settle
        rr = r0 * (1 + 0.2 * p)
        training_wheels(d1, x + R * 0.30, y + rr, R * (1 + 0.2 * p), y + rr, off=(0, 0.001), far=False,
                        rot=-p * 5)
    C.overlay(fr, L0, 0, 0)
    spokes(fr, "bike", cx, foot, h, 0.3)
    put(fr, "bike", cx, foot, h)
    C.overlay(fr, L1, 0, 0)
    for (tp, far, _) in pops:
        burst(fr, rear[0] - R * 0.3, foot - R * 0.35, lt, tp, n=10, dur=0.7, size=1.0, seed=int(tp * 10))
    return zoom(fr, z, 540, 1300)


def _ride_dist(lt, v, t_acc=0.6):
    return v * (lt - t_acc / 2) if lt > t_acc else v * lt * lt / (2 * t_acc)


def sc_try_ride(t, lt):
    # tăng tốc, loạng choạng mạnh dần rồi dừng, chống chân
    v = 230
    stop0, stop1 = 2.4, 3.0
    if lt < stop0:
        dist = _ride_dist(lt, v)
    else:
        d0 = _ride_dist(stop0, v)
        u = min(lt, stop1) - stop0
        T = stop1 - stop0
        dist = d0 + v * (u - u * u / (2 * T))
    fr = pan_frame(600 + dist)
    amp = 1.5 + 5.5 * clamp(lt / 2.4)
    rot = amp * math.sin(2 * math.pi * 1.5 * lt)
    if lt > stop0:
        rot = rot * (1 - prog(lt, stop0, 0.4)) - 9 * ease_out(prog(lt, stop0, 0.6))
    run = 0 if lt > stop1 else 1
    me_x = 330 + 10 * math.sin(lt * 3)
    put(fr, "me_run", me_x, 1500 - 10 * abs(math.sin(lt * 7.5)) * run, 690, rot=-1.5 * math.sin(lt * 7.5) * run)
    rider(fr, "na_ride", 640, 1500, 560, dist, rot=rot)
    return fr


def sc_comfort(t, lt):
    fr = park().astype(np.float32).copy()
    fr = zoom(fr, 1.12, 540, 1480)
    parked_bike(fr, 260, 1488, 290, rot=-6)
    sad = t < 27.5
    k = ease_out(prog(t, 27.5, 0.3))
    if sad:
        put(fr, "na_sad", 545, 1496 + bob("na", t, 4), 600, sy=breathe(lt) - 0.012 * math.exp(-((lt - 0.4) ** 2) / 0.08))
    else:
        put(fr, "na_stand", 545, 1496 - 18 * math.sin(math.pi * k) , 600, sy=breathe(lt))
    put(fr, "me_crouch", 850, 1500 + bob("me", t, 4), 530, sy=breathe(lt, 1))
    L, d = C.layer()
    # thở dài: làn hơi nhỏ
    if 0.2 < lt < 1.6:
        p = prog(lt, 0.2, 1.4)
        for j in range(3):
            x = 600 + 40 * p + j * 18
            y = 1010 - 30 * p - j * 8
            d.arc((x - 16, y - 10, x + 16, y + 10), 200, 340, fill=(255, 255, 255, round(200 * (1 - p))), width=4)
    # giọt nước mắt
    if 0.6 < lt < 6.0 and sad:
        p = ((lt - 0.6) % 1.8) / 1.8
        x, y = 512, 868 + 60 * ease_in_out(p)
        a = round(220 * min(1, (1 - p) * 3))
        d.ellipse((x - 9, y - 4, x + 9, y + 16), fill=(120, 190, 255, a))
        d.polygon([(x - 8, y + 4), (x + 8, y + 4), (x, y - 14)], fill=(120, 190, 255, a))
    C.overlay(fr, L, 0, 0)
    if not sad:
        sparkles(fr, 545, 1000, t, 27.5, n=5, rad=180, seed=6)
    return fr


def sc_ride_with_mom(t, lt):
    v = 270
    let_go = 32.0 - G["t0"]
    dist = _ride_dist(lt, v, 0.8)
    fr = pan_frame(1400 + dist)
    wob = 3.0 * math.sin(2 * math.pi * 1.2 * lt) * (1 - 0.7 * clamp((lt - 1) / 4))
    na_x = 640
    # mẹ: chạy giữ yên -> buông tay, chậm dần, tụt lại phía sau
    if lt < let_go:
        me_x = 330
        me_v = v
    else:
        u = lt - let_go
        # tốc độ mẹ giảm từ v về 0 trong 1.8s -> lùi so với khung
        tau = 1.8
        lag = v * (u * u / (2 * tau)) if u < tau else v * (tau / 2 + (u - tau))
        me_x = 330 - lag
        me_v = max(0, v * (1 - u / tau))
    if me_x > -400:
        runk = me_v / v
        put(fr, "me_run", me_x, 1500 - 10 * abs(math.sin(lt * 7.5)) * runk, 690,
            rot=-1.5 * math.sin(lt * 7.5) * runk)
    if lt > let_go + 1.4:
        speed_lines(fr, na_x - 230, 1200, 1460, lt, a=clamp((lt - let_go - 1.4) / 0.5))
    rider(fr, "na_ride", na_x, 1500 + 3 * math.sin(lt * 8), 560, dist, rot=wob)
    if lt > let_go + 1.6:
        sparkles(fr, na_x, 1150, t, G["t0"] + let_go + 1.6, n=6, rad=260, seed=8)
    return fr


def sc_look_back(t, lt):
    v = 250
    dist = v * lt
    fr = pan_frame(5200 + dist)
    # mẹ đứng xa phía sau vẫy tay
    me_x = 230 - 26 * lt
    put(fr, "me_wave", me_x, 1330, 360, rot=3 * math.sin(lt * 6))
    L, d = C.layer()
    if lt > 1.2:
        k = ease_out(prog(lt, 1.2, 0.4))
        heart(d, me_x + 70, 1000 - 20 * k, 16 * k, a=round(220 * k))
    C.overlay(fr, L, 0, 0)
    speed_lines(fr, 470, 1180, 1470, lt, a=0.8)
    rider(fr, "na_ride_look", 690, 1500 + 3 * math.sin(lt * 8) + bob("na", t, 5), 590, dist)
    burst(fr, 690, 1060, t, 37.4, n=14, dur=1.1, size=1.1)
    sparkles(fr, 690, 1120, t, 37.6, n=8, rad=300, seed=12)
    return fr


def sc_reunion(t, lt):
    fr = park().astype(np.float32).copy()
    arrive = 1.8
    # mẹ
    if t < 44.5:
        put(fr, "me_stand", 285, 1500 + bob("me", t, 4), 790, sy=breathe(lt))
    else:
        put(fr, "me_wave", 285, 1500 + bob("me", t, 4) + hop(t, 50.0, 2, 0.4, 20), 790, sy=breathe(lt))
    # Bi đạp vào phía sau rồi dừng
    if lt > 3.9:
        u = min(lt, 5.4) - 3.9
        q = u / 1.5
        x = -360 + 1220 * (2 * q - q * q)
        bdist = x * 1.2
        rider(fr, "bi_ride", x, 1345 + hop(t, 50.3, 2, 0.4, 18), 440, bdist)
    # Na đạp vào từ phải, dừng trước mặt mẹ
    if lt < arrive:
        u = lt / arrive
        x = 1450 - 830 * (2 * u - u * u)
        rider(fr, "na_ride", x, 1500, 560, (1450 - x) * 1.0, flip=True)
    else:
        parked_bike(fr, 660, 1495, 300, flip=True)
        put(fr, "na_cheer", 600, 1500 + hop(t, G["t0"] + arrive, 3, 0.42, 30) + hop(t, 50.0, 2, 0.4, 26)
            + bob("na", t, 5), 620)
        burst(fr, 600, 1100, lt, arrive, n=10, dur=0.7, size=0.9, seed=21)
    if t > 50.0:
        L, d = C.layer()
        for k, (x, y) in enumerate([(330, 840), (620, 860), (900, 930)]):
            p = prog(t, 50.0 + k * 0.12, 1.3)
            if 0 < p < 1:
                heart(d, x, y - 80 * p, 22, a=round(230 * (1 - p)))
        C.overlay(fr, L, 0, 0)
    return fr


@lru_cache(maxsize=1)
def golden() -> np.ndarray:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt((xx - 1000) ** 2 + (yy - 150) ** 2) / 1500
    glow = np.clip(1 - d, 0, 1) ** 2
    mul = np.stack([1.06 + 0 * glow, 0.93 + 0 * glow, 0.78 + 0 * glow], -1)
    add = np.stack([255 * glow * 0.35, 190 * glow * 0.35, 90 * glow * 0.35], -1)
    return np.concatenate([mul, add], -1).astype(np.float32)


def sc_sunset(t, lt):
    v = 240
    dist = v * lt
    fr = pan_frame(9000 + dist)
    drift = 40 * lt
    rider(fr, "bi_ride", 640 + drift, 1350 + 3 * math.sin(lt * 8 + 1), 450, dist + drift)
    rider(fr, "na_ride", 380 + drift, 1500 + 3 * math.sin(lt * 8), 560, dist + drift)
    g = golden()
    k = ease_in_out(prog(lt, 0, 0.8))
    graded = fr * g[..., :3] + g[..., 3:]
    return fr * (1 - k) + graded * k


SCENES = {"bi_pass": sc_bi_pass, "ask_mom": sc_ask_mom, "wheels_off": sc_wheels_off, "try_ride": sc_try_ride,
          "comfort": sc_comfort, "ride_with_mom": sc_ride_with_mom, "look_back": sc_look_back,
          "reunion": sc_reunion, "sunset": sc_sunset}


def scene_frame(k: int, t: float) -> np.ndarray:
    sc = G["scenes"][k]
    G["t0"] = sc["start"]
    return SCENES[sc["kind"]](t, t - sc["start"])


# ---------------- phụ đề có thẻ tên ----------------

@lru_cache(maxsize=8)
def name_tag(who: str) -> Image.Image:
    v = G["voices"][who]
    f = C._font(C.FONT_XB, 34)
    tw = f.getbbox(v["name"])[2]
    im = Image.new("RGBA", (tw + 34, 52), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, im.width - 1, 51), 26, fill=tuple(v["color"]) + (255,), outline=(255, 255, 255, 255),
                        width=3)
    d.text((im.width // 2, 26), v["name"], font=f, fill=(255, 255, 255), anchor="mm")
    return im


@lru_cache(maxsize=64)
def sub_img(whos: tuple, text: str) -> Image.Image:
    f = C._font(C.FONT_B, 50)
    tags = [name_tag(w) for w in whos]
    tagw = sum(tg.width for tg in tags) + 10 * (len(tags) - 1) + 16
    maxw = 900
    words, lines, cur = text.split(), [], ""
    for w in words:
        lim = maxw - (tagw if not lines else 0)
        nxt = (cur + " " + w).strip()
        if f.getbbox(nxt)[2] <= lim or not cur:
            cur = nxt
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    lh = 64
    widths = [f.getbbox(ln)[2] + (tagw if i == 0 else 0) for i, ln in enumerate(lines)]
    cw, ch = max(widths) + 60, lh * len(lines) + 34
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, cw - 1, ch - 1), 26, fill=C.BLUE + (205,))
    for i, ln in enumerate(lines):
        x = (cw - widths[i]) // 2
        cy = 17 + i * lh + lh // 2
        if i == 0:
            for tg in tags:
                im.alpha_composite(tg, (x, cy - tg.height // 2))
                x += tg.width + 10
            x += 6
        d.text((x, cy), ln, font=f, fill=(255, 255, 255), anchor="lm")
    return im


def sub_chunks(ln) -> list:
    """Câu dài tách theo dấu chấm câu; thời gian chia theo số ký tự."""
    text = ln["text"]
    parts = [p for p in re.split(r"(?<=[.!?])\s+", text) if p] if len(text) > 40 else [text]
    tot = sum(len(p) for p in parts)
    out, acc = [], ln["at"]
    for p in parts:
        dd = ln["dur"] * len(p) / tot
        out.append((acc, acc + dd, p))
        acc += dd
    return out


def draw_subs(fr, t):
    for ln in G["lines"]:
        if ln.get("sub") is False:
            continue
        whos = tuple(ln["sub"].split("+")) if isinstance(ln.get("sub"), str) else (ln["who"],)
        ch = ln["chunks"]
        for i, (a, b, txt) in enumerate(ch):
            end = b + (0.35 if i == len(ch) - 1 else 0)
            if a - 0.1 <= t < end:
                im = sub_img(whos, txt)
                k = clamp((t - a + 0.1) / 0.12)
                C.overlay(fr, im, W // 2 - im.width // 2, SUB_Y - im.height // 2 + round(10 * (1 - k)), alpha=k)
                return


# ---------------- dựng khung ----------------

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
        draw_subs(fr, t)
    return np.clip(fr, 0, 255).astype(np.uint8).tobytes()


def _init(g):
    G.update(g)
    C.G.update(g)


# ---------------- thoại ----------------

def voice_line(ln, voices, cache: Path, sr_out=48000) -> np.ndarray:
    import hashlib

    import soundfile as sf

    from . import tts
    v = voices[ln["who"]]
    key = hashlib.md5(json.dumps([ln["text"], v["voice"], v["speed"], v["pitch"], ln["tempo"]],
                                 ensure_ascii=False).encode()).hexdigest()[:16]
    dst = cache / f"thoai_{key}.wav"
    if not dst.exists():
        a, sr = tts.synth(ln["text"].replace("…", "..."), v["voice"], v["speed"])
        raw = cache / f"thoai_{key}_raw.wav"
        sf.write(raw, a, sr)
        af = []
        if v["pitch"] != 1.0 or ln["tempo"] != 1.0:
            rb = f"rubberband=tempo={ln['tempo']}:pitchq=quality"
            if v["pitch"] != 1.0:
                rb += f":pitch={v['pitch']}:formant=shifted"
            af.append(rb)
        af.append(f"aresample={sr_out}")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", ",".join(af), str(dst)], check=True)
        raw.unlink()
    a, sr = sf.read(dst, dtype="float32")
    if a.ndim > 1:
        a = a.mean(axis=1)
    # cân mức từng câu (RMS phần có tiếng) để thoại đều nhau
    act = a[np.abs(a) > 0.02]
    rms = float(np.sqrt(np.mean(act ** 2))) if len(act) else 0.1
    return a * (0.12 / max(rms, 1e-4))


def load(path: Path):
    raw = json.loads(path.read_text(encoding="utf-8"))
    base = path.parent.parent if path.parent.name == "examples" else path.parent
    cache = Path.home() / ".cache" / "tps1-video" / "thoai"
    cache.mkdir(parents=True, exist_ok=True)
    lines = []
    audio = []
    for ln in raw["lines"]:
        a = voice_line(ln, raw["voices"], cache)
        d = dict(ln)
        d["dur"] = len(a) / 48000
        d["chunks"] = sub_chunks(d)
        lines.append(d)
        audio.append(a)
    scenes = raw["scenes"]
    for k in range(len(scenes)):
        scenes[k]["end"] = scenes[k + 1]["start"] + XFADE if k + 1 < len(scenes) else raw["end_card"] + XFADE
    g = {"base": base, "chars": raw["characters"], "logo": raw["logo"], "logo_text": raw.get("logo_text"),
         "park": raw["park"], "panorama": raw["panorama"], "voices": raw["voices"], "lines": lines,
         "scenes": scenes, "end_card": raw["end_card"], "total": raw["total"]}
    return raw, base, lines, audio, g


# ---------------- âm thanh ----------------

def bike_bell(sr, soft=1.0):
    """'Kính coong': hai tiếng chuông xe đạp, rung nhanh."""
    out = np.zeros(int(sr * 1.3), np.float32)
    for at, f0, g in ((0.0, 2350, 1.0), (0.2, 1980, 0.9)):
        t = np.arange(int(sr * 1.0)) / sr
        y = (np.sin(2 * np.pi * f0 * t) + 0.5 * np.sin(2 * np.pi * f0 * 1.51 * t) * np.exp(-t * 5)
             + 0.3 * np.sin(2 * np.pi * f0 * 2.37 * t) * np.exp(-t * 9))
        y *= np.exp(-t * 3.5) * (1 + 0.35 * np.sin(2 * np.pi * 28 * t)) * np.minimum(1, t / 0.002)
        i = int(at * sr)
        out[i:i + len(y)] += (y * g)[: len(out) - i]
    return out / np.abs(out).max() * soft


def rolling(sr, dur, seed=0):
    """Bánh xe lăn trên gạch: tiếng ồn trầm + lạch cạch nhẹ theo nhịp."""
    n = int(sr * dur)
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(n).astype(np.float32)
    k = 60
    low = np.convolve(noise, np.ones(k) / k, mode="same")
    low2 = np.convolve(low, np.ones(k) / k, mode="same")
    y = low2 / (np.abs(low2).max() + 1e-6)
    t = np.arange(n) / sr
    ticks = np.zeros(n, np.float32)
    per = 0.11
    tt = 0.0
    while tt < dur:
        i = int(tt * sr)
        m = min(n - i, int(sr * 0.012))
        ticks[i:i + m] += rng.standard_normal(m) * np.exp(-np.arange(m) / (sr * 0.002)) * 0.25
        tt += per * rng.uniform(0.85, 1.15)
    y = y * (0.8 + 0.2 * np.sin(2 * np.pi * 2.1 * t)) + ticks
    fade = min(n // 2, int(sr * 0.4))
    env = np.ones(n, np.float32)
    env[:fade] = np.linspace(0, 1, fade)
    env[-fade:] = np.linspace(1, 0, fade)
    return (y * env).astype(np.float32)


def birds(sr, total, seed=5):
    out = np.zeros(int(sr * total), np.float32)
    rng = np.random.default_rng(seed)
    tt = 0.6
    while tt < total - 0.5:
        n_ch = rng.integers(2, 5)
        f0 = rng.uniform(3000, 4600)
        for c in range(n_ch):
            d = rng.uniform(0.06, 0.12)
            t = np.arange(int(sr * d)) / sr
            f = f0 * (1 + rng.uniform(-0.25, 0.25) * t / d) + 600 * np.sin(2 * np.pi * rng.uniform(25, 45) * t)
            y = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.sin(np.pi * t / d) ** 2
            i = int((tt + c * rng.uniform(0.11, 0.16)) * sr)
            out[i:i + len(y)] += y[: len(out) - i] * rng.uniform(0.5, 1.0)
        tt += rng.uniform(1.4, 3.6)
    return out


def clack(sr, f0=1800):
    n = int(sr * 0.25)
    t = np.arange(n) / sr
    rng = np.random.default_rng(3)
    y = rng.standard_normal(n) * np.exp(-t * 90) * 0.8 + np.sin(2 * np.pi * f0 * t) * np.exp(-t * 25) * 0.5
    y += np.sin(2 * np.pi * 320 * t) * np.exp(-t * 40) * 0.6
    return (y / np.abs(y).max()).astype(np.float32)


def sigh(sr):
    n = int(sr * 0.7)
    t = np.arange(n) / sr
    rng = np.random.default_rng(8)
    y = np.convolve(rng.standard_normal(n), np.ones(18) / 18, mode="same")
    y *= np.sin(np.pi * t / 0.7) ** 1.5
    return (y / np.abs(y).max()).astype(np.float32)


def piano_track(total, sr=44100):
    """Piano nhẹ, chậm (Am–F–C–G), rải hợp âm."""
    out = np.zeros(int(sr * (total + 3)), np.float32)
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    beat = 60 / 76
    chords = [[57, 60, 64, 69], [53, 57, 60, 65], [48, 55, 60, 64], [55, 59, 62, 67]]
    pattern = [0, 1, 2, 3, 2, 1, 2, 3]
    top = [[76, None, 72, None], [77, None, 72, None], [76, None, 79, None], [74, None, 71, None]]
    t, bar = 0.0, 0
    while t < total + 1:
        ch = chords[bar % 4]
        C_add(out, C._piano(hz(ch[0] - 12), sr, 3.0, 0.25), t, sr)
        for k, idx in enumerate(pattern):
            C_add(out, C._piano(hz(ch[idx]), sr, 2.2, 0.13), t + k * beat / 2, sr)
        if bar % 2 == 1:
            for k, m in enumerate(top[bar % 4]):
                if m:
                    C_add(out, C._piano(hz(m), sr, 2.4, 0.12), t + k * beat, sr)
        t += 4 * beat
        bar += 1
    out = out[: int(sr * total)]
    return out / (np.abs(out).max() + 1e-6) * 0.8


def C_add(buf, clip, at, sr, g=1.0):
    i = int(at * sr)
    if i < 0 or i >= len(buf):
        return
    j = min(len(buf), i + len(clip))
    buf[i:j] += clip[: j - i] * g


def music_mix(total, switch, sr=44100):
    pia = piano_track(total, sr)
    uke = np.zeros_like(pia)
    u = C.music(total - switch + 0.2, sr)
    C_add(uke, u, switch - 0.2, sr)
    t = np.arange(len(pia)) / sr
    k_out = np.clip((t - (switch - 0.6)) / 1.4, 0, 1)
    pia *= (1 - k_out)
    # ngân chuông đi lên báo khoảnh khắc tự đi được
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    for k, m in enumerate([72, 76, 79, 84]):
        C_add(uke, C._bell(hz(m), sr, 1.4, 0.22), switch - 0.25 + k * 0.09, sr)
    out = pia * 0.95 + uke
    fo = int(sr * 2.0)
    out[-fo:] *= np.linspace(1, 0, fo)
    return out / (np.abs(out).max() + 1e-6) * 0.9


def build_audio(raw, lines, audio, g, out: Path):
    import soundfile as sf
    sr = 48000
    total = g["total"]
    voice = np.zeros(int((total + 1) * sr), np.float32)
    for ln, a in zip(lines, audio):
        C_add(voice, a, ln["at"], sr)
    voice *= 0.89 / np.abs(voice).max()
    fx = np.zeros_like(voice)
    # chuông xe
    C_add(fx, bike_bell(sr), 1.15, sr, 0.30)
    C_add(fx, bike_bell(sr), 42.55, sr, 0.30)
    C_add(fx, bike_bell(sr), 46.1, sr, 0.18)
    # bánh xe lăn
    for (a, b, gn, sd) in [(0.4, 5.6, 0.10, 1), (18.0, 21.0, 0.13, 2), (28.4, 42.0, 0.13, 3),
                           (42.0, 43.9, 0.12, 4), (45.9, 47.5, 0.08, 5), (52.4, 55.6, 0.11, 6)]:
        C_add(fx, rolling(sr, b - a, sd), a, sr, gn)
    # bánh phụ tháo ra "cạch"
    C_add(fx, clack(sr), 15.0 + 0.75, sr, 0.30)
    C_add(fx, clack(sr, 1500), 15.0 + 1.45, sr, 0.30)
    # thở dài
    C_add(fx, sigh(sr), 21.5 + 0.2, sr, 0.10)
    # lấp lánh khi tự đi được / khi về tới mẹ
    C_add(fx, C.sfx_ting(sr), 37.4, sr, 0.16)
    C_add(fx, C.sfx_ting(sr), 43.8, sr, 0.12)
    # chim chiều (trừ màn kết)
    b = birds(sr, g["end_card"])
    C_add(fx, b, 0, sr, 0.035)
    # chuyển sang màn kết
    from .sfx import whoosh
    C_add(fx, whoosh(sr, 0.5), 15.0 - 0.25, sr, 0.08)
    C_add(fx, C.sfx_pop(sr, 520), g["end_card"] + 0.05, sr, 0.22)
    vo, fxw, mus = out.with_suffix(".giong.wav"), out.with_suffix(".fx.wav"), out.with_suffix(".nhac.wav")
    sf.write(vo, voice, sr)
    sf.write(fxw, fx, sr)
    sf.write(mus, music_mix(total, raw["music_switch"]), 44100)
    return vo, fxw, mus


# ---------------- chính ----------------

def render(path: str, preview: list | None = None, no_subs=False):
    path = Path(path)
    raw, base, lines, audio, g = load(path)
    g["no_subs"] = no_subs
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
        ts = [float(x) for x in args[i + 1:]]
        for p in render(args[0], preview=ts):
            print(p)
    elif "--bia" in args:
        print(cover(args[0]))
    else:
        render(args[0])
