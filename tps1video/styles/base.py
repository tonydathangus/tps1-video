"""Lớp nền cho các kiểu video."""
from __future__ import annotations

from PIL import Image, ImageDraw

from .. import brand
from ..anim import ease_out, prog


class Style:
    name = "base"
    label = ""
    dark = False
    # các khoá visual chung cho mọi kiểu
    common_keys = {"title", "subtitle", "hold", "title_card"}

    # ---- màu ----
    def caption_colors(self):
        """(màu chữ, màu nhấn, màu viền hoặc None)"""
        return brand.INK, brand.ORANGE, None

    def track_color(self):
        return (225, 228, 222)

    def muted_color(self):
        return brand.GREY

    # ---- vòng đời ----
    def prepare(self, ctx) -> None:
        pass

    def background(self, ctx, t: float) -> Image.Image:
        key = ("bg", self.name)
        if key not in ctx.cache:
            ctx.cache[key] = Image.new("RGB", (ctx.layout.w, ctx.layout.h), brand.CREAM)
        return ctx.cache[key]

    def draw(self, img: Image.Image, scene, lt: float, ctx) -> None:
        v = scene.visual
        if v.get("title_card"):
            self.draw_title_card(img, scene, lt, ctx)
            return
        top = self.draw_title(img, v.get("title"), lt, ctx)
        x0, y0, x1, y1 = ctx.layout.visual
        self.draw_body(img, scene, lt, ctx, (x0, top, x1, y1))

    def draw_body(self, img, scene, lt, ctx, box) -> None:
        raise NotImplementedError

    # ---- phần tử chung ----
    def title_colors(self):
        return brand.GREEN_DARK, brand.ORANGE

    def draw_title(self, img, title, lt, ctx) -> int:
        """Vẽ tiêu đề cảnh ở đầu vùng hình; trả về toạ độ y còn lại cho phần thân."""
        x0, y0, x1, y1 = ctx.layout.visual
        if not title:
            return y0
        d = ImageDraw.Draw(img)
        L = ctx.layout
        max_h = 220 if L.portrait else 130
        f, lines, lh = brand.fit_font(d, title, "black", x1 - x0 - 60, max_h,
                                      start=84 if L.portrait else 64, min_size=34)
        a = ease_out(prog(lt, 0.0, 0.35))
        col, _ = self.title_colors()
        y = y0 + 10 - (1 - a) * 30
        for i, line in enumerate(lines):
            w = d.textlength(line, font=f)
            d.text(((x0 + x1) / 2 - w / 2, y + i * lh), line, font=f, fill=col)
        bar_y = y + len(lines) * lh + 14
        bw = (x1 - x0) * 0.18 * a
        cx = (x0 + x1) / 2
        d.rounded_rectangle((cx - bw / 2, bar_y, cx + bw / 2, bar_y + 10), 5, fill=brand.ORANGE)
        return int(y0 + 10 + len(lines) * lh + 50)

    def draw_title_card(self, img, scene, lt, ctx) -> None:
        v = scene.visual
        d = ImageDraw.Draw(img)
        x0, y0, x1, y1 = ctx.layout.visual
        L = ctx.layout
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        kicker = v.get("kicker", "HOÁ RA")
        a = ease_out(prog(lt, 0.0, 0.4))
        col, acc = self.title_colors()
        fk = brand.font("black", 64 if L.portrait else 52)
        kw = d.textlength(kicker, font=fk)
        pad = 26
        ky = cy - (260 if L.portrait else 170)
        d.rounded_rectangle((cx - kw / 2 - pad, ky - 14, cx - kw / 2 - pad + (kw + 2 * pad) * a, ky + fk.size + 22),
                            18, fill=acc)
        if a > 0.6:
            d.text((cx - kw / 2, ky), kicker, font=fk, fill=brand.WHITE)
        title = v.get("title", "")
        f, lines, lh = brand.fit_font(d, title, "black", x1 - x0 - 80, 420 if L.portrait else 260,
                                      start=104 if L.portrait else 86, min_size=40)
        b = ease_out(prog(lt, 0.25, 0.45))
        ty = ky + fk.size + 70 + (1 - b) * 40
        for i, line in enumerate(lines):
            w = d.textlength(line, font=f)
            if b > 0:
                d.text((cx - w / 2, ty + i * lh), line, font=f, fill=col)
        sub = v.get("subtitle")
        if sub and b > 0.5:
            brand.draw_text_block(d, (cx, ty + len(lines) * lh + 30), sub, "semibold",
                                  44 if L.portrait else 38, self.muted_color(), x1 - x0 - 120)

    # ---- kiểm tra ----
    def catalog(self) -> dict[str, list[str]]:
        """Danh mục tên dùng được trong visual (để soát kịch bản)."""
        return {}

    def validate(self, visual: dict) -> list[str]:
        return []
