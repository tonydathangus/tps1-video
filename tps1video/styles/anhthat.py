"""Kiểu Ảnh thật: ảnh chụp thật toàn màn hình, máy quay lia/zoom chậm (Ken Burns),
vòng khoanh chỉ đúng chỗ cần nhìn, thẻ tick hiện lần lượt, phụ đề chữ trắng viền đen."""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from .. import brand
from ..anim import back_out, ease_in_out, ease_out, prog
from .base import Style

IMG_DIR = brand.ASSET_DIR / "anhthat"
YELLOW = (255, 214, 64)
SHADOW = (0, 0, 0)


def image_path(name: str) -> Path:
    p = Path(name)
    if p.suffix and p.exists():
        return p
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        q = IMG_DIR / f"{name}{ext}"
        if q.exists():
            return q
    return IMG_DIR / f"{name}.jpg"


def chip_times(scene) -> list[float]:
    """Thời điểm (giây, tính từ đầu cảnh) từng thẻ tick hiện ra – dùng chung cho hình và tiếng 'pop'."""
    checks = scene.visual.get("checks") or []
    n = len(checks)
    if not n:
        return []
    span = max(0.8, scene.audio_dur * 0.85 - 0.5)
    return [0.5 + span * (i + 0.5) / n for i in range(n)]


def _marks(v) -> list[dict]:
    m = v.get("mark")
    if not m:
        return []
    return m if isinstance(m, list) else [m]


