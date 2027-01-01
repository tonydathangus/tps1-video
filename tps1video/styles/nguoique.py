"""Kiểu Người que: nhân vật hoạt hình 2D, đồ vật, bóng thoại, bảng."""
from __future__ import annotations

import math

from PIL import Image, ImageDraw

from .. import brand
from ..aa import AALayer
from ..anim import back_out, ease_in_out, ease_out, lerp, pop, prog
from ..props import PROPS, draw_prop
from .base import Style

# Góc tuyệt đối (độ): 0 = chĩa xuống, 90 = sang phải màn hình, 180 = lên, -90 = sang trái.
# l* = tay/chân bên trái màn hình, r* = bên phải. *1 = đoạn trên, *2 = đoạn dưới.
BASE = dict(la1=-14, la2=-8, ra1=14, ra2=8, ll1=-9, ll2=-4, rl1=9, rl2=4, lean=0, head=0, dy=0)

POSES: dict[str, dict] = {
    "dung": {},
    "vay_tay": dict(ra1=130, ra2=165),
    "chi": dict(ra1=92, ra2=92, head=6),
    "chi_len": dict(ra1=128, ra2=168),
    "chi_trai": dict(la1=-92, la2=-92, head=-6),
    "suy_nghi": dict(ra1=28, ra2=-158, la1=-8, la2=70, head=8),
    "nhun_vai": dict(la1=-58, la2=-150, ra1=58, ra2=150, head=-6),
    "an_mung": dict(la1=-148, la2=-168, ra1=148, ra2=168),
    "di_bo": {},
    "chay": dict(lean=8),
    "ngoi": dict(ll1=-82, ll2=-4, rl1=-74, rl2=6, dy=0.2),
    "cam_do": dict(la1=-12, la2=72, ra1=12, ra2=-72),
    "khoanh_tay": dict(la1=-18, la2=84, ra1=18, ra2=-84),
    "chong_hong": dict(la1=-48, la2=36, ra1=48, ra2=-36),
    "ngac_nhien": dict(la1=-30, la2=158, ra1=30, ra2=-158, head=0),
    "chao": dict(lean=22, la1=-5, la2=-5, ra1=5, ra2=5),
    "gio_tay": dict(ra1=140, ra2=172, head=-4),
    "met_moi": dict(lean=-4, head=18, la1=-6, la2=-2, ra1=6, ra2=2, dy=0.03),
    "an": dict(ra1=18, ra2=-168, la1=-10, la2=72),
}
FACES = ("binh_thuong", "vui", "cuoi_lon", "buon", "ngac_nhien", "suy_nghi", "lo_lang", "tuc_gian")

SHIRTS = {"xanh": brand.GREEN, "cam": brand.ORANGE, "trang": brand.WHITE, "": None}


def _pose(name: str, lt: float) -> dict:
    p = dict(BASE)
    p.update(POSES.get(name, {}))
    # chuyển động lặp
    if name == "vay_tay":
        p["ra2"] = 165 + 22 * math.sin(lt * 9)
    elif name == "di_bo":
        k = math.sin(lt * 6)
        p.update(ll1=-22 * k, ll2=-22 * k - 6, rl1=22 * k, rl2=22 * k + 6, la1=18 * k, la2=18 * k + 10,
                 ra1=-18 * k, ra2=-18 * k - 10)
    elif name == "chay":
        k = math.sin(lt * 10)
        p.update(ll1=-38 * k, ll2=-38 * k - 30, rl1=38 * k, rl2=38 * k - 30, la1=40 * k, la2=40 * k + 70,
                 ra1=-40 * k, ra2=-40 * k - 70)
    elif name == "an_mung":
        p["dy"] = -0.06 * abs(math.sin(lt * 7))
        p["la2"] = -168 + 10 * math.sin(lt * 14)
        p["ra2"] = 168 - 10 * math.sin(lt * 14)
    elif name == "nhun_vai":
        p["dy"] = -0.015 * abs(math.sin(lt * 5))
    elif name == "an":
        p["ra2"] = -168 + 18 * (0.5 + 0.5 * math.sin(lt * 5))
    elif name == "suy_nghi":
        p["head"] = 8 + 3 * math.sin(lt * 2)
    return p


