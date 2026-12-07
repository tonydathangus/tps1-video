"""Kiểu Bản tin: số liệu, biểu đồ cột/thanh/đường, vành khuyên, bảng, so sánh."""
from __future__ import annotations

import math

from PIL import Image, ImageDraw, ImageFilter

from .. import brand
from ..aa import AALayer
from ..anim import back_out, ease_out, prog
from .base import Style

TYPES = ("so_lon", "cot", "thanh", "duong", "vanh_khuyen", "bang", "so_sanh", "danh_sach")
BG = (244, 247, 243)
CARD = (255, 255, 255)
SOFT = (176, 214, 188)
GRID = (226, 232, 226)
PALETTE = [brand.GREEN, brand.ORANGE, (44, 120, 200), (150, 110, 210), (230, 180, 40), (120, 130, 125)]


def fmt(v: float, decimals: int = 0) -> str:
    """Định dạng số kiểu Việt Nam: 12.345,6"""
    s = f"{abs(v):,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return ("-" if v < 0 else "") + s


def _dec(v) -> int:
    s = str(v)
    return len(s.split(".")[1]) if "." in s else 0


class BanTin(Style):
    name = "bantin"
    label = "Bản tin"

    def background(self, ctx, t):
        key = ("bg", self.name)
        if key not in ctx.cache:
            L = ctx.layout
            im = Image.new("RGB", (L.w, L.h), BG)
            d = ImageDraw.Draw(im)
            d.rectangle((0, 0, L.w, 14), fill=brand.GREEN)
            d.rectangle((0, 14, L.w * 0.35, 22), fill=brand.ORANGE)
            # nhãn "BẢN TIN" góc phải
            f = brand.font("black", 30 if L.portrait else 26)
            txt = "SỐ LIỆU"
            w = d.textlength(txt, font=f)
            x1 = L.w - 60
            y = L.logo_xy[1] + L.logo_h / 2
            d.rounded_rectangle((x1 - w - 36, y - 26, x1, y + 26), 26, fill=brand.GREEN_DARK)
            d.text((x1 - w / 2 - 18, y), txt, font=f, fill=brand.WHITE, anchor="mm")
            ctx.cache[key] = im
        return ctx.cache[key]

    def _card(self, img, box, ctx):
        key = ("card", tuple(int(v) for v in box))
        if key not in ctx.cache:
            x0, y0, x1, y1 = [int(v) for v in box]
            pad = 30
            sh = Image.new("L", (x1 - x0 + pad * 2, y1 - y0 + pad * 2), 0)
            ImageDraw.Draw(sh).rounded_rectangle((pad, pad + 8, pad + x1 - x0, pad + y1 - y0 + 8), 36, fill=70)
            ctx.cache[key] = sh.filter(ImageFilter.GaussianBlur(14))
        sh = ctx.cache[key]
        x0, y0, x1, y1 = [int(v) for v in box]
        img.paste((180, 196, 184), (x0 - 30, y0 - 30), sh)
        ImageDraw.Draw(img).rounded_rectangle(box, 36, fill=CARD)

    # ---------- thân cảnh ----------
    def draw_body(self, img, scene, lt, ctx, box):
        v = scene.visual
        typ = v.get("type", "so_lon")
        x0, y0, x1, y1 = box
        L = ctx.layout
        card = (x0 + 10, y0, x1 - 10, y1 - (10 if L.portrait else 0))
        self._card(img, card, ctx)
        inner = (card[0] + 50, card[1] + 50, card[2] - 50, card[3] - 50)
        getattr(self, "_" + typ)(img, v, lt, ctx, inner)
        if v.get("note"):
            d = ImageDraw.Draw(img)
            f = brand.font("semibold", 30 if L.portrait else 26)
            d.text(((card[0] + card[2]) / 2, card[3] - 34), v["note"], font=f, fill=brand.GREY, anchor="mm")

    # số lớn đếm lên
    def _so_lon(self, img, v, lt, ctx, box):
        x0, y0, x1, y1 = box
        d = ImageDraw.Draw(img)
        val = float(v.get("value", 0))
        dec = int(v.get("decimals", _dec(v.get("value", 0))))
        k = ease_out(prog(lt, 0.2, 1.1))
        cur = val * k
        txt = f"{v.get('prefix', '')}{fmt(cur, dec)}"
        suf = v.get("suffix", "")
        cx, cy = (x0 + x1) / 2, y0 + (y1 - y0) * 0.42
        size = 230 if ctx.layout.portrait else 190
        f = brand.font("black", size)
        fs = brand.font("black", int(size * 0.45))
        while d.textlength(f"{v.get('prefix', '')}{fmt(val, dec)}", font=f) + d.textlength(suf, font=fs) > x1 - x0 - 20 and size > 60:
            size -= 10
            f, fs = brand.font("black", size), brand.font("black", int(size * 0.45))
        tw = d.textlength(txt, font=f)
        sw = d.textlength(suf, font=fs)
        sx = cx - (tw + sw + 10) / 2
        d.text((sx, cy), txt, font=f, fill=brand.GREEN_DARK, anchor="lm")
        d.text((sx + tw + 10, cy - size * 0.18), suf, font=fs, fill=brand.ORANGE, anchor="lm")
        # gạch dưới
        a = ease_out(prog(lt, 0.9, 0.5))
        uw = (x1 - x0) * 0.3 * a
        d.rounded_rectangle((cx - uw / 2, cy + size * 0.62, cx + uw / 2, cy + size * 0.62 + 12), 6, fill=brand.ORANGE)
        if v.get("label"):
            b = ease_out(prog(lt, 0.6, 0.5))
            if b > 0:
                brand.draw_text_block(d, (cx, cy + size * 0.62 + 50 + (1 - b) * 20), v["label"], "bold",
                                      54 if ctx.layout.portrait else 44, brand.INK, int(x1 - x0 - 40))

    # biểu đồ cột
    def _cot(self, img, v, lt, ctx, box):
        data = v.get("data", [])
        if not data:
            return
        x0, y0, x1, y1 = box
        d = ImageDraw.Draw(img)
        unit = v.get("unit", "")
        hl = v.get("highlight")
        vmax = max(float(x["value"]) for x in data) or 1
        fl = brand.font("bold", 34 if ctx.layout.portrait else 28)
        fv = brand.font("extrabold", 40 if ctx.layout.portrait else 32)
        base = y1 - 70
        top = y0 + 70
        for g in range(5):
            gy = base - (base - top) * g / 4
            d.line([(x0, gy), (x1, gy)], fill=GRID, width=2)
        n = len(data)
        slot = (x1 - x0) / n
        bw = slot * 0.6
        dec = max(_dec(x["value"]) for x in data)
        for k, item in enumerate(data):
            p = back_out(prog(lt, 0.2 + 0.12 * k, 0.6)) if prog(lt, 0.2 + 0.12 * k, 0.6) > 0 else 0
            h = (base - top) * float(item["value"]) / vmax * p
            cx = x0 + slot * (k + .5)
            col = brand.ORANGE if hl == k else (SOFT if hl is not None else brand.GREEN)
            if h > 2:
                d.rounded_rectangle((cx - bw / 2, base - h, cx + bw / 2, base), min(16, bw / 4), fill=col)
            d.text((cx, base + 36), str(item.get("label", "")), font=fl, fill=brand.INK, anchor="mm")
            if p > 0.6:
                d.text((cx, base - h - 32), fmt(float(item["value"]) * min(p, 1), dec) + unit, font=fv,
                       fill=brand.ORANGE if hl == k else brand.GREEN_DARK, anchor="mm")
        d.line([(x0, base), (x1, base)], fill=brand.INK, width=3)

    # thanh ngang
    def _thanh(self, img, v, lt, ctx, box):
        data = v.get("data", [])
        if not data:
            return
        x0, y0, x1, y1 = box
        d = ImageDraw.Draw(img)
        unit = v.get("unit", "")
        hl = v.get("highlight")
        vmax = max(float(x["value"]) for x in data) or 1
        n = len(data)
        row = min(240 if ctx.layout.portrait else 150, (y1 - y0) / n)
        fl = brand.font("bold", 46 if ctx.layout.portrait else 32)
        fv = brand.font("extrabold", 40 if ctx.layout.portrait else 32)
        ty = (y0 + y1) / 2 - row * n / 2
        dec = max(_dec(x["value"]) for x in data)
        for k, item in enumerate(data):
            p = ease_out(prog(lt, 0.2 + 0.15 * k, 0.8))
            y = ty + row * k
            d.text((x0, y + 8), str(item.get("label", "")), font=fl, fill=brand.INK)
            by0 = y + 8 + fl.size * 1.3
            bh = min(60, row * 0.3)
            maxw = (x1 - x0) * 0.8
            wv = maxw * float(item["value"]) / vmax * p
            col = brand.ORANGE if hl == k else (SOFT if hl is not None else brand.GREEN)
            d.rounded_rectangle((x0, by0, x1 - (x1 - x0) * 0.2, by0 + bh), bh / 2, fill=GRID)
            if wv > bh:
                d.rounded_rectangle((x0, by0, x0 + wv, by0 + bh), bh / 2, fill=col)
            if p > 0.05:
                d.text((x0 + max(wv, bh) + 18, by0 + bh / 2), fmt(float(item["value"]) * p, dec) + unit, font=fv,
                       fill=brand.ORANGE if hl == k else brand.GREEN_DARK, anchor="lm")

    # đường
    def _duong(self, img, v, lt, ctx, box):
        data = v.get("data", [])
        if len(data) < 2:
            return
        x0, y0, x1, y1 = box
        d = ImageDraw.Draw(img)
        unit = v.get("unit", "")
        vals = [float(x["value"]) for x in data]
        lo, hi = min(vals), max(vals)
        lo = min(0.0, lo) if v.get("from_zero", True) else lo - (hi - lo) * 0.15
        rng_ = (hi - lo) or 1
        base, top = y1 - 70, y0 + 80
        fl = brand.font("bold", 32 if ctx.layout.portrait else 26)
        fv = brand.font("extrabold", 38 if ctx.layout.portrait else 30)
        for g in range(5):
            gy = base - (base - top) * g / 4
            d.line([(x0, gy), (x1, gy)], fill=GRID, width=2)
        n = len(data)
        pts = [(x0 + 40 + (x1 - x0 - 80) * k / (n - 1), base - (base - top) * (vals[k] - lo) / rng_) for k in range(n)]
        p = ease_out(prog(lt, 0.2, 1.4)) * (n - 1)
        a = AALayer(box, 2)
        shown = [pts[0]]
        for k in range(1, n):
            if p >= k:
                shown.append(pts[k])
            elif p > k - 1:
                f_ = p - (k - 1)
                shown.append((pts[k - 1][0] + (pts[k][0] - pts[k - 1][0]) * f_, pts[k - 1][1] + (pts[k][1] - pts[k - 1][1]) * f_))
                break
        if len(shown) > 1:
            a.polygon(shown + [(shown[-1][0], base), (shown[0][0], base)], fill=(12, 176, 75, 40))
            a.line(shown, brand.GREEN + (255,), 8)
        dec = max(_dec(x["value"]) for x in data)
        hl = v.get("highlight", n - 1)
        for k, (px, py) in enumerate(pts):
            if p >= k:
                col = brand.ORANGE if k == hl else brand.GREEN
                a.circle(px, py, 13, fill=brand.WHITE + (255,), outline=col + (255,), width=6)
        a.composite(img)
        for k, (px, py) in enumerate(pts):
            d.text((px, base + 36), str(data[k].get("label", "")), font=fl, fill=brand.INK, anchor="mm")
            if p >= k and (k == hl or n <= 6):
                d.text((px, py - 40), fmt(vals[k], dec) + unit, font=fv,
                       fill=brand.ORANGE if k == hl else brand.GREEN_DARK, anchor="mm")

    # vành khuyên
    def _vanh_khuyen(self, img, v, lt, ctx, box):
        x0, y0, x1, y1 = box
        L = ctx.layout
        data = v.get("data")
        if not data:
            total = float(v.get("total", 100))
            data = [{"label": v.get("label", ""), "value": float(v.get("value", 0))},
                    {"label": "", "value": total - float(v.get("value", 0)), "muted": True}]
        tot = sum(float(x["value"]) for x in data) or 1
        if L.portrait:
            r = min((x1 - x0) * 0.34, (y1 - y0) * 0.28)
            cx, cy = (x0 + x1) / 2, y0 + r + 30
        else:
            r = min((x1 - x0) * 0.22, (y1 - y0) * 0.4)
            cx, cy = x0 + (x1 - x0) * 0.3, (y0 + y1) / 2
        ring_w = r * 0.32
        a = AALayer((cx - r - 10, cy - r - 10, cx + r + 10, cy + r + 10), 2)
        p = ease_out(prog(lt, 0.2, 1.2))
        start = -90.0
        a.arc((cx - r, cy - r, cx + r, cy + r), 0, 360, GRID + (255,), ring_w)
        for k, item in enumerate(data):
            sweep = 360 * float(item["value"]) / tot
            end = start + sweep * p
            if end - start > 0.5 and not item.get("muted"):
                col = PALETTE[k % len(PALETTE)]
                a.arc((cx - r, cy - r, cx + r, cy + r), start, end, col + (255,), ring_w)
            start += sweep * p
        a.composite(img)
        d = ImageDraw.Draw(img)
        main = data[0]
        pct = float(main["value"]) / tot * 100 * p
        f = brand.font("black", int(r * 0.42))
        d.text((cx, cy), fmt(pct, 0) + "%", font=f, fill=brand.GREEN_DARK, anchor="mm")
        # chú giải
        items = [x for x in data if not x.get("muted")]
        fl = brand.font("bold", 40 if L.portrait else 32)
        if L.portrait:
            lx, ly = x0 + 40, cy + r + 70
        else:
            lx, ly = x0 + (x1 - x0) * 0.58, cy - len(items) * 35
        for k, item in enumerate(items):
            b = ease_out(prog(lt, 0.6 + 0.15 * k, 0.4))
            if b <= 0:
                continue
            col = PALETTE[data.index(item) % len(PALETTE)]
            yy = ly + k * 70
            d.rounded_rectangle((lx, yy, lx + 36, yy + 36), 8, fill=col)
            share = float(item["value"]) / tot * 100
            d.text((lx + 56, yy + 18), f"{item.get('label', '')}  ·  {fmt(share, 0)}%", font=fl, fill=brand.INK, anchor="lm")

    # bảng
    def _bang(self, img, v, lt, ctx, box):
        x0, y0, x1, y1 = box
        d = ImageDraw.Draw(img)
        cols = v.get("columns", [])
        rows = v.get("rows", [])
        if not cols:
            return
        hlr = v.get("highlight_row")
        nc = len(cols)
        nr = len(rows) + 1
        rh = min(120, (y1 - y0) / nr)
        first_w = (x1 - x0) * (0.4 if nc > 2 else 0.5)
        other = (x1 - x0 - first_w) / max(nc - 1, 1)
        xs = [x0] + [x0 + first_w + other * k for k in range(nc)]
        fh = brand.font("extrabold", 36 if ctx.layout.portrait else 30)
        fc = brand.font("semibold", 36 if ctx.layout.portrait else 30)
        ty = (y0 + y1) / 2 - rh * nr / 2
        d.rounded_rectangle((x0, ty, x1, ty + rh), 18, fill=brand.GREEN)
        for c, name in enumerate(cols):
            cx = xs[c] + 24 if c == 0 else (xs[c] + xs[c + 1]) / 2
            d.text((cx, ty + rh / 2), str(name), font=fh, fill=brand.WHITE, anchor="lm" if c == 0 else "mm")
        for r_, row in enumerate(rows):
            a = ease_out(prog(lt, 0.25 + 0.18 * r_, 0.4))
            if a <= 0:
                continue
            y = ty + rh * (r_ + 1) + (1 - a) * 20
            if hlr == r_:
                d.rounded_rectangle((x0, y + 6, x1, y + rh - 6), 14, fill=(255, 236, 222))
            elif r_ % 2:
                d.rectangle((x0, y, x1, y + rh), fill=(247, 250, 247))
            for c, cell in enumerate(row[:nc]):
                cx = xs[c] + 24 if c == 0 else (xs[c] + xs[c + 1]) / 2
                col = brand.ORANGE if hlr == r_ and c > 0 else brand.INK
                d.text((cx, y + rh / 2), str(cell), font=fh if (hlr == r_ or c == 0) else fc, fill=col,
                       anchor="lm" if c == 0 else "mm")
            d.line([(x0, y + rh), (x1, y + rh)], fill=GRID, width=2)

    # so sánh hai con số
    def _so_sanh(self, img, v, lt, ctx, box):
        x0, y0, x1, y1 = box
        L = ctx.layout
        d = ImageDraw.Draw(img)
        sides = [v.get("left", {}), v.get("right", {})]
        if L.portrait:
            centers = [((x0 + x1) / 2, y0 + (y1 - y0) * 0.25), ((x0 + x1) / 2, y0 + (y1 - y0) * 0.75)]
        else:
            centers = [(x0 + (x1 - x0) * 0.25, (y0 + y1) / 2), (x0 + (x1 - x0) * 0.75, (y0 + y1) / 2)]
        size = 170 if L.portrait else 150
        for k, (side, (cx, cy)) in enumerate(zip(sides, centers)):
            p = ease_out(prog(lt, 0.2 + 0.5 * k, 0.9))
            if p <= 0:
                continue
            val = float(side.get("value", 0))
            dec = _dec(side.get("value", 0))
            col = brand.ORANGE if side.get("highlight") else brand.GREEN_DARK
            txt = f"{side.get('prefix', '')}{fmt(val * p, dec)}{side.get('suffix', '')}"
            sz = size
            while d.textlength(txt, font=brand.font("black", sz)) > (x1 - x0) * (0.9 if L.portrait else 0.45) and sz > 50:
                sz -= 8
            d.text((cx, cy - 30), txt, font=brand.font("black", sz), fill=col, anchor="mm")
            brand.draw_text_block(d, (cx, cy + sz * 0.5), side.get("label", ""), "bold", 46 if L.portrait else 38,
                                  brand.INK, int((x1 - x0) * (0.85 if L.portrait else 0.42)))
        vs = v.get("vs", "so với")
        b = ease_out(prog(lt, 0.55, 0.3))
        if b > 0:
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            f = brand.font("black", 40)
            w = d.textlength(vs, font=f) + 50
            d.rounded_rectangle((mx - w / 2, my - 36, mx + w / 2, my + 36), 36, fill=brand.ORANGE)
            d.text((mx, my), vs, font=f, fill=brand.WHITE, anchor="mm")

    # danh sách gạch đầu dòng
    def _danh_sach(self, img, v, lt, ctx, box):
        x0, y0, x1, y1 = box
        d = ImageDraw.Draw(img)
        items = v.get("items", [])
        n = max(len(items), 1)
        L = ctx.layout
        size = 60 if L.portrait else 44
        f = brand.font("bold", size)
        heights = [len(brand.wrap(d, it, f, int(x1 - x0 - 130))) * int(size * 1.25) for it in items]
        gap = 40
        total = sum(heights) + gap * (n - 1)
        y = (y0 + y1) / 2 - total / 2
        for k, (it, h) in enumerate(zip(items, heights)):
            a = ease_out(prog(lt, 0.25 + 0.35 * k, 0.4))
            if a > 0:
                dx = (1 - a) * 40
                d.ellipse((x0 + dx, y + 4, x0 + 64 + dx, y + 68), fill=brand.GREEN if k % 2 == 0 else brand.ORANGE)
                d.text((x0 + 32 + dx, y + 36), str(k + 1), font=brand.font("black", 38), fill=brand.WHITE, anchor="mm")
                lines = brand.wrap(d, it, f, int(x1 - x0 - 130))
                for i, l in enumerate(lines):
                    d.text((x0 + 100 + dx, y + 8 + i * int(size * 1.25)), l, font=f, fill=brand.INK)
            y += h + gap

    # ---------- soát ----------
    def catalog(self):
        return {"type": list(TYPES)}

    def validate(self, v):
        errs = []
        if v.get("title_card"):
            return errs
        typ = v.get("type")
        if typ not in TYPES:
            return [f"loại bản tin '{typ}' không có (chọn: {', '.join(TYPES)})"]
        allowed = self.common_keys | {"type", "note", "kicker", "value", "prefix", "suffix", "decimals", "label",
                                      "data", "unit", "highlight", "from_zero", "total", "columns", "rows",
                                      "highlight_row", "left", "right", "vs", "items"}
        for key in v:
            if key not in allowed:
                errs.append(f"khoá '{key}' không dùng cho kiểu Bản tin")
        if typ in ("cot", "thanh", "duong"):
            data = v.get("data") or []
            if len(data) < (2 if typ == "duong" else 1):
                errs.append(f"'{typ}' cần mảng data")
            if len(data) > 8:
                errs.append("tối đa 8 cột/thanh để còn đọc được")
            for x in data:
                if not isinstance(x.get("value"), (int, float)):
                    errs.append(f"giá trị không phải số: {x}")
        if typ == "so_lon" and not isinstance(v.get("value"), (int, float)):
            errs.append("'so_lon' cần value là số")
        if typ == "bang" and not v.get("columns"):
            errs.append("'bang' cần columns và rows")
        if typ == "danh_sach" and not v.get("items"):
            errs.append("'danh_sach' cần items")
        if typ == "so_sanh" and not (v.get("left") and v.get("right")):
            errs.append("'so_sanh' cần left và right")
        return errs