class AnhThat(Style):
    name = "anhthat"
    label = "Ảnh thật – ảnh chụp thật, zoom chậm, khoanh chỗ cần nhìn"
    dark = True
    logo_scale = 1.8
    logo_plain = True  # logo trong suốt, chỉ đổ bóng (không thẻ trắng)
    keys = {"image", "fit", "focus", "zoom", "step", "kicker", "checks", "mark", "credit", "big"}

    def caption_colors(self):
        return brand.WHITE, YELLOW, (0, 0, 0)

    def track_color(self):
        return (90, 90, 90)

    def muted_color(self):
        return (230, 230, 230)

    # ---------- ảnh ----------
    def _photo(self, ctx, name):
        key = ("photo", name)
        if key not in ctx.cache:
            im = Image.open(image_path(name)).convert("RGB")
            W, H = ctx.layout.w, ctx.layout.h
            # nền mờ cho ảnh ngang đặt kiểu "fit"
            k = max(W / im.width, H / im.height)
            bg = im.resize((int(im.width * k) + 1, int(im.height * k) + 1), Image.BILINEAR)
            bg = bg.crop(((bg.width - W) // 2, (bg.height - H) // 2, (bg.width - W) // 2 + W, (bg.height - H) // 2 + H))
            bg = bg.filter(ImageFilter.GaussianBlur(40))
            bg = Image.blend(bg, Image.new("RGB", bg.size, (0, 0, 0)), 0.45)
            ctx.cache[key] = (im.convert("RGBA"), bg)
        return ctx.cache[key]

    def _shade(self, ctx):
        key = ("shade",)
        if key not in ctx.cache:
            W, H = ctx.layout.w, ctx.layout.h
            a = Image.new("L", (1, H))
            for y in range(H):
                top = max(0.0, 1 - y / (H * 0.30)) ** 1.6 * 0.72
                bot = max(0.0, (y - H * 0.55) / (H * 0.45)) ** 1.4 * 0.85
                a.putpixel((0, y), int(255 * min(1.0, top + bot)))
            ctx.cache[key] = a.resize((W, H))
        return ctx.cache[key]

    def _view(self, ctx, v, lt, dur, ph):
        """Tính phép chiếu ảnh → màn hình tại thời điểm lt. Trả (s, Px, Py, Cx, Cy)."""
        W, H = ctx.layout.w, ctx.layout.h
        fit = bool(v.get("fit"))
        k = W / ph.width if fit else max(W / ph.width, H / ph.height)
        z0, z1 = v.get("zoom", [1.0, 1.12])
        a = ease_in_out(prog(lt, 0, max(dur, 0.1)))
        z = z0 + (z1 - z0) * a
        s = k * z
        fx, fy = v.get("focus", [0.5, 0.5])
        cx0, cy0 = ph.width / 2, ph.height / 2
        Px = cx0 + (fx * ph.width - cx0) * a
        Py = cy0 + (fy * ph.height - cy0) * a
        Cx, Cy = W / 2, (H * 0.46 if fit else H / 2)
        if not fit:  # không để lộ mép ảnh
            hw, hh = W / 2 / s, H / 2 / s
            Px = min(max(Px, hw), ph.width - hw)
            Py = min(max(Py, hh), ph.height - hh)
        return s, Px, Py, Cx, Cy

    def background(self, ctx, t):
        return Image.new("RGB", (ctx.layout.w, ctx.layout.h), (0, 0, 0))

    # ---------- vẽ cảnh ----------
    def draw(self, img, scene, lt, ctx):
        v = scene.visual
        W, H = ctx.layout.w, ctx.layout.h
        if v.get("image"):
            ph, bg = self._photo(ctx, v["image"])
            s, Px, Py, Cx, Cy = self._view(ctx, v, lt, scene.dur, ph)
            if v.get("fit"):
                img.paste(bg)
            layer = ph.transform((W, H), Image.AFFINE,
                                 (1 / s, 0, Px - Cx / s, 0, 1 / s, Py - Cy / s), Image.BICUBIC)
            img.paste(layer, (0, 0), layer)
            black = Image.new("RGB", (W, H), (0, 0, 0))
            img.paste(black, (0, 0), self._shade(ctx))
            for m in _marks(v):
                self._mark(img, m, lt, ph, (s, Px, Py, Cx, Cy))
        d = ImageDraw.Draw(img)
        if v.get("big"):
            self._hook(img, d, v, lt, ctx)
        else:
            self._heading(img, d, v, lt, ctx)
        self._chips(img, d, scene, lt, ctx)
        if v.get("credit"):
            f = brand.font("semibold", 22)
            txt = "Ảnh: " + v["credit"]
            d.text((W / 2, ctx.layout.progress_y + 40), txt, font=f, fill=(200, 200, 200), anchor="mm")

    def _text(self, d, xy, txt, f, fill, anchor="mm", sw=0):
        x, y = xy
        d.text((x + 4, y + 6), txt, font=f, fill=(0, 0, 0), anchor=anchor, stroke_width=sw, stroke_fill=(0, 0, 0))
        d.text((x, y), txt, font=f, fill=fill, anchor=anchor, stroke_width=sw, stroke_fill=(0, 0, 0))

    def _heading(self, img, d, v, lt, ctx):
        """Huy hiệu số bước + tiêu đề lớn ở trên."""
        W = ctx.layout.w
        title = v.get("title", "")
        step = v.get("step")
        y = 300
        a = back_out(prog(lt, 0.05, 0.4))
        if step is not None:
            r = int(58 * a)
            if r > 2:
                d.ellipse((W / 2 - r, y - r, W / 2 + r, y + r), fill=brand.ORANGE, outline=brand.WHITE, width=6)
                if a > 0.5:
                    d.text((W / 2, y), str(step), font=brand.font("black", 72), fill=brand.WHITE, anchor="mm")
            y += 110
        if title:
            b = ease_out(prog(lt, 0.2, 0.35))
            if b > 0:
                f, lines, lh = brand.fit_font(d, title.upper(), "black", W - 120, 230, start=104, min_size=48)
                for i, line in enumerate(lines):
                    self._text(d, (W / 2, y + i * lh + (1 - b) * 40), line, f, brand.WHITE, sw=4)

    def _hook(self, img, d, v, lt, ctx):
        """Cảnh mở đầu: dòng nhỏ + chữ cực lớn bật lên."""
        W = ctx.layout.w
        kick = v.get("kicker")
        y = 380
        if kick:
            a = ease_out(prog(lt, 0.0, 0.3))
            f = brand.font("black", 54)
            tw = d.textlength(kick, font=f)
            pw = (tw + 70) * a
            d.rounded_rectangle((W / 2 - pw / 2, y - 48, W / 2 + pw / 2, y + 48), 48, fill=brand.ORANGE)
            if a > 0.7:
                d.text((W / 2, y), kick, font=f, fill=brand.WHITE, anchor="mm")
            y += 120
        for i, line in enumerate(v["big"] if isinstance(v["big"], list) else [v["big"]]):
            b = back_out(prog(lt, 0.25 + i * 0.35, 0.4))
            if b <= 0:
                continue
            size = int((150 if i else 110) * (0.6 + 0.4 * b))
            f = brand.font("black", size)
            while size > 30 and d.textlength(line.upper(), font=f) > W - 90:
                size -= 4
                f = brand.font("black", size)
            col = YELLOW if i else brand.WHITE
            self._text(d, (W / 2, y + 40 + i * 170), line.upper(), f, col, sw=6)

    def _chips(self, img, d, scene, lt, ctx):
        checks = scene.visual.get("checks") or []
        if not checks:
            return
        W = ctx.layout.w
        times = chip_times(scene)
        f = brand.font("extrabold", 46)
        y0 = 1190
        bad = [c.startswith("!") for c in checks]
        checks = [c.lstrip("!") for c in checks]
        widths = [d.textlength(c, font=f) + 120 for c in checks]
        # xếp hàng, tràn thì xuống dòng
        rows, cur = [[]], 0
        for i, w in enumerate(widths):
            if rows[-1] and cur + w + 20 > W - 80:
                rows.append([])
                cur = 0
            rows[-1].append(i)
            cur += w + 20
        y0 -= (len(rows) - 1) * 100
        for r, row in enumerate(rows):
            tot = sum(widths[i] for i in row) + 20 * (len(row) - 1)
            x = W / 2 - tot / 2
            y = y0 + r * 100
            for i in row:
                a = back_out(prog(lt, times[i], 0.35))
                if a > 0:
                    w = widths[i]
                    cx = x + w / 2
                    ww, hh = w * a, 84 * a
                    d.rounded_rectangle((cx - ww / 2, y - hh / 2, cx + ww / 2, y + hh / 2), 42, fill=brand.WHITE)
                    if a > 0.6:
                        bx = cx - w / 2 + 44
                        if bad[i]:
                            d.ellipse((bx - 26, y - 26, bx + 26, y + 26), fill=(225, 45, 45))
                            d.line((bx - 11, y - 11, bx + 11, y + 11), fill=brand.WHITE, width=7)
                            d.line((bx - 11, y + 11, bx + 11, y - 11), fill=brand.WHITE, width=7)
                        else:
                            d.ellipse((bx - 26, y - 26, bx + 26, y + 26), fill=brand.GREEN)
                            d.line((bx - 13, y + 1, bx - 3, y + 11, bx + 14, y - 11), fill=brand.WHITE, width=7, joint="curve")
                        d.text((bx + 40, y), checks[i], font=f, fill=brand.INK, anchor="lm")
                x += widths[i] + 20

    def _mark(self, img, m, lt, ph, view):
        """Vòng khoanh vẽ dần + nhãn chỉ vào chỗ cần nhìn (toạ độ theo tỉ lệ ảnh)."""
        s, Px, Py, Cx, Cy = view
        t0 = float(m.get("t", 0.6))
        a = ease_out(prog(lt, t0, 0.55))
        if a <= 0:
            return
        sx = Cx + (m["x"] * ph.width - Px) * s
        sy = Cy + (m["y"] * ph.height - Py) * s
        r = m.get("r", 0.1) * ph.width * s
        sc = 2
        W, H = img.size
        pad = int(r + 30)
        box = (int(sx - pad), int(sy - pad), int(sx + pad), int(sy + pad))
        ov = Image.new("RGBA", ((box[2] - box[0]) * sc, (box[3] - box[1]) * sc), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        c = pad * sc
        rr = r * sc
        pulse = 1 + 0.04 * math.sin(lt * 6)
        rr *= pulse
        od.arc((c - rr, c - rr, c + rr, c + rr), -90, -90 + 360 * a, fill=(0, 0, 0, 120), width=22 * sc // 2 + 6)
        od.arc((c - rr, c - rr, c + rr, c + rr), -90, -90 + 360 * a, fill=YELLOW + (255,), width=10 * sc)
        ov = ov.resize((box[2] - box[0], box[3] - box[1]), Image.LANCZOS)
        img.paste(ov, box[:2], ov)
        label = m.get("label")
        if label and a > 0.8:
            d = ImageDraw.Draw(img)
            f = brand.font("black", 48)
            tw = d.textlength(label, font=f)
            ly = sy + r + 60 if sy + r + 140 < 1150 else sy - r - 60
            lx = min(max(sx, tw / 2 + 60), W - tw / 2 - 60)
            b = back_out(prog(lt, t0 + 0.4, 0.3))
            hw = (tw / 2 + 32) * b
            d.rounded_rectangle((lx - hw, ly - 40, lx + hw, ly + 40), 20, fill=YELLOW)
            if b > 0.7:
                d.text((lx, ly), label, font=f, fill=brand.INK, anchor="mm")

    # ---------- kiểm tra ----------
    def validate(self, visual):
        errs = []
        for k in visual:
            if k not in self.keys | self.common_keys:
                errs.append(f"khoá '{k}' không dùng được trong kiểu anhthat (dùng: {', '.join(sorted(self.keys))})")
        if visual.get("image") and not image_path(visual["image"]).exists():
            errs.append(f"không thấy ảnh '{visual['image']}' trong assets/anhthat")
        for m in _marks(visual):
            if not isinstance(m, dict) or "x" not in m or "y" not in m:
                errs.append("mark cần dạng {\"x\":0..1, \"y\":0..1, \"r\":0.1, \"label\":\"...\"}")
        return errs
