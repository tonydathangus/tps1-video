"""Thương hiệu TPS1: màu, phông, logo, các hàm vẽ chữ dùng chung."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
FONT_DIR = ROOT / "fonts"
ASSET_DIR = ROOT.parent / "assets"

# Màu thương hiệu
GREEN = (12, 176, 75)        # #0CB04B
ORANGE = (252, 115, 32)      # #FC7320
GREEN_DARK = (6, 92, 40)
CREAM = (255, 250, 240)
INK = (30, 36, 32)
WHITE = (255, 255, 255)
GREY = (120, 128, 122)

FONT_FILES = {
    "regular": "Inter-Regular.otf",
    "semibold": "Inter-SemiBold.otf",
    "bold": "Inter-Bold.otf",
    "extrabold": "Inter-ExtraBold.otf",
    "black": "InterDisplay-Black.otf",
}


@lru_cache(maxsize=256)
def font(weight: str = "bold", size: int = 48) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / FONT_FILES[weight]), size)


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def text_size(draw: ImageDraw.ImageDraw, text: str, f) -> tuple[int, int]:
    x0, y0, x1, y1 = draw.textbbox((0, 0), text, font=f)
    return x1 - x0, y1 - y0


def wrap(draw: ImageDraw.ImageDraw, text: str, f, max_w: int) -> list[str]:
    """Ngắt dòng theo từ cho vừa max_w pixel."""
    lines: list[str] = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split():
            trial = f"{cur} {word}".strip()
            if not cur or draw.textlength(trial, font=f) <= max_w:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
    return lines


def fit_font(draw, text: str, weight: str, max_w: int, max_h: int,
             start: int = 96, min_size: int = 24, spacing: float = 1.18):
    """Chọn cỡ chữ lớn nhất để khối chữ vừa khung. Trả (font, lines, line_h)."""
    size = start
    while size >= min_size:
        f = font(weight, size)
        lines = wrap(draw, text, f, max_w)
        lh = int(size * spacing)
        if len(lines) * lh <= max_h and all(draw.textlength(l, font=f) <= max_w for l in lines):
            return f, lines, lh
        size -= 2
    f = font(weight, min_size)
    return f, wrap(draw, text, f, max_w), int(min_size * spacing)


def draw_text_block(draw, xy, text, weight="bold", size=48, fill=INK, max_w=800,
                    align="center", spacing=1.18, stroke=0, stroke_fill=None, anchor_center=True):
    """Vẽ khối chữ nhiều dòng; xy là tâm trên (anchor_center) hoặc góc trái trên."""
    f = font(weight, size)
    lines = wrap(draw, text, f, max_w)
    lh = int(size * spacing)
    x, y = xy
    for i, line in enumerate(lines):
        w = draw.textlength(line, font=f)
        if align == "center":
            lx = x - w / 2 if anchor_center else x + (max_w - w) / 2
        elif align == "right":
            lx = x - w
        else:
            lx = x
        draw.text((lx, y + i * lh), line, font=f, fill=fill,
                  stroke_width=stroke, stroke_fill=stroke_fill)
    return len(lines) * lh


@lru_cache(maxsize=8)
def logo(height: int, on_dark: bool = False) -> Image.Image:
    """Logo TPS1. Ưu tiên file assets/logo.png (hoặc logo-dark.png cho nền tối);
    nếu chưa có thì vẽ logo chữ thay thế."""
    for name in (["logo-dark.png"] if on_dark else []) + ["logo.png"]:
        p = ASSET_DIR / name
        if p.exists():
            im = Image.open(p).convert("RGBA")
            w = int(im.width * height / im.height)
            return im.resize((w, height), Image.LANCZOS)
    return _wordmark(height, on_dark)


@lru_cache(maxsize=4)
def logo_card(height: int) -> Image.Image:
    """Logo trên thẻ trắng bo góc, dùng khi nền trùng màu với logo (màn kết nền xanh)."""
    lg = logo(height)
    pad = int(height * 0.14)
    size = (lg.width + pad * 2, lg.height + pad * 2)
    mask = Image.new("L", (size[0] * 4, size[1] * 4), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] * 4 - 1, size[1] * 4 - 1), pad * 4, fill=255)
    card = Image.new("RGBA", size, WHITE + (0,))
    card.putalpha(mask.resize(size, Image.LANCZOS))
    card.alpha_composite(lg, (pad, pad))
    return card


def has_logo() -> bool:
    return (ASSET_DIR / "logo.png").exists()


def _wordmark(height: int, on_dark: bool) -> Image.Image:
    """Logo chữ thay thế: 'TPS' + huy hiệu số 1 màu cam, dòng phụ 'THỰC PHẨM SỐ MỘT'."""
    s = 4  # vẽ to rồi thu nhỏ cho mịn
    h = height * s
    top_h = int(h * 0.72)
    f_big = font("black", int(top_h * 0.86))
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    w_tps = tmp.textlength("TPS", font=f_big)
    badge = int(top_h * 0.92)
    w_top = int(w_tps + badge + h * 0.06)
    sub = "THỰC PHẨM SỐ MỘT"
    f_sub = font("extrabold", int(h * 0.2))
    w_sub = tmp.textlength(sub, font=f_sub)
    f_sub = font("extrabold", max(8, int(h * 0.2 * w_top / w_sub)))
    w = w_top
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    txt = WHITE if on_dark else GREEN_DARK
    d.text((0, top_h * 0.5), "TPS", font=f_big, fill=txt, anchor="lm")
    bx = int(w_tps + h * 0.04)
    by = int((top_h - badge) / 2)
    d.ellipse((bx, by, bx + badge, by + badge), fill=ORANGE)
    d.text((bx + badge / 2, by + badge / 2), "1", font=f_big, fill=WHITE, anchor="mm")
    d.text((w / 2, top_h + (h - top_h) / 2), sub, font=f_sub, fill=(190, 240, 205) if on_dark else GREEN, anchor="mm")
    return im.resize((max(1, w // s), height), Image.LANCZOS)
