"""Kiểu Minh hoạ: dùng hình minh hoạ thật (vd. tạo bằng Canva), nền nhiều màu, hình hiện ra như đang vẽ."""
from __future__ import annotations

import math
from collections import deque
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .. import brand
from ..anim import back_out, ease_out, prog
from .base import Style

IMG_DIR = brand.ASSET_DIR / "minhhoa"
CACHE_DIR = Path.home() / ".cache" / "tps1-video" / "minhhoa"

BGS = {
    "cam": (255, 138, 61), "xanh_la": (34, 170, 105), "xanh_duong": (59, 130, 246), "vang": (250, 196, 45),
    "tim": (132, 90, 230), "hong": (236, 80, 150), "do": (232, 72, 72), "xanh_ngoc": (20, 170, 160),
    "navy": (35, 48, 100),
}
CYCLE = ["xanh_la", "cam", "xanh_duong", "hong", "tim", "xanh_ngoc", "vang", "do"]
INK = (28, 32, 40)


def _mix(c, d, k):
    return tuple(int(a + (b - a) * k) for a, b in zip(c, d))


def _lum(c):
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def image_path(name: str) -> Path:
    p = Path(name)
    if p.suffix and p.exists():
        return p
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        q = IMG_DIR / f"{name}{ext}"
        if q.exists():
            return q
    return IMG_DIR / f"{name}.png"


@lru_cache(maxsize=32)
def cutout(name: str, size: int) -> tuple[Image.Image, np.ndarray]:
    """Tách nền trắng (loang từ mép ảnh) → ảnh RGBA cỡ size, và mặt nạ nét viền (0..1)."""
    src = image_path(name)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache = CACHE_DIR / f"{src.stem}_{size}_{int(src.stat().st_mtime)}.png"
    if cache.exists():
        rgba = Image.open(cache).convert("RGBA")
    else:
        im = Image.open(src).convert("RGB")
        im.thumbnail((size, size), Image.LANCZOS)
        arr = np.asarray(im).astype(np.int16)
        h, w = arr.shape[:2]
        white = (arr.min(axis=2) > 232) & (np.ptp(arr, axis=2) < 22)
        bg = np.zeros((h, w), bool)
        q = deque()
        for x in range(w):
            for y in (0, h - 1):
                if white[y, x] and not bg[y, x]:
                    bg[y, x] = True
                    q.append((y, x))
        for y in range(h):
            for x in (0, w - 1):
                if white[y, x] and not bg[y, x]:
                    bg[y, x] = True
                    q.append((y, x))
        while q:
            y, x = q.popleft()
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and white[ny, nx] and not bg[ny, nx]:
                    bg[ny, nx] = True
                    q.append((ny, nx))
        alpha = Image.fromarray(np.where(bg, 0, 255).astype(np.uint8))
        alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
        rgba = im.convert("RGBA")
        rgba.putalpha(alpha)
        rgba.save(cache)
    arr = np.asarray(rgba).astype(np.float32)
    lum = arr[..., :3] @ np.array([0.299, 0.587, 0.114], np.float32)
    lines = np.clip((110 - lum) / 70, 0, 1) * (arr[..., 3] / 255)
    return rgba, lines


