"""Kiểu Điện ảnh: phim tài liệu giả tưởng, tông đen–đỏ–cam, chia chương."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .. import brand
from ..anim import clamp, ease_in_out, ease_out, prog
from .base import Style

NGA = (244, 236, 228)
DO = (232, 52, 34)
CAM = (255, 140, 40)
XANH = (90, 170, 255)
XAM = (150, 132, 126)
MAU = {"nga": NGA, "do": DO, "cam": CAM, "xanh": XANH}
ANH_DIR = brand.ASSET_DIR / "dienanh"
FADE = 0.3

LOAI = {  # loại cảnh: khoá bắt buộc
    "anh": ["anh"], "ten_phim": ["title"], "chuong": ["so", "title"], "o_lenh": ["go"],
    "dem": ["den"], "cham": ["trai", "phai"], "cay": [], "the_nguon": ["ten"], "credits": ["title", "dong"],
}
KHOA = {"loai", "anh", "tag", "toi", "zoom", "hold", "title", "subtitle", "so", "nhan", "go", "truong", "tu", "den",
        "gap_doi", "dong_ho", "phu", "trai", "phai", "the_he", "ma", "ten", "tac_gia", "trich", "chu", "dong", "lop_chu"}


def tim_anh(ten: str, doc: bool) -> Path | None:
    """Tên trong assets/dienanh (ưu tiên bản _doc khi khung dọc) hoặc đường dẫn file."""
    stems = [f"{ten}_doc", ten] if doc else [ten]
    for s in stems:
        for ext in (".jpg", ".png", ".webp"):
            if (ANH_DIR / (s + ext)).exists():
                return ANH_DIR / (s + ext)
    return Path(ten) if Path(ten).is_file() else None


def so_vn(n: float) -> str:
    return f"{int(round(n)):,}".replace(",", ".")


class DienAnh(Style):
    name = "dienanh"
    label = "Điện ảnh"
    dark = True

    # ---------- nền ----------
    def background(self, ctx, t):
        if "da_bg" not in ctx.cache:
            L = ctx.layout
            yy, xx = np.mgrid[0:L.h, 0:L.w].astype(np.float32)
            r = np.hypot((xx - L.w / 2) / L.w, (yy - L.h * .45) / L.h)
            glow = np.clip(1 - r / .62, 0, 1)[..., None] ** 1.5
            arr = np.array([6, 3, 3], np.float32) + glow * np.array([62, 24, 14], np.float32)
            arr += np.random.default_rng(1).uniform(0, 1.6, (L.h, L.w, 1))  # chống sọc màu
            ctx.cache["da_bg"] = Image.fromarray(arr.astype(np.uint8))
            # lớp tối viền + chân khung để phụ đề luôn đọc được
            v = np.clip(1.12 - r * .95, 0, 1) * (1 - .72 * np.clip((yy / L.h - .62) / .38, 0, 1))
            ctx.cache["da_vig"] = Image.fromarray((np.repeat(v[..., None], 3, 2) * 255).astype(np.uint8))
        return ctx.cache["da_bg"]

    def _anh(self, ctx, ten, k, zoom="vao", mo=0):
        """Ảnh nền phủ kín khung, máy quay tiến/lùi chậm (k: 0..1)."""
        L = ctx.layout
        key = ("da_anh", ten, mo)
        if key not in ctx.cache:
            im = Image.open(tim_anh(ten, L.portrait)).convert("RGB")
            s = max(L.w / im.width, L.h / im.height) * 1.12
            im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
            ctx.cache[key] = im.filter(ImageFilter.GaussianBlur(mo)) if mo else im
        im = ctx.cache[key]
        z = 1 + .1 * (k if zoom == "vao" else 1 - k)
        w, h = L.w * 1.11 / z, L.h * 1.11 / z
        cx, cy = im.width / 2, im.height / 2
        return im.resize((L.w, L.h), Image.BILINEAR, box=(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2))

    def _bui(self, img, t):
        d = ImageDraw.Draw(img)
        rng = np.random.default_rng(11)
        w, h = img.size
        for k in range(34):
            a, b, c, e = rng.random(4)
            x = (a * w + t * 22 * (c - .3)) % w
            y = (b * h - t * (8 + 26 * e)) % h
            s = .35 + .65 * abs(math.sin(t * (.4 + c) + k))
            r = 1 + 1.6 * e
            d.ellipse((x - r, y - r, x + r, y + r), fill=tuple(int(v * s) for v in (190, 92, 60)))

    # ---------- chữ ----------
    @staticmethod
    def _chu(img, xy, text, f, mau, a=1.0, anchor="mm", gian=0, bong=True):
        """Chữ có độ mờ, giãn cách và bóng đổ. Trả bề rộng."""
        if a <= 0 or not text:
            return 0
        d0 = ImageDraw.Draw(img)
        w = d0.textlength(text, font=f) + gian * (len(text) - 1)
        x = xy[0] - {"l": 0, "m": w / 2, "r": w}[anchor[0]]
        pad = 16
        asc, desc = f.getmetrics()
        H = asc + desc + 2 * pad
        lay = Image.new("L", (int(w) + 2 * pad, H), 0)
        d = ImageDraw.Draw(lay)
        cx = pad
        if gian:
            for ch in text:
                d.text((cx, pad), ch, font=f, fill=255)
                cx += d.textlength(ch, font=f) + gian
        else:
            d.text((cx, pad), text, font=f, fill=255)
        y = xy[1] - {"m": (asc + desc) / 2, "t": 0, "s": asc}[anchor[1]]
        o = (int(x) - pad, int(y) - pad)
        if bong:
            sh = lay.filter(ImageFilter.GaussianBlur(5)).point(lambda v: min(255, int(v * 1.5 * a)))
            img.paste((0, 0, 0), (o[0], o[1] + 2), sh)
        img.paste(mau, o, lay.point(lambda v: int(v * a)) if a < 1 else lay)
        return w

    def _u(self, ctx):
        """Đơn vị cỡ chữ: khung dọc chữ to hơn vì xem trên điện thoại."""
        return 1.0 if not ctx.layout.portrait else 1.12

    def _vua(self, img, text, size, max_w):
        d = ImageDraw.Draw(img)
        while size > 40 and d.textlength(text, font=brand.font("anton", size)) > max_w:
            size -= 4
        return brand.font("anton", size)

    def _dong_tua(self, img, text, size, max_w, cy, mau, a):
        """Tựa Anton canh giữa, tự xuống dòng khi khung hẹp; trả y mép dưới."""
        d = ImageDraw.Draw(img)
        lines = brand.wrap(d, text, brand.font("anton", size), max_w)
        f = min((self._vua(img, s, size, max_w) for s in lines), key=lambda q: q.size)
        lh = f.size * 1.4
        y = cy - lh * (len(lines) - 1) / 2
        for s in lines:
            self._chu(img, (img.width / 2, y), s, f, mau, a, gian=2)
            y += lh
        return y - lh / 2 + f.size * .12

    def _glow(self, img, lay, mau, r=10, manh=1.5):
        g = lay.resize((lay.width // 4, lay.height // 4), Image.BOX).filter(ImageFilter.GaussianBlur(r / 4))
        g = g.resize(img.size, Image.BILINEAR)
        ch = [g.point(lambda v, c=c: min(255, int(v * manh * c / 255))) for c in mau]
        out = ImageChops.add(img, Image.merge("RGB", ch))
        out.paste(tuple(min(255, int(c * .6 + 110)) for c in mau), (0, 0), lay)
        img.paste(out)

    # ---------- cảnh ----------
    def draw(self, img, scene, lt, ctx):
        v = scene.visual
        loai = v.get("loai", "anh")
        L = ctx.layout
        if v.get("anh"):
            t0, t1 = self._chuoi(ctx, scene)
            k = clamp((scene.start + lt - t0) / max(t1 - t0, .1))
            mo = 0 if loai == "anh" else 9 if loai in ("chuong", "ten_phim") else 5
            im = self._anh(ctx, v["anh"], k, v.get("zoom", "vao"), mo)
            toi = v.get("toi", 1.0 if loai == "anh" else .3)
            im = ImageChops.multiply(im, ctx.cache["da_vig"])
            img.paste(im.point(lambda p: int(p * toi)) if toi < 1 else im)
        self._bui(img, scene.start + lt)
        getattr(self, "_c_" + loai)(img, v, lt, scene, ctx)
        if v.get("tag"):
            a = prog(lt, .25, .6) * (1 - prog(lt, 4.0, .6))
            x, y = self._le(ctx)
            if a > 0:
                d = ImageDraw.Draw(img)
                f = brand.font("bold", int(27 * self._u(ctx)))
                d.rectangle((x, y - 17, x + 5, y - 17 + 34 * ease_out(prog(lt, .1, .4))), fill=DO)
                self._chu(img, (x + 22, y), v["tag"].upper(), f, NGA, a, "lm", 2)

    def _le(self, ctx):
        return (92, 84) if not ctx.layout.portrait else (70, 190)

    def _chuoi(self, ctx, sc):
        """Các cảnh liền nhau dùng chung ảnh thì máy quay chạy liền một mạch."""
        S = ctx.script.scenes
        i = j = sc.index
        same = lambda a, b: (a.visual.get("anh"), a.visual.get("loai", "anh")) == (b.visual.get("anh"), b.visual.get("loai", "anh"))  # noqa: E731
        while i > 0 and same(S[i - 1], sc):
            i -= 1
        while j < len(S) - 1 and same(S[j + 1], sc):
            j += 1
        return S[i].start, S[j].start + S[j].dur

    def _c_anh(self, img, v, lt, sc, ctx):
        if v.get("lop_chu"):
            L, u = ctx.layout, self._u(ctx)
            a = prog(lt, .5, .4)
            f = brand.font("anton", int(84 * u))
            if L.portrait:
                self._chu(img, (L.w / 2, L.h * .24), v["lop_chu"].upper(), f, NGA, a)
            else:
                self._chu(img, (L.w - 110, 190), v["lop_chu"].upper(), f, NGA, a, "rm")

    def _gach(self, img, y, rong, lt, start):
        w = rong * ease_in_out(prog(lt, start, .7))
        if w > 2:
            ImageDraw.Draw(img).rectangle((img.width / 2 - w / 2, y, img.width / 2 + w / 2, y + 3), fill=DO)

    def _c_ten_phim(self, img, v, lt, sc, ctx):
        L, u = ctx.layout, self._u(ctx)
        size = int(190 * (1 + .012 * lt))
        y = self._dong_tua(img, v["title"].upper(), size, L.w * .86, L.h * .4, NGA, prog(lt, .2, .8))
        self._gach(img, y + 26, 580, lt, .7)
        self._chu(img, (L.w / 2, y + 74), v.get("subtitle", "").upper(), brand.font("semibold", int(30 * u)), CAM,
                  prog(lt, 1.1, .6), gian=5 if not L.portrait else 2)

    def _c_chuong(self, img, v, lt, sc, ctx):
        L, u = ctx.layout, self._u(ctx)
        cy = L.h * .47
        self._chu(img, (L.w / 2, cy - 112), f"CHƯƠNG {v['so']}", brand.font("semibold", int(29 * u)), DO,
                  prog(lt, .1, .4), gian=10)
        y = self._dong_tua(img, v["title"].upper(), 118, L.w * .84, cy, NGA, prog(lt, .25, .5))
        self._gach(img, y + 22, min(1000, L.w * .7), lt, .4)

    def _c_o_lenh(self, img, v, lt, sc, ctx):
        """Ô ghi chú gõ chữ: mục tiêu/câu nói làm mầm mống cho cả chuyện."""
        L = ctx.layout
        w = min(1400, L.w - 100)
        h = 520 if not L.portrait else 640
        x, y = (L.w - w) / 2, (L.h * .42 - h / 2)
        box = Image.new("RGB", img.size, (30, 22, 24))
        m = Image.new("L", img.size, 0)
        ImageDraw.Draw(m).rectangle((x, y, x + w, y + h), fill=int(215 * prog(lt, 0, .35)))
        img.paste(box, (0, 0), m)
        d = ImageDraw.Draw(img)
        d.rectangle((x, y, x + w, y + h), outline=(92, 60, 58), width=2)
        d.rectangle((x, y, x + w, y + 46), fill=(52, 34, 38))
        for k, c in enumerate((DO, XAM, XAM)):
            d.ellipse((x + 24 + k * 28, y + 16, x + 38 + k * 28, y + 30), fill=c)
        self._chu(img, (L.w / 2, y + 23), v.get("title", ""), brand.font("semibold", 21), XAM, bong=False)
        self._chu(img, (x + 56, y + 108), v.get("nhan", ""), brand.font("regular", 33), XAM, anchor="lm", bong=False)
        go = v["go"]
        toc = max(8, len(go) / max(sc.audio_dur * .7, .8))
        n = int(clamp((lt - .5) * toc, 0, len(go)))
        f = self._co(img, go, "bold", 58, w - 200)
        self._chu(img, (x + 56, y + 190), "›", brand.font("bold", 60), CAM, anchor="lm")
        tw = self._chu(img, (x + 104, y + 190), go[:n], f, NGA, anchor="lm") if n else 0
        if n < len(go) or int(lt * 2) % 2 == 0:
            d.rectangle((x + 112 + tw, y + 160, x + 138 + tw, y + 222), fill=CAM)
        for k, s in enumerate(v.get("truong", [])):
            a = prog(lt, 1.0 + .9 * k, .5)
            yy = y + 300 + k * 78
            fw = self._chu(img, (x + 56, yy), s, brand.font("semibold", 38), NGA, a, "lm")
            if a > 0:
                d.line((x + 76 + fw, yy + 20, x + 76 + fw + (w - fw - 150) * .6 * a, yy + 20), fill=CAM, width=3)

    def _co(self, img, text, weight, size, max_w):
        d = ImageDraw.Draw(img)
        while size > 24 and d.textlength(text, font=brand.font(weight, size)) > max_w:
            size -= 2
        return brand.font(weight, size)

    def _c_dem(self, img, v, lt, sc, ctx):
        """Số đếm lớn trên nền chấm sáng dần. gap_doi: nhân đôi từng nhịp; dong_ho: [phút đầu, phút cuối]."""
        L, u = ctx.layout, self._u(ctx)
        tu, den = v.get("tu", 1), v["den"]
        p = prog(lt, .4, max(1.5, sc.dur * .72))
        if v.get("gap_doi") and tu > 0:
            nhip = max(1, round(math.log2(den / tu)))
            so = min(den, tu * 2 ** int(p * nhip + 1e-6))
        else:
            so = tu + (den - tu) * ease_in_out(p)
        cot = 48 if not L.portrait else 27
        b = L.w / cot
        hang = int(L.h / b) + 1
        key = "da_dem"
        if key not in ctx.cache:
            ctx.cache[key] = np.random.default_rng(3).random((hang, cot))
        r0 = ctx.cache[key]
        cy = L.h * .4
        lay = Image.new("L", img.size, 0)
        d = ImageDraw.Draw(lay)
        for i in range(hang):
            for j in range(cot):
                x, y = (j + .5) * b, (i + .5) * b
                if y > L.h * .78 or (abs(x - L.w / 2) < L.w * .36 and abs(y - cy) < 150):
                    continue
                if r0[i, j] < p ** 1.6:
                    s = .35 + .65 * abs(math.sin(lt * 1.3 + r0[i, j] * 40))
                    r = b * .11
                    d.ellipse((x - r, y - r, x + r, y + r), fill=int(200 * s))
        self._glow(img, lay, (220, 70, 36), 14, 1.3)
        self._chu(img, (L.w / 2, cy - 120), v.get("nhan", "").upper(), brand.font("semibold", int(27 * u)), XAM,
                  prog(lt, .1, .4), gian=4)
        chu = so_vn(so)
        f = self._vua(img, so_vn(den), int(170 * u), L.w * .8)
        gl = Image.new("L", img.size, 0)
        ImageDraw.Draw(gl).text((L.w / 2, cy), chu, font=f, fill=150, anchor="mm")
        self._glow(img, gl, (150, 80, 60), 30, .9)
        self._chu(img, (L.w / 2, cy), chu, f, NGA, prog(lt, .1, .3))
        if v.get("dong_ho"):
            a, z = v["dong_ho"]
            m = int(a + (z - a) * p) % 1440
            self._chu(img, (L.w / 2, cy + 122), f"{m // 60:02d}:{m % 60:02d}", brand.font("anton", int(50 * u)), DO)
        self._chu(img, (L.w / 2, cy + 196), v.get("phu", ""), brand.font("semibold", int(30 * u)), CAM,
                  prog(lt, 1.2, .5))

    def _c_cham(self, img, v, lt, sc, ctx):
        """Lưới chấm hai phe lấn nhau. trai/phai = {nhan, tu, den, mau} (phần trăm)."""
        L, u = ctx.layout, self._u(ctx)
        T, P = v["trai"], v["phai"]
        p = ease_in_out(prog(lt, .6, max(1.5, sc.dur * .7)))
        ph = P.get("tu", 0) + (P["den"] - P.get("tu", 0)) * p
        cot, hang = (40, 14) if not L.portrait else (20, 28)
        x0, x1 = L.w * .12, L.w * .88
        b = (x1 - x0) / cot
        y0 = L.h * .22
        ci, cj = hang * .55, cot * .42
        ds = sorted((math.hypot(i - ci, j - cj) + 3.5 * ((i * 7919 + j * 104729) % 97) / 97, i, j)
                    for i in range(hang) for j in range(cot))
        n = ph / 100 * len(ds)
        lays = {}
        for k, (_, i, j) in enumerate(ds):
            m = MAU[P.get("mau", "do")] if k < n else MAU[T.get("mau", "nga")]
            lay = lays.setdefault(m, Image.new("L", img.size, 0))
            r = b * .3 * ease_out(prog(lt, .02 * j, .3)) * (1.35 if 0 <= n - k < 6 else 1)
            x, y = x0 + (j + .5) * b, y0 + (i + .5) * b
            ImageDraw.Draw(lay).ellipse((x - r, y - r, x + r, y + r), fill=225)
        for m, lay in lays.items():
            self._glow(img, lay, m, 12, .7)
        for S, x, an, val in ((T, x0, "lm", 100 - ph), (P, x1, "rm", ph)):
            mau = MAU[S.get("mau", "nga" if S is T else "do")]
            self._chu(img, (x, y0 - 112), S["nhan"].upper(), brand.font("semibold", int(25 * u)), XAM, anchor=an, gian=2)
            self._chu(img, (x, y0 - 50), f"{val:.0f}%", brand.font("anton", int(66 * u)), mau, anchor=an)

    def _c_cay(self, img, v, lt, sc, ctx):
        """Cây nhân đôi mọc dần: 1 → 2 → 4 …"""
        L, u = ctx.layout, self._u(ctx)
        g = v.get("the_he", 6)
        p = prog(lt, .3, max(1.5, sc.dur * .75)) * g
        x0, x1 = L.w * (.28 if not L.portrait else .06), L.w * (.95 if not L.portrait else .94)
        yb, yt = L.h * (.74 if not L.portrait else .66), L.h * (.14 if not L.portrait else .34)
        rng = np.random.default_rng(2)
        jit = rng.uniform(-.28, .28, (g + 1, 2 ** g))
        rong = lambda k: (x1 - x0) * (.12 + .88 * k / g)  # noqa: E731
        pos = lambda k, i: ((x0 + x1) / 2 + ((i + .5 + jit[k, i] * (k > 0)) / 2 ** k - .5) * rong(k),  # noqa: E731
                            yb - (yb - yt) * k / g)
        lay = Image.new("L", img.size, 0)
        d = ImageDraw.Draw(lay)
        for k in range(int(p) + 1):
            for i in range(2 ** k):
                if k > g:
                    break
                x, y = pos(k, i)
                r = 7 if k < p else 0
                d.ellipse((x - r, y - r, x + r, y + r), fill=255)
                q = ease_out(clamp(p - k))
                if k < g and q > 0:
                    for c in (2 * i, 2 * i + 1):
                        xx, yy = pos(k + 1, c)
                        d.line((x, y, x + (xx - x) * q, y + (yy - y) * q), fill=210, width=4)
        self._glow(img, lay, CAM, 14, 1.4)
        lx, ly = self._le(ctx)
        ly += 0 if not v.get("tag") else 70
        self._chu(img, (lx, ly + 10), v.get("nhan", "THẾ HỆ").upper(), brand.font("semibold", int(25 * u)), XAM,
                  anchor="lm", gian=2)
        self._chu(img, (lx, ly + 80), so_vn(2 ** min(g, int(p))), brand.font("anton", int(96 * u)), NGA, anchor="lm")
        self._chu(img, (lx, ly + 152), v.get("phu", ""), brand.font("semibold", int(28 * u)), CAM, anchor="lm")

    def _c_the_nguon(self, img, v, lt, sc, ctx):
        """Thẻ giấy dẫn nguồn thật, kèm vài chữ lớn hiện dần (chu: [{text, mau}])."""
        L, u = ctx.layout, self._u(ctx)
        doc = L.portrait
        w, h = (800, 600) if not doc else (880, 620)
        a = ease_out(prog(lt, .1, .6))
        x = (150 if not doc else (L.w - w) / 2) - 50 * (1 - a)
        y = L.h * (.15 if not doc else .14)
        the = Image.new("RGB", (w, h), (232, 226, 212))
        d = ImageDraw.Draw(the)
        d.rectangle((0, 0, 10, h), fill=DO)
        d.text((58, 48), v.get("ma", ""), font=brand.font("regular", 27), fill=(110, 104, 96))
        f, lines, lh = brand.fit_font(d, v["ten"], "bold", w - 120, 250, start=70, min_size=34)
        for i, s in enumerate(lines):
            d.text((58, 108 + i * lh), s, font=f, fill=(34, 28, 26))
        yy = 108 + len(lines) * lh + 26
        d.text((58, yy), v.get("tac_gia", ""), font=brand.font("semibold", 31), fill=(178, 44, 30))
        brand.draw_text_block(d, (58, yy + 66), v.get("trich", ""), "regular", 31, (74, 66, 62), w - 120,
                              align="left", anchor_center=False)
        img.paste(the, (int(x), int(y)), Image.new("L", (w, h), int(255 * a)))
        chu = v.get("chu", [])
        buoc = max(.6, (sc.dur - 2.5) / max(1, len(chu)))
        for k, c in enumerate(chu):
            s = brand.font("anton", int(86 * u))
            q = prog(lt, 1.2 + buoc * k, .4)
            pos = (1050, y + 90 + k * 160) if not doc else (x + 10, y + h + 110 + k * 140)
            self._chu(img, pos, c["text"].upper(), s, MAU[c.get("mau", "nga")], q, "lm")

    def _c_credits(self, img, v, lt, sc, ctx):
        L, u = ctx.layout, self._u(ctx)
        y = L.h * (.17 if not L.portrait else .22)
        self._chu(img, (L.w / 2, y), v["title"].upper(), self._vua(img, v["title"].upper(), 120, L.w * .85), NGA,
                  prog(lt, .1, .5))
        y += 130
        d = ImageDraw.Draw(img)
        for k, s in enumerate(v["dong"]):
            nhan = s.startswith("#")
            f = brand.font("bold" if nhan else "regular", int(30 * u))
            for line in brand.wrap(d, s.lstrip("# "), f, int(L.w * .86)):
                self._chu(img, (L.w / 2, y), line, f, CAM if nhan else (206, 196, 190), prog(lt, .4 + .12 * k, .5))
                y += 47 * u
            y += 12

    # ---------- lớp cuối ----------
    def finish(self, img, ctx, sc, t, end_t):
        L = ctx.layout
        S = ctx.script.scenes
        if sc is not None:
            lt = t - sc.start
            lien = lambda o: (o.visual.get("anh") and o.visual.get("loai", "anh") == "anh" == sc.visual.get("loai", "anh")  # noqa: E731
                              and o.visual["anh"] == sc.visual.get("anh"))
            k = 1.0
            if not (sc.index > 0 and lien(S[sc.index - 1])):
                k = min(k, prog(lt, 0, FADE + .1))
            if not (sc.index < len(S) - 1 and lien(S[sc.index + 1])):
                k = min(k, 1 - prog(lt, sc.dur - FADE, FADE))
            if k < 1:
                img = img.point(lambda p: int(p * k))
            if sc.source and sc.source in ctx.script.sources and sc.visual.get("loai") != "the_nguon":
                self._chu(img, (L.w / 2, L.h - (44 if not L.portrait else 250)),
                          "Nguồn: " + ctx.script.sources[sc.source]["name"], brand.font("regular", 23), XAM)
        else:
            img = Image.new("RGB", img.size, (5, 3, 3))
        self._phu_de(img, ctx, t)
        if t >= end_t:
            self._ket(img, ctx, t - end_t)
        elif sc is not None and sc.visual.get("loai") not in ("ten_phim", "credits"):
            lg = brand.logo(46 if not L.portrait else 58, on_dark=True)
            x = L.w - lg.width - 60
            img.paste(lg, (x, 58 if not L.portrait else 160), lg.getchannel("A").point(lambda v: int(v * .75)))
        return img

    def _phu_de(self, img, ctx, t):
        cue = next((c for s in ctx.script.scenes for c in s.cues if c.start <= t < c.end + .08), None)
        if cue is None:
            return
        L = ctx.layout
        txt = cue.text.replace("**", "")
        mau = CAM if txt[:1] in "“\"" else NGA
        f = brand.font("semibold", 42 if not L.portrait else 50)
        d = ImageDraw.Draw(img)
        mw = L.w * (.58 if not L.portrait else .84)
        lines = brand.wrap(d, txt, f, mw)
        if len(lines) > 1:  # chia đều hai dòng, tránh chữ mồ côi
            tot = d.textlength(txt, font=f)
            lines = brand.wrap(d, txt, f, int(min(mw, tot / len(lines) * 1.13)))
        lh = f.size * 1.36
        y = L.h * (.885 if not L.portrait else .78) - lh * (len(lines) - 1)
        a = min(prog(t, cue.start, .15), 1 - prog(t, cue.end - .05, .13))
        for s in lines:
            self._chu(img, (L.w / 2, y), s, f, mau, a)
            y += lh

    def _ket(self, img, ctx, lt):
        L = ctx.layout
        a = prog(lt, .1, .5)
        lg = brand.logo(150, on_dark=True)
        img.paste(lg, ((L.w - lg.width) // 2, int(L.h * .36)), lg.getchannel("A").point(lambda v: int(v * a)))
        d = ImageDraw.Draw(img)
        f = brand.font("semibold", 42)
        for i, s in enumerate(brand.wrap(d, ctx.script.outro.get("cta", ""), f, int(L.w * .8))):
            self._chu(img, (L.w / 2, L.h * .36 + 230 + i * 58), s, f, NGA, prog(lt, .4, .5))

    # ---------- soát ----------
    def catalog(self):
        anh = sorted(p.stem for p in ANH_DIR.glob("*.*")) if ANH_DIR.exists() else []
        return {"loai": list(LOAI), "anh (assets/dienanh)": anh, "mau": list(MAU)}

    def validate(self, v):
        loai = v.get("loai", "anh")
        if loai not in LOAI:
            return [f"loại cảnh '{loai}' không có"]
        e = [f"cảnh '{loai}' thiếu khoá '{k}'" for k in LOAI[loai] if k not in v]
        e += [f"khoá '{k}' không dùng cho kiểu Điện ảnh" for k in v if k not in KHOA]
        if v.get("anh") and tim_anh(v["anh"], False) is None:
            e.append(f"chưa có ảnh '{v['anh']}' trong assets/dienanh")
        if loai == "cay" and v.get("the_he", 6) > 8:
            e.append("cây nhân đôi tối đa 8 thế hệ")
        return e
