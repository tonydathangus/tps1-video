"""Kiểu Vẽ tay: bàn tay cầm bút vẽ từng nét rồi tô màu, trên nền giấy."""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw

from .. import brand, sketches
from ..aa import AALayer
from ..anim import clamp, ease_in_out, ease_out, prog
from .base import Style

PAPER = (252, 250, 244)
INK = (40, 44, 48)
SKIN = (241, 194, 160)
SKIN_D = (214, 160, 125)
ASSET_HAND = brand.ASSET_DIR / "hand.png"   # tuỳ chọn: ảnh bàn tay thật, đầu bút ở góc dưới-trái


class VeTay(Style):
    name = "vetay"
    label = "Vẽ tay"

    def caption_colors(self):
        return INK, brand.ORANGE, None

    def background(self, ctx, t):
        key = ("bg", self.name)
        if key not in ctx.cache:
            L = ctx.layout
            rng = np.random.default_rng(3)
            noise = rng.normal(0, 3.2, (L.h // 2, L.w // 2)).astype(np.float32)
            noise = np.kron(noise, np.ones((2, 2), np.float32))[:L.h, :L.w]
            base = np.array(PAPER, np.float32)[None, None, :] + noise[..., None]
            ctx.cache[key] = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
        return ctx.cache[key]

    # ---------- bố cục ----------
    def _slots(self, n, box, portrait):
        x0, y0, x1, y1 = box
        bw, bh = x1 - x0, y1 - y0
        if n == 1:
            s = min(bw * 0.7, bh * 0.75)
            return [((x0 + x1) / 2, y0 + bh * 0.45, s)]
        if portrait and n > 2:
            cols = 2
        else:
            cols = min(n, 3 if portrait else 4)
        rows = -(-n // cols)
        cw, ch = bw / cols, bh / rows
        s = min(cw * (0.86 if n <= 2 else 0.78), ch * (0.6 if n <= 2 else 0.66))
        out = []
        for k in range(n):
            r, c = divmod(k, cols)
            in_row = min(cols, n - r * cols)
            off = (cols - in_row) * cw / 2
            out.append((x0 + off + cw * (c + .5), y0 + ch * (r + .45), s))
        return out

    # ---------- thân cảnh ----------
    def draw_body(self, img, scene, lt, ctx, box):
        v = scene.visual
        L = ctx.layout
        items = [d for d in (v.get("draw") or []) if d in sketches.SKETCHES]
        labels = v.get("labels") or []
        write = v.get("write")
        x0, y0, x1, y1 = box
        if write:
            # chữ viết tay chiếm nửa trên nếu có hình
            wbox = (x0, y0, x1, y0 + (y1 - y0) * (0.4 if items else 0.9))
            box = (x0, wbox[3], x1, y1) if items else box
        avail = max(1.4, scene.audio_dur * 0.65)
        t_write = 0.0
        tip = None
        if write:
            t_write = min(1.6, avail * 0.4)
            tip = self._write(img, write, wbox, lt, 0.15, t_write, ctx)
        n = len(items)
        slots = self._slots(n, box, L.portrait) if n else []
        cell_w = (box[2] - box[0]) / (min(n, 2) if L.portrait else min(n, 4)) * 0.9 if n else 0
        per = min(1.5, (avail - t_write) / max(n, 1)) if n else 0
        fill_l = AALayer(box, 2)
        ink_l = AALayer(box, 2)
        start0 = 0.15 + t_write
        label_jobs = []
        for k, (name, (cx, cy, s)) in enumerate(zip(items, slots)):
            strokes, fills, lengths = sketches.get(name)
            st = start0 + k * per
            p = prog(lt, st, per * 0.85)
            if p <= 0:
                continue
            sc = s / 100.0
            ox, oy = cx - 50 * sc, cy - 50 * sc
            # tô màu sau khi vẽ xong nét
            fa = ease_out(prog(lt, st + per * 0.85, 0.45))
            if fa > 0:
                for pts, col in fills:
                    q = [(ox + (x + 0.6) * sc, oy + (y + 0.9) * sc) for x, y in pts]
                    fill_l.polygon(q, fill=col + (int(225 * fa),))
            # nét: lộ dần theo độ dài
            total = sum(lengths)
            show = total * p
            width = max(3.0, s * 0.028)
            for pts, ln in zip(strokes, lengths):
                if show <= 0:
                    break
                q = [(ox + x * sc, oy + y * sc) for x, y in pts]
                if p >= 1 or show >= ln - 1e-6:
                    ink_l.line(q, INK + (255,), width)
                    show -= ln
                else:
                    part, acc = [q[0]], 0.0
                    for a_, b_ in zip(q, q[1:]):
                        dd = math.dist(a_, b_) / sc
                        if acc + dd > show:
                            r = (show - acc) / max(dd, 1e-6)
                            part.append((a_[0] + (b_[0] - a_[0]) * r, a_[1] + (b_[1] - a_[1]) * r))
                            break
                        part.append(b_)
                        acc += dd
                    if len(part) >= 2:
                        ink_l.line(part, INK + (255,), width)
                    tip = part[-1]
                    show = 0
            if p < 1 and tip is None:
                tip = (cx, cy)
            if k < len(labels) and labels[k]:
                label_jobs.append((labels[k], cx, cy + s * 0.56, st + per * 0.9, s, cell_w))
        fill_l.composite(img)
        ink_l.composite(img)
        d = ImageDraw.Draw(img)
        for text, cx, ly, st, s, cw in label_jobs:
            self._label(d, text, cx, ly, lt, st, s, ctx, cw)
        # mũi tên nối các hình (tuỳ chọn)
        if v.get("connect") and n >= 2:
            self._connectors(img, slots, lt, start0, per)
        # bàn tay
        end_draw = start0 + n * per
        if tip is not None:
            self._hand(img, tip, ctx, lt)
        else:
            # rút tay ra khỏi khung sau khi vẽ xong
            k = ease_in_out(prog(lt, end_draw + 0.1, 0.4))
            if k < 1 and (n or write):
                last = slots[-1] if slots else ((x0 + x1) / 2, (y0 + y1) / 2, 0)
                hx = last[0] + k * L.w * 0.8
                hy = last[1] + k * L.h * 0.55
                self._hand(img, (hx, hy), ctx, lt)

    def _label(self, d, text, cx, y, lt, st, s, ctx, max_w=None):
        p = prog(lt, st, 0.5)
        if p <= 0:
            return
        size = int(min(50, max(30, s * 0.15))) if ctx.layout.portrait else int(min(44, max(26, s * 0.15)))
        f = brand.font("bold", size)
        lines = brand.wrap(d, text, f, int(max_w)) if max_w else [text]
        total = sum(len(l) for l in lines)
        shown = int(total * p)
        lh = int(size * 1.25)
        for i, l in enumerate(lines):
            part = l[:max(0, shown)]
            shown -= len(l)
            w = d.textlength(l, font=f)
            if part:
                d.text((cx - w / 2, y + i * lh), part, font=f, fill=INK)
            if p >= 1:
                uy = y + i * lh + size * 1.2
                d.line([(cx - w / 2, uy), (cx + w / 2, uy + 3)], fill=brand.ORANGE, width=5)

    def _write(self, img, text, box, lt, st, dur, ctx):
        x0, y0, x1, y1 = box
        d = ImageDraw.Draw(img)
        if "\n" in text:
            lines = text.split("\n")
            size = 110 if ctx.layout.portrait else 90
            while size > 36 and (max(d.textlength(l, font=brand.font("extrabold", size)) for l in lines) > x1 - x0 - 80
                                 or len(lines) * size * 1.18 > y1 - y0 - 20):
                size -= 4
            f, lh = brand.font("extrabold", size), int(size * 1.18)
        else:
            f, lines, lh = brand.fit_font(d, text, "extrabold", int(x1 - x0 - 80), int(y1 - y0 - 20),
                                          start=110 if ctx.layout.portrait else 90, min_size=36)
        total = sum(len(l) for l in lines)
        p = prog(lt, st, dur)
        shown = int(total * p)
        ty = (y0 + y1) / 2 - len(lines) * lh / 2
        tip = None
        for i, l in enumerate(lines):
            w = d.textlength(l, font=f)
            lx = (x0 + x1) / 2 - w / 2
            part = l[:max(0, shown)]
            shown -= len(l)
            if part:
                d.text((lx, ty + i * lh), part, font=f, fill=brand.GREEN_DARK)
                if p < 1 and 0 < len(part) < len(l) + 1:
                    tip = (lx + d.textlength(part, font=f), ty + i * lh + lh * 0.75)
        return tip if p < 1 else None

    def _connectors(self, img, slots, lt, start0, per):
        a = AALayer((0, 0, img.width, img.height), 1)
        for k in range(len(slots) - 1):
            (ax, ay, s1), (bx, by, s2) = slots[k], slots[k + 1]
            p = ease_out(prog(lt, start0 + (k + 1) * per - 0.1, 0.3))
            if p <= 0 or abs(ay - by) > 5:
                continue
            sx, ex = ax + s1 * 0.42, bx - s2 * 0.42
            mx = sx + (ex - sx) * p
            a.line([(sx, ay), (mx, ay)], brand.ORANGE + (255,), 6)
            if p >= 1:
                a.line([(ex - 18, ay - 14), (ex, ay), (ex - 18, ay + 14)], brand.ORANGE + (255,), 6)
        a.composite(img)

    # ---------- bàn tay cầm bút ----------
    def _hand(self, img, tip, ctx, lt):
        L = ctx.layout
        sc = 1.0 if L.portrait else 0.72
        x, y = tip
        y += math.sin(lt * 18) * 1.5  # rung nhẹ khi vẽ
        if ASSET_HAND.exists():
            key = ("hand", sc)
            if key not in ctx.cache:
                im = Image.open(ASSET_HAND).convert("RGBA")
                h = int(420 * sc)
                ctx.cache[key] = im.resize((int(im.width * h / im.height), h), Image.LANCZOS)
            hand = ctx.cache[key]
            img.paste(hand, (int(x), int(y - hand.height)), hand)
            return
        box = (int(x - 40 * sc), int(y - 420 * sc), int(x + 520 * sc), int(y + 60 * sc))
        a = AALayer(box, 2)
        ang = math.radians(-58)          # bút nghiêng lên phải

        def P(u, v):  # toạ độ theo trục bút: u dọc bút (từ đầu bút), v vuông góc
            return (x + (u * math.cos(ang) - v * math.sin(ang)) * sc,
                    y + (u * math.sin(ang) + v * math.cos(ang)) * sc)

        # tay áo
        a.polygon([P(250, -70), P(250, 95), P(520, 150), P(520, -120)], fill=brand.GREEN + (255,))
        a.polygon([P(240, -72), P(240, 97), P(262, 100), P(262, -75)], fill=brand.GREEN_DARK + (255,))
        # thân bút
        a.polygon([P(0, 0), P(26, -9), P(26, 9)], fill=(70, 70, 75, 255))
        a.polygon([P(26, -9), P(230, -11), P(230, 11), P(26, 9)], fill=brand.ORANGE + (255,), outline=(150, 70, 20, 255), width=1.5)
        # bàn tay: lòng bàn tay + ngón
        palm = [P(95, -40), P(150, -62), P(235, -60), P(250, 10), P(220, 88), P(150, 70), P(105, 30)]
        a.polygon(palm, fill=SKIN + (255,), outline=SKIN_D + (255,), width=2)
        for k, (u, v_, ln) in enumerate(((70, -18, 70), (86, 4, 62), (100, 26, 56))):
            p0, p1 = P(u + ln, v_), P(u, v_)
            a.line([p0, p1], SKIN_D + (255,), 30)
            a.line([p0, p1], SKIN + (255,), 26)
        # ngón cái
        a.line([P(160, -58), P(110, -30), P(76, -22)], SKIN_D + (255,), 32)
        a.line([P(160, -58), P(110, -30), P(76, -22)], SKIN + (255,), 28)
        a.circle(*P(76, -22), 3 * sc, fill=(240, 220, 210, 255))
        a.composite(img)

    # ---------- soát ----------
    def catalog(self):
        return {"draw": sorted(sketches.SKETCHES)}

    def validate(self, v):
        errs = []
        allowed = self.common_keys | {"draw", "labels", "write", "connect", "kicker"}
        for key in v:
            if key not in allowed:
                errs.append(f"khoá '{key}' không dùng cho kiểu Vẽ tay")
        for d in v.get("draw", []) or []:
            if d not in sketches.SKETCHES:
                errs.append(f"hình '{d}' không có")
        if len(v.get("draw", []) or []) > 6:
            errs.append("tối đa 6 hình một cảnh")
        if not v.get("draw") and not v.get("write") and not v.get("title_card"):
            errs.append("cảnh Vẽ tay cần 'draw' hoặc 'write'")
        return errs
