"""Lớp vẽ khử răng cưa: vẽ trên ảnh lớn gấp k lần rồi thu nhỏ."""
from __future__ import annotations

import math

from PIL import Image, ImageDraw


class AALayer:
    def __init__(self, box: tuple[int, int, int, int], k: int = 2):
        self.box = tuple(int(v) for v in box)
        self.k = k
        x0, y0, x1, y1 = self.box
        self.im = Image.new("RGBA", ((x1 - x0) * k, (y1 - y0) * k), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    # toạ độ ảnh gốc → toạ độ lớp
    def p(self, x: float, y: float) -> tuple[float, float]:
        return ((x - self.box[0]) * self.k, (y - self.box[1]) * self.k)

    def s(self, v: float) -> float:
        return v * self.k

    def line(self, pts, color, width: float, round_cap: bool = True):
        q = [self.p(*pt) for pt in pts]
        w = max(1, int(round(self.s(width))))
        if len(q) >= 2:
            self.d.line(q, fill=color, width=w, joint="curve")
        if round_cap:
            r = w / 2
            for x, y in (q[0], q[-1]) if len(q) > 1 else q:
                self.d.ellipse((x - r, y - r, x + r, y + r), fill=color)

    def circle(self, cx, cy, r, fill=None, outline=None, width: float = 0):
        x, y = self.p(cx, cy)
        rr = self.s(r)
        self.d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=fill, outline=outline,
                       width=max(0, int(round(self.s(width)))))

    def ellipse(self, box, fill=None, outline=None, width: float = 0):
        x0, y0 = self.p(box[0], box[1])
        x1, y1 = self.p(box[2], box[3])
        self.d.ellipse((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)), fill=fill, outline=outline,
                       width=max(0, int(round(self.s(width)))))

    def rect(self, box, fill=None, outline=None, width: float = 0, radius: float = 0):
        x0, y0 = self.p(box[0], box[1])
        x1, y1 = self.p(box[2], box[3])
        self.d.rounded_rectangle((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)), radius=self.s(radius),
                                 fill=fill, outline=outline, width=max(0, int(round(self.s(width)))))

    def polygon(self, pts, fill=None, outline=None, width: float = 0):
        q = [self.p(*pt) for pt in pts]
        self.d.polygon(q, fill=fill, outline=outline, width=max(0, int(round(self.s(width)))))

    def arc(self, box, start, end, color, width: float):
        x0, y0 = self.p(box[0], box[1])
        x1, y1 = self.p(box[2], box[3])
        self.d.arc((x0, y0, x1, y1), start, end, fill=color, width=max(1, int(round(self.s(width)))))

    def text(self, xy, text, font_obj, fill, anchor="mm"):
        """font_obj phải có cỡ đã nhân k."""
        self.d.text(self.p(*xy), text, font=font_obj, fill=fill, anchor=anchor)

    def composite(self, img: Image.Image, opacity: float = 1.0):
        x0, y0, x1, y1 = self.box
        small = self.im.resize((x1 - x0, y1 - y0), Image.LANCZOS)
        if opacity < 1:
            a = small.getchannel("A").point(lambda v: int(v * opacity))
            small.putalpha(a)
        img.paste(small, (x0, y0), small)


def rot(x: float, y: float, ang_deg: float) -> tuple[float, float]:
    a = math.radians(ang_deg)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