class MinhHoa(Style):
    name = "minhhoa"
    label = "Minh hoạ"
    dark = True  # logo dạng sáng

    def caption_colors(self):
        return INK, (230, 90, 20), None

    def track_color(self):
        return (255, 255, 255)

    def muted_color(self):
        return (110, 116, 124)

    def _bg_color(self, ctx, scene):
        name = scene.visual.get("bg") if scene else None
        if name in BGS:
            return BGS[name]
        idx = scene.index if scene else 0
        return BGS[CYCLE[idx % len(CYCLE)]]

    def background(self, ctx, t):
        # nền thật sự được vẽ trong draw() theo màu từng cảnh; ở đây trả nền trung tính
        key = ("bg", self.name)
        if key not in ctx.cache:
            ctx.cache[key] = Image.new("RGB", (ctx.layout.w, ctx.layout.h), BGS["xanh_la"])
        return ctx.cache[key]

    def _paint_bg(self, img, col, ctx, t, seed):
        L = ctx.layout
        key = ("bgcol", col)
        if key not in ctx.cache:
            y = np.linspace(0, 1, L.h, dtype=np.float32)[:, None, None]
            top = np.array(_mix(col, (255, 255, 255), 0.12), np.float32)
            bot = np.array(_mix(col, (0, 0, 0), 0.12), np.float32)
            arr = np.broadcast_to(top * (1 - y) + bot * y, (L.h, L.w, 3))
            ctx.cache[key] = Image.fromarray(arr.astype(np.uint8))
        img.paste(ctx.cache[key])
        d = ImageDraw.Draw(img)
        rng = np.random.default_rng(seed)
        light = _mix(col, (255, 255, 255), 0.28)
        dark = _mix(col, (0, 0, 0), 0.1)
        for k in range(16):
            x = rng.random() * L.w
            y0 = rng.random() * L.h
            y = (y0 - t * (6 + 10 * rng.random())) % L.h
            x += math.sin(t * 0.6 + k) * 10
            r = 8 + rng.random() * 26
            kind = k % 4
            c = light if k % 3 else dark
            if kind == 0:
                d.ellipse((x - r, y - r, x + r, y + r), fill=c)
            elif kind == 1:
                d.ellipse((x - r, y - r, x + r, y + r), outline=c, width=6)
            elif kind == 2:
                a = t * 0.8 + k
                pts = [(x + r * 1.2 * math.cos(a + i * math.pi / 2.5) * (1 if i % 2 == 0 else .45),
                        y + r * 1.2 * math.sin(a + i * math.pi / 2.5) * (1 if i % 2 == 0 else .45)) for i in range(10)]
                d.polygon(pts, fill=c)
            else:
                d.line([(x - r, y), (x + r, y)], fill=c, width=6)
                d.line([(x, y - r), (x, y + r)], fill=c, width=6)

    # ---------- vẽ cảnh ----------
    def draw(self, img, scene, lt, ctx):
        L = ctx.layout
        v = scene.visual
        col = self._bg_color(ctx, scene)
        self._paint_bg(img, col, ctx, scene.start + lt, seed=scene.index + 11)
        light_text = _lum(col) < 175
        title_col = brand.WHITE if light_text else INK
        x0, y0, x1, y1 = L.visual
        d = ImageDraw.Draw(img)
        top = y0
        if v.get("title_card"):
            self._title_card(img, scene, lt, ctx, col, title_col)
        else:
            chap = v.get("chapter")
            if chap:
                a = ease_out(prog(lt, 0, 0.3))
                f = brand.font("black", 34 if L.portrait else 28)
                w = d.textlength(chap, font=f)
                cx = (x0 + x1) / 2
                d.rounded_rectangle((cx - w / 2 - 26, top + 4, cx - w / 2 - 26 + (w + 52) * a, top + 60), 28,
                                    fill=brand.WHITE)
                if a > 0.7:
                    d.text((cx, top + 32), chap, font=f, fill=col if _lum(col) < 200 else INK, anchor="mm")
                top += 80
            title = v.get("title")
            if title:
                f, lines, lh = brand.fit_font(d, title, "black", x1 - x0 - 40, 220 if L.portrait else 120,
                                              start=82 if L.portrait else 62, min_size=36)
                a = ease_out(prog(lt, 0.05, 0.35))
                ty = top + 6 + (1 - a) * 24
                for i, line in enumerate(lines):
                    w = d.textlength(line, font=f)
                    tx = (x0 + x1) / 2 - w / 2
                    d.text((tx + 4, ty + i * lh + 5), line, font=f, fill=_mix(col, (0, 0, 0), 0.35))
                    d.text((tx, ty + i * lh), line, font=f, fill=title_col)
                top = int(top + len(lines) * lh + 30)
            if v.get("image"):
                self._illustration(img, v["image"], (x0, top, x1, y1), lt, ctx, col)
        self._caption_panel(img, ctx)

    def _title_card(self, img, scene, lt, ctx, col, title_col):
        v = scene.visual
        L = ctx.layout
        d = ImageDraw.Draw(img)
        x0, y0, x1, y1 = L.visual
        cx = (x0 + x1) / 2
        kicker = v.get("kicker", "")
        y = y0 + 20
        if kicker:
            f = brand.font("black", 44 if L.portrait else 36)
            w = d.textlength(kicker, font=f)
            a = ease_out(prog(lt, 0, 0.3))
            d.rounded_rectangle((cx - w / 2 - 30, y, cx - w / 2 - 30 + (w + 60) * a, y + 76), 38, fill=brand.WHITE)
            if a > 0.7:
                d.text((cx, y + 38), kicker, font=f, fill=col, anchor="mm")
            y += 110
        f, lines, lh = brand.fit_font(d, v.get("title", ""), "black", x1 - x0 - 40, 300 if L.portrait else 170,
                                      start=104 if L.portrait else 80, min_size=44)
        b = ease_out(prog(lt, 0.15, 0.4))
        for i, line in enumerate(lines):
            w = d.textlength(line, font=f)
            tx, ty = cx - w / 2, y + i * lh + (1 - b) * 30
            if b > 0:
                d.text((tx + 5, ty + 6), line, font=f, fill=_mix(col, (0, 0, 0), 0.35))
                d.text((tx, ty), line, font=f, fill=title_col)
        y += len(lines) * lh + 10
        if v.get("subtitle") and b > 0.4:
            fs = brand.font("bold", 50 if L.portrait else 40)
            d.text((cx, y + 30), v["subtitle"], font=fs, fill=title_col, anchor="mm")
            y += 90
        if v.get("image"):
            self._illustration(img, v["image"], (x0, y + 10, x1, y1), lt, ctx, col, start=0.35)

    def _illustration(self, img, name, box, lt, ctx, col, start=0.15):
        x0, y0, x1, y1 = [int(v) for v in box]
        bw, bh = x1 - x0, y1 - y0
        if bw < 50 or bh < 50:
            return
        size = int(min(bw * 0.92, bh * 0.98))
        rgba, lines = cutout(name, 1100)
        # đĩa tròn sáng phía sau
        cx, cy = (x0 + x1) / 2, y0 + bh / 2
        disc = ease_out(prog(lt, start - 0.1, 0.45))
        if disc > 0:
            r = size * 0.47 * back_out(min(disc, 1))
            d = ImageDraw.Draw(img)
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=_mix(col, (255, 255, 255), 0.78))
        # tiến độ: nét viền (vẽ dần theo đường chéo) rồi phủ màu
        p_line = prog(lt, start, 0.9)
        p_col = ease_out(prog(lt, start + 0.7, 0.5))
        if p_line <= 0:
            return
        zoom = 1.0 + 0.035 * min(1, lt / 6)
        bob = math.sin(lt * 1.8) * size * 0.008
        s = int(size * zoom)
        key = ("ill", name, s)
        if key not in ctx.cache:
            im = rgba.resize((s, s), Image.LANCZOS)
            ln = Image.fromarray((lines * 255).astype(np.uint8)).resize((s, s), Image.BILINEAR)
            yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
            grad = (xx + yy) / (2 * s)
            noise = np.random.default_rng(5).random((s // 8 + 1, s // 8 + 1)).astype(np.float32)
            noise = np.kron(noise, np.ones((8, 8), np.float32))[:s, :s]
            grad = np.clip(grad + (noise - .5) * 0.06, 0, 1)
            ctx.cache = {k: v for k, v in ctx.cache.items() if not (isinstance(k, tuple) and k[0] == "ill" and k[1] != name)}
            ctx.cache[key] = (im, np.asarray(ln, np.float32) / 255, grad)
        im, ln, grad = ctx.cache[key]
        px, py = int(cx - s / 2), int(cy - s / 2 + bob)
        if p_line < 1:
            soft = 0.08
            reveal = np.clip((p_line * (1 + soft) - grad) / soft, 0, 1)
        else:
            reveal = None
        if p_col < 1:
            # lớp nét đen
            m = ln if reveal is None else ln * reveal
            mask = Image.fromarray((m * 255 * (1 - p_col * 0.0)).astype(np.uint8))
            img.paste(INK, (px, py, px + s, py + s), mask)
        if p_col > 0:
            a = im.getchannel("A")
            if p_col < 1:
                a = a.point(lambda v, k=p_col: int(v * k))
            img.paste(im, (px, py), a)

    def _caption_panel(self, img, ctx):
        L = ctx.layout
        x0, y0, x1, y1 = L.caption
        key = ("panel", L.w, L.h)
        box = (x0 - 30, y0 - 10, x1 + 30, y1 + 50)
        if key not in ctx.cache:
            pad = 30
            w, h = box[2] - box[0], box[3] - box[1]
            sh = Image.new("L", (w + pad * 2, h + pad * 2), 0)
            ImageDraw.Draw(sh).rounded_rectangle((pad, pad + 8, pad + w, pad + h + 8), 40, fill=90)
            ctx.cache[key] = sh.filter(ImageFilter.GaussianBlur(12))
        img.paste((0, 0, 0), (box[0] - 30, box[1] - 30), ctx.cache[key])
        ImageDraw.Draw(img).rounded_rectangle(box, 40, fill=(255, 255, 255))

    # ---------- soát ----------
    def catalog(self):
        imgs = sorted(p.stem for p in IMG_DIR.glob("*.png")) if IMG_DIR.exists() else []
        return {"image": imgs, "bg": list(BGS)}

    def validate(self, v):
        errs = []
        allowed = self.common_keys | {"image", "bg", "chapter", "kicker"}
        for key in v:
            if key not in allowed:
                errs.append(f"khoá '{key}' không dùng cho kiểu Minh hoạ")
        if v.get("image") and not image_path(v["image"]).exists():
            errs.append(f"chưa có hình '{v['image']}' trong assets/minhhoa")
        if v.get("bg") and v["bg"] not in BGS:
            errs.append(f"màu nền '{v['bg']}' không có (chọn: {', '.join(BGS)})")
        if not v.get("image") and not v.get("title_card"):
            errs.append("cảnh Minh hoạ cần 'image'")
        return errs