def _mix(a: dict, b: dict, x: float) -> dict:
    return {k: lerp(a[k], b[k], x) for k in b}


def _dir(ang: float) -> tuple[float, float]:
    r = math.radians(ang)
    return math.sin(r), math.cos(r)


class NguoiQue(Style):
    name = "nguoique"
    label = "Người que"

    def background(self, ctx, t):
        key = ("bg", self.name)
        if key not in ctx.cache:
            L = ctx.layout
            im = Image.new("RGB", (L.w, L.h), (253, 249, 240))
            d = ImageDraw.Draw(im)
            step = 54
            for x in range(0, L.w, step):
                d.line([(x, 0), (x, L.h)], fill=(243, 236, 222), width=2)
            for y in range(0, L.h, step):
                d.line([(0, y), (L.w, y)], fill=(243, 236, 222), width=2)
            ctx.cache[key] = im
        return ctx.cache[key]

    # ---------- thân cảnh ----------
    def draw_body(self, img, scene, lt, ctx, box):
        v = scene.visual
        x0, y0, x1, y1 = box
        bw, bh = x1 - x0, y1 - y0
        a = AALayer(box, 2)
        ground = y1 - bh * 0.06
        S = min(bh * 0.8, bw * (0.78 if ctx.layout.portrait else 0.46), 860)
        props = v.get("props", []) or []
        board = v.get("board")
        c2 = v.get("char2")
        has_side = bool(props or board)
        if c2:
            xs = [x0 + bw * 0.28, x0 + bw * 0.72]
        else:
            xs = [x0 + bw * (0.3 if has_side else 0.5)]
            if board and ctx.layout.portrait and v.get("pose") != "chi_trai":
                xs = [x0 + bw * 0.24]  # lùi ra để tay không đè lên chữ trên bảng
        a.line([(x0 + bw * .04, ground), (x1 - bw * .04, ground)], (214, 204, 184), 5)

        # bảng
        if board:
            bx = (x0 + bw * 0.52, y0 + bh * 0.08, x1 - bw * 0.02, y0 + bh * (0.5 if props else 0.6)) if not c2 else \
                (x0 + bw * 0.18, y0 + bh * 0.02, x1 - bw * 0.18, y0 + bh * 0.3)
            self._board(a, bx, board, lt, ground)

        # nhân vật
        prev = scene.index > 0 and ctx.script.scenes[scene.index - 1].visual or {}
        chars = [(v, prev)] + ([(c2, prev.get("char2") or {})] if c2 else [])
        hand_pts = []
        for i, (cv, pv) in enumerate(chars):
            pose = cv.get("pose", "dung")
            p_to = _pose(pose, lt)
            p_from = _pose(pv.get("pose", "dung") if pv else "dung", 0)
            k = ease_in_out(prog(lt, 0, 0.45))
            p = _mix(p_from, p_to, k)
            face = cv.get("face", "vui" if i == 0 else "binh_thuong")
            facing = 1 if (i == 0 and c2) else (-1 if c2 else 0)
            shirt = SHIRTS.get(cv.get("shirt", "xanh" if i == 0 else "cam"), brand.GREEN)
            hx, hy, hand = self._figure(a, xs[i], ground, S * (1 if i == 0 else 0.94), p, face, lt + i * 1.3,
                                        facing, shirt, cv.get("hat"))
            hand_pts.append((hx, hy, hand))
            if cv.get("bubble"):
                self._bubble(a, cv["bubble"], hx, hy, S, lt, box, right=(i == 0 and not (c2 and False)) and xs[i] < (x0 + x1) / 2)

        # đồ vật
        if props:
            pose0 = v.get("pose", "dung")
            n = len(props)
            if pose0 == "cam_do" and n >= 1 and not c2:
                hx, hy, hand = hand_pts[0]
                s0 = S * 0.36 * pop(lt, 0.35)
                if s0 > 1:
                    draw_prop(a, props[0], hand[0], hand[1] - s0 * 0.25, s0)
                props = props[1:]
                n = len(props)
            if n:
                area = (x0 + bw * (0.56 if not c2 else 0.36), y0 + bh * (0.66 if board else 0.18),
                        x1 - bw * 0.03, ground - 10)
                ax0, ay0, ax1, ay1 = area
                cols = 1 if (n <= 2 and ctx.layout.portrait) else min(n, 2 if (ax1 - ax0) < 600 else 3)
                rows = -(-n // cols)
                cw, ch = (ax1 - ax0) / cols, (ay1 - ay0) / rows
                ps = min(cw, ch) * 0.82
                for k, name in enumerate(props):
                    r, c = divmod(k, cols)
                    sc = pop(lt, 0.3 + 0.22 * k)
                    if sc <= 0.01:
                        continue
                    cx = ax0 + cw * (c + 0.5)
                    cy = ay0 + ch * (r + 0.5) + math.sin(lt * 2.4 + k) * 6
                    draw_prop(a, name, cx, cy, ps * sc)
        a.composite(img)

    # ---------- người que ----------
    def _figure(self, a: AALayer, cx, ground, S, p, face, lt, facing, shirt, hat):
        lw = S * 0.032
        ink = brand.INK
        thigh, shin = S * 0.2, S * 0.19
        torso = S * 0.3
        upper, fore = S * 0.16, S * 0.15
        head_r = S * 0.115
        breathe = math.sin(lt * 2.2) * S * 0.006
        hip = (cx, ground - thigh - shin + p["dy"] * S + breathe * 0.3)
        lean = p["lean"]
        nx, ny = math.sin(math.radians(lean)), -math.cos(math.radians(lean))
        neck = (hip[0] + nx * torso, hip[1] + ny * torso + breathe)
        shoulder = (hip[0] + nx * torso * 0.84, hip[1] + ny * torso * 0.84 + breathe)

        def limb(root, a1, a2, l1, l2):
            d1 = _dir(a1)
            j = (root[0] + d1[0] * l1, root[1] + d1[1] * l1)
            d2 = _dir(a2)
            e = (j[0] + d2[0] * l2, j[1] + d2[1] * l2)
            return j, e

        # ghế khi ngồi
        if p["dy"] > 0.1:
            a.rect((hip[0] - S * 0.2, hip[1] + S * 0.02, hip[0] + S * 0.08, hip[1] + S * 0.06), fill=(190, 140, 90),
                   outline=ink, width=lw * .6, radius=S * .01)
            a.line([(hip[0] - S * 0.17, hip[1] + S * 0.06), (hip[0] - S * 0.17, ground)], ink, lw * .7)
            a.line([(hip[0] + S * 0.05, hip[1] + S * 0.06), (hip[0] + S * 0.05, ground)], ink, lw * .7)

        legs = []
        for k1, k2 in (("ll1", "ll2"), ("rl1", "rl2")):
            j, e = limb(hip, p[k1], p[k2], thigh, shin)
            a.line([hip, j, e], ink, lw)
            legs.append(e)
        # áo
        if shirt:
            sh_w = S * 0.085
            a.line([(hip[0], hip[1] - S * 0.01), shoulder], shirt, sh_w * 2)
        a.line([hip, neck], ink, lw)
        hands = []
        for k1, k2 in (("la1", "la2"), ("ra1", "ra2")):
            j, e = limb(shoulder, p[k1], p[k2], upper, fore)
            a.line([shoulder, j, e], ink, lw)
            a.circle(e[0], e[1], lw * 0.9, fill=ink)
            hands.append(e)
        for e in legs:
            a.line([(e[0] - S * 0.02, e[1]), (e[0] + S * 0.035, e[1])], ink, lw * 1.2)
        # đầu
        ha = p["head"] + lean * 0.5
        hx = neck[0] + math.sin(math.radians(ha)) * head_r * 1.05
        hy = neck[1] - math.cos(math.radians(ha)) * head_r * 1.05
        a.circle(hx, hy, head_r, fill=brand.WHITE, outline=ink, width=lw)
        if hat == "dau_bep":
            a.ellipse((hx - head_r * 1.0, hy - head_r * 2.15, hx + head_r * 1.0, hy - head_r * 1.0), fill=brand.WHITE,
                      outline=ink, width=lw * .7)
            a.rect((hx - head_r * .72, hy - head_r * 1.45, hx + head_r * .72, hy - head_r * .78), fill=brand.WHITE,
                   outline=ink, width=lw * .7, radius=head_r * .08)
            a.rect((hx - head_r * .7, hy - head_r * 1.43, hx + head_r * .7, hy - head_r * 1.2), fill=brand.WHITE)
        elif hat == "non":
            a.polygon([(hx - head_r * 1.5, hy - head_r * .55), (hx + head_r * 1.5, hy - head_r * .55), (hx, hy - head_r * 1.7)],
                      fill=(235, 205, 140), outline=ink, width=lw * .7)
        self._face(a, hx + facing * head_r * 0.18, hy, head_r, face, lt, ha)
        hand = hands[1] if p.get("ra1", 0) > 40 or True else hands[0]
        # điểm giữa hai bàn tay (để cầm đồ)
        mid = ((hands[0][0] + hands[1][0]) / 2, (hands[0][1] + hands[1][1]) / 2)
        return hx, hy, mid

    def _face(self, a: AALayer, x, y, r, face, lt, tilt):
        ink = brand.INK
        lw = r * 0.12
        blink = (lt % 3.4) < 0.12
        ex, ey = r * 0.36, -r * 0.08
        # má hồng
        if face in ("vui", "cuoi_lon"):
            for sx in (-1, 1):
                a.ellipse((x + sx * r * .55 - r * .17, y + r * .18, x + sx * r * .55 + r * .17, y + r * .36),
                          fill=(255, 190, 160))
        for sx in (-1, 1):
            cx, cy = x + sx * ex, y + ey
            if face == "cuoi_lon":
                a.arc((cx - r * .16, cy - r * .1, cx + r * .16, cy + r * .2), 200, 340, ink, lw)
            elif face == "ngac_nhien":
                a.circle(cx, cy, r * .13, fill=brand.WHITE, outline=ink, width=lw * .8)
                a.circle(cx, cy, r * .06, fill=ink)
            elif blink:
                a.line([(cx - r * .1, cy), (cx + r * .1, cy)], ink, lw * .8)
            else:
                a.circle(cx, cy, r * .085, fill=ink)
            # lông mày
            if face == "tuc_gian":
                a.line([(cx - sx * r * .16, cy - r * .3), (cx + sx * r * .12, cy - r * .18)], ink, lw * .8)
            elif face in ("lo_lang", "buon"):
                a.line([(cx - sx * r * .14, cy - r * .2), (cx + sx * r * .12, cy - r * .3)], ink, lw * .8)
            elif face == "suy_nghi" and sx == 1:
                a.line([(cx - r * .14, cy - r * .3), (cx + r * .12, cy - r * .34)], ink, lw * .8)
        my = y + r * 0.38
        if face == "vui":
            a.arc((x - r * .32, my - r * .32, x + r * .32, my + r * .14), 20, 160, ink, lw)
        elif face == "cuoi_lon":
            a.d.chord([*a.p(x - r * .34, my - r * .3), *a.p(x + r * .34, my + r * .22)], 0, 180, fill=ink)
            a.ellipse((x - r * .14, my + r * .02, x + r * .14, my + r * .18), fill=(240, 110, 110))
        elif face == "buon":
            a.arc((x - r * .26, my - r * .02, x + r * .26, my + r * .3), 200, 340, ink, lw)
        elif face == "ngac_nhien":
            a.ellipse((x - r * .1, my - r * .1, x + r * .1, my + r * .16), fill=ink)
        elif face == "suy_nghi":
            a.line([(x - r * .16, my + r * .02), (x + r * .18, my - r * .04)], ink, lw)
        elif face == "lo_lang":
            pts = [(x - r * .24 + k * r * .08, my + (r * .04 if k % 2 else -r * .02)) for k in range(7)]
            a.line(pts, ink, lw * .8)
        elif face == "tuc_gian":
            a.arc((x - r * .24, my, x + r * .24, my + r * .26), 200, 340, ink, lw)
        else:
            a.line([(x - r * .16, my), (x + r * .16, my)], ink, lw)

    def _bubble(self, a: AALayer, text, hx, hy, S, lt, box, right=True):
        sc = pop(lt, 0.45, 0.35)
        if sc <= 0.01:
            return
        x0, y0, x1, y1 = box
        f = brand.font("extrabold", int(S * 0.075 * a.k))
        d = a.d
        lines = brand.wrap(d, text, f, int(S * 0.62 * a.k))
        tw = max(d.textlength(l, font=f) for l in lines) / a.k
        th = len(lines) * f.size * 1.2 / a.k
        pad = S * 0.04
        bw_, bh_ = tw + pad * 2, th + pad * 2
        side = 1 if right else -1
        bx = hx + side * S * 0.12
        bx0 = bx if side > 0 else bx - bw_
        bx0 = max(x0 + 10, min(bx0, x1 - bw_ - 10))
        by1 = hy - S * 0.14
        by0 = max(y0 + 6, by1 - bh_)
        cxm, cym = bx0 + bw_ / 2, by0 + bh_ / 2
        bw2, bh2 = bw_ * sc, bh_ * sc
        a.polygon([(hx + side * S * 0.08, hy - S * 0.1), (cxm - bw_ * .12, by0 + bh_ * .9), (cxm + bw_ * .12, by0 + bh_ * .9)],
                  fill=brand.WHITE, outline=brand.INK, width=S * .012)
        a.rect((cxm - bw2 / 2, cym - bh2 / 2, cxm + bw2 / 2, cym + bh2 / 2), fill=brand.WHITE, outline=brand.INK,
               width=S * .012, radius=S * .05)
        if sc > 0.85:
            for i, l in enumerate(lines):
                a.text((cxm, cym - th / 2 + (i + 0.5) * f.size * 1.2 / a.k), l, f, brand.INK)

    def _board(self, a: AALayer, bx, text, lt, ground):
        x0, y0, x1, y1 = bx
        k = ease_out(prog(lt, 0.15, 0.4))
        if k <= 0:
            return
        a.line([((x0 + x1) / 2, y1), ((x0 + x1) / 2 - 60, ground)], brand.INK, 6)
        a.line([((x0 + x1) / 2, y1), ((x0 + x1) / 2 + 60, ground)], brand.INK, 6)
        a.rect((x0, y0, x1, y0 + (y1 - y0) * k), fill=brand.WHITE, outline=brand.GREEN_DARK, width=8, radius=18)
        if k < 1:
            return
        d = a.d
        maxw = int((x1 - x0 - 50) * a.k)
        f, lines, lh = brand.fit_font(d, text, "extrabold", maxw, int((y1 - y0 - 50) * a.k),
                                      start=int(70 * a.k), min_size=int(26 * a.k))
        # hiệu ứng viết dần
        total = sum(len(l) for l in lines)
        shown = int(total * prog(lt, 0.5, 0.9))
        ty = (y0 + y1) / 2 - len(lines) * lh / a.k / 2
        for i, l in enumerate(lines):
            part = l[:max(0, shown)]
            shown -= len(l)
            if part:
                a.d.text(a.p(x0 + 25, ty + i * lh / a.k), part, font=f, fill=brand.GREEN_DARK)

    # ---------- soát ----------
    def catalog(self):
        return {"pose": sorted(POSES), "face": list(FACES), "props": sorted(PROPS), "hat": ["dau_bep", "non"],
                "shirt": [k for k in SHIRTS if k]}

    def validate(self, v):
        errs = []
        cat = self.catalog()
        allowed = self.common_keys | {"pose", "face", "props", "bubble", "board", "char2", "shirt", "hat", "kicker"}
        for key in v:
            if key not in allowed:
                errs.append(f"khoá '{key}' không dùng cho kiểu Người que")
        for who, cv in (("nhân vật", v), ("nhân vật 2", v.get("char2") or {})):
            if cv.get("pose") and cv["pose"] not in POSES:
                errs.append(f"{who}: dáng '{cv['pose']}' không có")
            if cv.get("face") and cv["face"] not in FACES:
                errs.append(f"{who}: biểu cảm '{cv['face']}' không có")
            if cv.get("hat") and cv["hat"] not in cat["hat"]:
                errs.append(f"{who}: mũ '{cv['hat']}' không có")
        for p in v.get("props", []) or []:
            if p not in PROPS:
                errs.append(f"đồ vật '{p}' không có")
        if len(v.get("props", []) or []) > 6:
            errs.append("quá 6 đồ vật trong một cảnh")
        return errs
