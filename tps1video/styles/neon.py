"""Kiểu 3D Neon: vật thể khung lưới phát sáng trên nền tối."""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .. import brand, meshes
from ..anim import ease_out, pop, prog
from .base import Style

COLORS = {
    "xanh": (40, 255, 150), "cyan": (0, 225, 255), "cam": (255, 140, 40), "hong": (255, 70, 200),
    "vang": (255, 220, 60), "tim": (170, 110, 255), "do": (255, 70, 80), "trang": (235, 245, 255),
}
BG_TOP = (10, 16, 32)
BG_BOT = (2, 4, 10)
SS = 2          # siêu lấy mẫu cho nét
GLOW_DOWN = 6   # độ thu nhỏ khi làm mờ phát sáng


MODEL_KEYS = {"model", "color", "label", "spin", "scale", "pulse", "yaw", "tilt"}


def model_items(v: dict) -> list[dict]:
    if v.get("models"):
        return v["models"]
    if v.get("model"):
        return [{k: v[k] for k in MODEL_KEYS if k in v}]
    return []


class Neon(Style):
    name = "neon"
    label = "3D Neon"
    dark = True

    def caption_colors(self):
        return (245, 250, 255), (255, 170, 60), (0, 0, 0)

    def title_colors(self):
        return (235, 250, 255), (255, 140, 40)

    def track_color(self):
        return (40, 50, 70)

    def muted_color(self):
        return (140, 160, 190)

    def background(self, ctx, t):
        key = ("bg", self.name)
        if key not in ctx.cache:
            L = ctx.layout
            y = np.linspace(0, 1, L.h, dtype=np.float32)[:, None, None]
            top, bot = np.array(BG_TOP, np.float32), np.array(BG_BOT, np.float32)
            arr = np.broadcast_to(top * (1 - y) + bot * y, (L.h, L.w, 3)).copy()
            # quầng sáng mờ giữa khung
            yy, xx = np.mgrid[0:L.h, 0:L.w].astype(np.float32)
            cx, cy = L.w / 2, (L.visual[1] + L.visual[3]) / 2
            r = np.sqrt(((xx - cx) / L.w) ** 2 + ((yy - cy) / L.h) ** 2)
            arr += (np.clip(0.45 - r, 0, 1) * 60)[..., None] * np.array([0.2, 0.6, 1.0], np.float32)
            im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
            d = ImageDraw.Draw(im)
            # sàn lưới phối cảnh
            x0, y0, x1, y1 = L.visual
            hor = y0 + (y1 - y0) * 0.62
            for k in range(-12, 13):
                d.line([(L.w / 2 + k * 30, hor), (L.w / 2 + k * 260, y1 + 80)], fill=(20, 60, 90), width=2)
            for k in range(9):
                yy_ = hor + (y1 + 80 - hor) * (k / 8) ** 1.8
                d.line([(0, yy_), (L.w, yy_)], fill=(18, 52, 80), width=2)
            ctx.cache[key] = im
        im = ctx.cache[key].copy()
        # hạt bụi sáng trôi chậm
        d = ImageDraw.Draw(im)
        rng = np.random.default_rng(7)
        L = ctx.layout
        for k in range(26):
            px = (rng.random() * L.w + t * 8 * (rng.random() - .5)) % L.w
            py = (rng.random() * L.h - t * (10 + 20 * rng.random())) % L.h
            a = 0.4 + 0.6 * abs(math.sin(t * (0.5 + rng.random()) + k))
            c = tuple(int(v * a) for v in (90, 200, 255))
            r = 1.5 + rng.random() * 2
            d.ellipse((px - r, py - r, px + r, py + r), fill=c)
        return im

    # ---------- thân cảnh ----------
    def draw_body(self, img, scene, lt, ctx, box):
        v = scene.visual
        x0, y0, x1, y1 = box
        bw, bh = x1 - x0, y1 - y0
        items = model_items(v)
        big = v.get("big")
        callouts = v.get("callouts", []) or []
        if big:
            mh = bh * 0.62
        else:
            mh = bh
        # lớp nét (L) ở độ phân giải gấp SS
        W, H = int(bw * SS), int(bh * SS)
        layers: dict[tuple, Image.Image] = {}
        n = len(items)
        anchors = []
        for k, it in enumerate(items):
            name = it.get("model")
            if name not in meshes.MODELS:
                continue
            m = meshes.get(name)
            col = COLORS.get(it.get("color", "cyan"), COLORS["cyan"])
            lay = layers.setdefault(col, Image.new("L", (W, H), 0))
            d = ImageDraw.Draw(lay)
            appear = ease_out(prog(lt, 0.15 + 0.25 * k, 0.7))
            if appear <= 0:
                continue
            spin = it.get("spin", 0.5)
            ang = math.radians(it.get("yaw", 25)) + lt * spin
            tilt = math.radians(it.get("tilt", 18))
            if n == 1:
                cx, cy = bw / 2, mh * 0.5
                rad = min(bw, mh) * 0.36 * it.get("scale", 1.0)
            else:
                cols = n if n <= 3 else 2
                r_, c_ = divmod(k, cols)
                rows = -(-n // cols)
                cw, ch = bw / cols, mh / rows
                cx, cy = cw * (c_ + .5), ch * (r_ + .5)
                rad = min(cw, ch) * 0.36 * it.get("scale", 1.0)
            cy += math.sin(lt * 1.6 + k) * rad * 0.04
            pulse = 1 + (0.05 * math.sin(lt * 6) if it.get("pulse") else 0)
            self._draw_mesh(d, m, cx * SS, cy * SS, rad * SS * appear * pulse, ang, tilt, appear)
            anchors.append((x0 + cx, y0 + cy, rad, it.get("label")))
        self._composite(img, box, layers, lt)

        dr = ImageDraw.Draw(img)
        # nhãn dưới từng mô hình
        for ax, ay, rad, lab in anchors:
            if lab:
                self._pill(dr, img, lab, ax, ay + rad * 1.12, lt, 0.6, ctx)
        # chú thích quanh mô hình
        if callouts and anchors:
            ax, ay, rad, _ = anchors[0]
            m = len(callouts)
            for k, text in enumerate(callouts):
                side = -1 if k % 2 == 0 else 1
                row = k // 2
                rows = -(-m // 2)
                ty = ay - rad * 0.7 + (row + 0.5) * (rad * 1.4 / rows)
                tx = ax + side * rad * 1.05
                tx = min(max(tx, x0 + 150), x1 - 150)
                a = ease_out(prog(lt, 0.7 + 0.35 * k, 0.35))
                if a <= 0:
                    continue
                px = ax + side * rad * 0.45
                dr.line([(px, ay + (ty - ay) * 0.4), (tx - side * 10, ty)], fill=(120, 220, 255), width=3)
                dr.ellipse((px - 6, ay + (ty - ay) * 0.4 - 6, px + 6, ay + (ty - ay) * 0.4 + 6), fill=(120, 220, 255))
                self._pill(dr, img, text, tx, ty, lt, 0.7 + 0.35 * k, ctx)
        if big:
            self._big(img, big, v.get("big_sub"), (x0 + x1) / 2, y0 + mh + (bh - mh) * 0.42, lt, ctx)

    def _draw_mesh(self, d, m, cx, cy, rad, ang, tilt, appear):
        v = m.v
        ca, sa = math.cos(ang), math.sin(ang)
        x = v[:, 0] * ca + v[:, 2] * sa
        z = -v[:, 0] * sa + v[:, 2] * ca
        y = v[:, 1]
        ct, st = math.cos(tilt), math.sin(tilt)
        y2 = y * ct - z * st
        z2 = y * st + z * ct
        persp = 3.2 / (3.2 + z2)
        px = cx + x * rad * persp
        py = cy - y2 * rad * persp
        lw = max(2, int(rad / 90 * 3))
        depth = (z2 - z2.min()) / max(1e-6, (z2.max() - z2.min()))
        e = m.e
        if len(e):
            ez = depth[e[:, 0]] + depth[e[:, 1]]
            order = np.argsort(-ez)  # xa vẽ trước
            for idx in order:
                i, j = e[idx]
                val = int((255 - 150 * ez[idx] / 2) * appear)
                d.line([(px[i], py[i]), (px[j], py[j])], fill=val, width=lw)
        for i, r in m.dots:
            rr = r * rad * persp[i]
            val = int((255 - 120 * depth[i]) * appear)
            d.ellipse((px[i] - rr, py[i] - rr, px[i] + rr, py[i] + rr), outline=val, width=lw)

    def _composite(self, img, box, layers, lt):
        x0, y0, x1, y1 = [int(v) for v in box]
        bw, bh = x1 - x0, y1 - y0
        if not layers or bw <= 0 or bh <= 0:
            return
        region = np.asarray(img.crop((x0, y0, x1, y1)), np.float32)
        for col, lay in layers.items():
            core = np.asarray(lay.resize((bw, bh), Image.BOX), np.float32) / 255.0
            small = lay.resize((max(1, bw // GLOW_DOWN), max(1, bh // GLOW_DOWN)), Image.BOX)
            glow1 = small.filter(ImageFilter.GaussianBlur(3)).resize((bw, bh), Image.BILINEAR)
            glow2 = small.filter(ImageFilter.GaussianBlur(9)).resize((bw, bh), Image.BILINEAR)
            g = (np.asarray(glow1, np.float32) * 2.2 + np.asarray(glow2, np.float32) * 2.6) / 255.0
            c = np.array(col, np.float32)
            white = np.array([255, 255, 255], np.float32)
            region += g[..., None] * c * 0.9
            region = region * (1 - core[..., None]) + core[..., None] * (c * 0.45 + white * 0.55)
        img.paste(Image.fromarray(np.clip(region, 0, 255).astype(np.uint8)), (x0, y0))

    def _pill(self, d, img, text, cx, cy, lt, start, ctx):
        a = ease_out(prog(lt, start, 0.35))
        if a <= 0:
            return
        f = brand.font("bold", 40 if ctx.layout.portrait else 32)
        w = d.textlength(text, font=f)
        pad = 22
        h = f.size + 24
        box = (cx - w / 2 - pad, cy - h / 2, cx + w / 2 + pad, cy + h / 2)
        d.rounded_rectangle(box, h / 2, fill=(8, 24, 40), outline=(90, 220, 255), width=3)
        if a > 0.5:
            d.text((cx, cy), text, font=f, fill=(225, 248, 255), anchor="mm")

    def _big(self, img, text, sub, cx, cy, lt, ctx):
        sc = pop(lt, 0.5, 0.45)
        if sc <= 0.01:
            return
        size = int((150 if ctx.layout.portrait else 120) * min(sc, 1.1))
        f = brand.font("black", max(10, size))
        # chữ phát sáng: vẽ lên lớp riêng rồi làm mờ
        L = ctx.layout
        lay = Image.new("L", (L.w, int(size * 1.6)), 0)
        dl = ImageDraw.Draw(lay)
        dl.text((cx, size * 0.8), text, font=f, fill=255, anchor="mm")
        glow = lay.filter(ImageFilter.GaussianBlur(14))
        y0 = int(cy - size * 0.8)
        orange = Image.new("RGB", lay.size, (255, 140, 40))
        base = img.crop((0, y0, L.w, y0 + lay.height))
        base = Image.composite(orange, base, glow.point(lambda v: min(255, int(v * 1.6))))
        base = Image.composite(Image.new("RGB", lay.size, (255, 236, 210)), base, lay)
        img.paste(base, (0, y0))
        if sub and sc > 0.9:
            d = ImageDraw.Draw(img)
            fs = brand.font("semibold", 42 if L.portrait else 34)
            d.text((cx, cy + size * 0.75), sub, font=fs, fill=(190, 215, 240), anchor="mm")

    # ---------- soát ----------
    def catalog(self):
        return {"model": sorted(meshes.MODELS), "color": list(COLORS)}

    def validate(self, v):
        errs = []
        allowed = self.common_keys | MODEL_KEYS | {"models", "callouts", "big", "big_sub", "kicker"}
        for key in v:
            if key not in allowed:
                errs.append(f"khoá '{key}' không dùng cho kiểu Neon")
        items = model_items(v)
        if not items and not v.get("title_card") and not v.get("big"):
            errs.append("cảnh Neon cần 'model', 'models' hoặc 'big'")
        if len(items) > 4:
            errs.append("tối đa 4 mô hình một cảnh")
        for it in items:
            if it.get("model") not in meshes.MODELS:
                errs.append(f"mô hình '{it.get('model')}' không có")
            if it.get("color", "cyan") not in COLORS:
                errs.append(f"màu '{it.get('color')}' không có")
        if len(v.get("callouts", []) or []) > 4:
            errs.append("tối đa 4 chú thích")
        return errs
