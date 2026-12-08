"""Video tâm trạng / trích dẫn: ảnh thật + chữ quote, không lời đọc, có nhạc nền.

Phần 1: tiêu đề vàng (chữ bay tụ lại) + dòng phụ hiện như gõ chữ.
Phần 2: màu ấm, vệt sáng loang (light leak), trích dẫn nghiêng hiện dần từng chữ.
Hiệu ứng chung: máy rung nhẹ như cầm tay, zoom chậm, hạt phim, viền tối.

Dùng:  python -m tps1video.tamtrang examples/tam_trang_dan_ong.json
"""
from __future__ import annotations

import json
import math
import multiprocessing as mp
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import brand
from .anim import clamp, ease_in_out, ease_out, prog

W, H, FPS = 1080, 1920, 30
FONT = brand.FONT_DIR
HEAD_FONT = FONT / "PlayfairDisplay_700Bold.ttf"
QUOTE_FONT = FONT / "PlayfairDisplay_500Medium_Italic.ttf"
SUB_FONT = FONT / "BeVietnamPro_400Regular_Italic.ttf"
GOLD = (247, 211, 28)
XF = 1.0  # thời gian hoà cảnh (giây)
LEAD = 0.45  # ảnh mới vào trước câu đọc mới
VO_T0 = 0.6  # giọng đọc bắt đầu sau khi vào cảnh


@lru_cache(maxsize=16)
def _font(path: str, size: int):
    return ImageFont.truetype(path, size)


# ---------------- dữ liệu ----------------

class Shot:
    def __init__(self, d: dict, base: Path, start: float):
        self.d = d
        self.image = (base / d["image"]) if not Path(d["image"]).is_absolute() else Path(d["image"])
        self.part = int(d.get("part", 1 if d.get("head") else 2))
        txt_len = len(d.get("quote", "")) + len(d.get("sub", ""))
        self.dur = float(d.get("dur", max(4.8, 2.2 + txt_len / 22 + 2.4)))
        self.start = start
        self.flash = bool(d.get("flash"))
        self.vo = None      # (audio, sr) giọng đọc
        self.vo_dur = 0.0
        self.vo_t0 = VO_T0 + (0.4 if self.flash else 0.0)

    def say_text(self) -> str:
        d = self.d
        if d.get("say"):
            return d["say"]
        if d.get("head"):
            return f"{d['head'].rstrip('.…')}, {d.get('sub', '').rstrip('.…')}."
        return d.get("quote", "")


def load(path: Path):
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    base = Path(path).parent
    voice = raw.get("voice")
    shots = [Shot(d, base, 0.0) for d in raw["shots"]]
    if not voice:
        t = 0.0
        for s in shots:
            s.start = t
            t += s.dur - XF
        return raw, base, shots, t + XF
    # Giọng kể liền mạch: câu sau nối câu trước (ngắt ngắn), ảnh chuyển trước khi câu mới vào
    from . import tts
    speed = float(raw.get("speed", 1.0))
    pause = float(raw.get("pause", 0.45))
    vt = float(raw.get("vo_start", 0.4))
    for i, s in enumerate(shots):
        a, sr = tts.synth(s.say_text(), voice, speed)
        s.vo, s.vo_dur = (a, sr), len(a) / sr
        if s.flash:
            vt += 0.5                      # để cú loá sáng "thở" một nhịp
        s.vo_abs = vt
        lead = 0.0 if i == 0 else (0.9 if s.flash else LEAD)
        s.start = 0.0 if i == 0 else max(0.0, vt - lead)
        vt += s.vo_dur + float(s.d.get("pause", pause))
    for i, s in enumerate(shots):
        s.vo_t0 = s.vo_abs - s.start
        if i + 1 < len(shots):
            s.dur = shots[i + 1].start + XF - s.start
        else:
            s.dur = max(float(s.d.get("dur", 0)), s.vo_t0 + s.vo_dur + float(raw.get("end_hold", 3.0)))
    total = shots[-1].start + shots[-1].dur
    return raw, base, shots, total


# ---------------- ảnh ----------------

_PHOTO: dict = {}


def photo(shot: Shot) -> Image.Image:
    p = str(shot.image)
    if p not in _PHOTO:
        im = Image.open(p).convert("RGB")
        # phủ kín khung dọc, chừa lề cho zoom + rung
        k = max(W / im.width, H / im.height) * 1.0
        _PHOTO[p] = (im, k)
    return _PHOTO[p]


def place(shot: Shot, lt: float) -> Image.Image:
    im, k = photo(shot)
    fx, fy = shot.d.get("focus", [0.5, 0.5])
    z0, z1 = shot.d.get("zoom", [1.08, 1.16])
    a = lt / shot.dur
    z = z0 + (z1 - z0) * a
    s = k * z
    # máy rung tay: tổng vài sóng sin chậm
    seed = hash(shot.image.name) % 97
    jx = 7 * math.sin(lt * 1.3 + seed) + 4 * math.sin(lt * 2.9 + seed * 2)
    jy = 6 * math.sin(lt * 1.1 + seed * 3) + 3 * math.sin(lt * 3.3 + seed)
    rot = math.radians(0.35 * math.sin(lt * 0.9 + seed))
    hw, hh = W / 2 / s, H / 2 / s
    cx = min(max(fx * im.width, hw + 12 / s), im.width - hw - 12 / s)
    cy = min(max(fy * im.height, hh + 12 / s), im.height - hh - 12 / s)
    cr, sr = math.cos(rot), math.sin(rot)
    # điểm màn hình (x,y) -> ảnh: c + R*( (x - W/2 - jx)/s , (y - H/2 - jy)/s )
    a_ = cr / s
    b_ = -sr / s
    d_ = sr / s
    e_ = cr / s
    ox = -W / 2 - jx
    oy = -H / 2 - jy
    c_ = cx + a_ * ox + b_ * oy
    f_ = cy + d_ * ox + e_ * oy
    return im.transform((W, H), Image.AFFINE, (a_, b_, c_, d_, e_, f_), Image.BICUBIC)


# ---------------- màu, vệt sáng, hạt ----------------

_VIG = None
_GRAIN = None


def vignette():
    global _VIG
    if _VIG is None:
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((x - W / 2) / (W * 0.62)) ** 2 + ((y - H / 2) / (H * 0.58)) ** 2)
        _VIG = (1 - 0.55 * np.clip(r - 0.35, 0, 1) ** 1.5)[..., None].astype(np.float32)
    return _VIG


def grain(i: int):
    global _GRAIN
    if _GRAIN is None:
        rng = np.random.default_rng(3)
        _GRAIN = [rng.normal(0, 7, (H // 2, W // 2)).astype(np.float32) for _ in range(6)]
    g = _GRAIN[i % 6]
    return np.repeat(np.repeat(g, 2, 0), 2, 1)[..., None]


def grade(arr: np.ndarray, part: int) -> np.ndarray:
    a = arr / 255.0
    lum = (a @ np.array([0.299, 0.587, 0.114], np.float32))[..., None]
    if part == 1:
        a = lum + (a - lum) * 0.72          # bớt bão hoà, trầm
        a = a * np.array([0.97, 1.0, 1.04], np.float32)
        a = (a - 0.5) * 1.08 + 0.48
    else:
        a = lum + (a - lum) * 0.95
        a = a * np.array([1.08, 0.99, 0.86], np.float32) + np.array([0.035, 0.015, 0.0], np.float32)
        a = (a - 0.5) * 1.02 + 0.5
    return np.clip(a, 0, 1) * 255


def leak(t: float, strength: float) -> np.ndarray | None:
    """Vệt sáng ấm loang ở mép khung (tính ở độ phân giải thấp rồi phóng lên)."""
    if strength <= 0.01:
        return None
    w, h = W // 8, H // 8
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    out = np.zeros((h, w, 3), np.float32)
    blobs = [((1.05 + 0.08 * math.sin(t * 0.5), 0.75 + 0.15 * math.sin(t * 0.37)), 0.45, (255, 120, 40)),
             ((-0.05, 0.2 + 0.2 * math.sin(t * 0.43 + 1)), 0.38, (255, 70, 90)),
             ((0.9 + 0.1 * math.sin(t * 0.31 + 2), -0.05), 0.35, (255, 190, 90))]
    for (bx, by), rad, col in blobs:
        d = ((x / w - bx) ** 2 + ((y / h - by) * h / w) ** 2) / (rad ** 2)
        m = np.exp(-d * 2.2) * (0.6 + 0.4 * math.sin(t * 1.7 + bx * 5))
        out += m[..., None] * np.array(col, np.float32)
    out *= strength
    img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)
    return np.asarray(img).astype(np.float32)


def screen(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return 255 - (255 - a) * (255 - b) / 255


# ---------------- chữ ----------------

def _shadowed(layer: Image.Image, blur=6, alpha=0.75, off=(0, 3)) -> Image.Image:
    sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    a = layer.getchannel("A").filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * alpha))
    sh.paste(Image.new("RGBA", layer.size, (0, 0, 0, 255)), off, a)
    sh.alpha_composite(layer)
    return sh


def draw_head(img: Image.Image, text: str, lt: float, y: int, fade: float):
    """Tiêu đề vàng in hoa, chữ hẹp; các chữ cái giãn rộng rồi tụ lại."""
    text = text.upper()
    f = _font(str(HEAD_FONT), 92)
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    squeeze = 0.78
    full = tmp.textlength(text, font=f)
    max_w = (W - 110) / squeeze
    if full > max_w:
        f = _font(str(HEAD_FONT), int(92 * max_w / full))
        full = tmp.textlength(text, font=f)
    a = ease_out(prog(lt, 0.15, 0.9))
    lw = int(full * 1.9 + 200)
    layer = Image.new("RGBA", (lw, f.size * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    n = len(text)
    x0 = lw / 2 - full / 2
    for i, ch in enumerate(text):
        if ch == " ":
            continue
        pre = tmp.textlength(text[:i], font=f)
        rel = (i - (n - 1) / 2) / max(1, n)
        spread = (1 - a) * (rel * full * 0.9 + 40 * math.sin(i * 2.3))
        dy = (1 - a) * 18 * math.sin(i * 1.7)
        op = clamp(a * 1.4 - 0.15 * abs(rel)) * fade
        if op <= 0:
            continue
        d.text((x0 + pre + spread, f.size * 0.4 + dy), ch, font=f, fill=GOLD + (int(255 * op),))
    layer = layer.resize((int(lw * squeeze), layer.height), Image.LANCZOS)
    layer = _shadowed(layer, blur=8, alpha=0.6)
    img.alpha_composite(layer, (int(W / 2 - layer.width / 2), int(y - layer.height / 2)))


def draw_typed(img: Image.Image, text: str, font_path: Path, size: int, lt: float, t0: float, cps: float,
               y: int, fade: float, color=(255, 255, 255), max_w=W - 160, spacing=1.32, quotes=False):
    """Chữ hiện dần từng ký tự (mỗi ký tự mờ dần vào)."""
    if quotes:
        text = f"“{text}”"
    f = _font(str(font_path), size)
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    lines = brand.wrap(tmp, text, f, max_w)
    lh = int(size * spacing)
    layer = Image.new("RGBA", (W, lh * len(lines) + size), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    k = 0
    for li, line in enumerate(lines):
        lw = tmp.textlength(line, font=f)
        x0 = W / 2 - lw / 2
        for ci, ch in enumerate(line):
            appear = t0 + k / cps
            op = clamp((lt - appear) / 0.28) * fade
            k += 1
            if op <= 0 or ch == " ":
                continue
            pre = tmp.textlength(line[:ci], font=f)
            d.text((x0 + pre, li * lh + size * 0.2 + (1 - op) * 6), ch, font=f,
                   fill=color + (int(255 * op),))
        k += 1
    layer = _shadowed(layer, blur=5, alpha=0.85, off=(0, 2))
    img.alpha_composite(layer, (0, int(y)))
    return lh * len(lines)


def draw_text(img: Image.Image, shot: Shot, lt: float):
    d = shot.d
    fade = 1 - clamp((lt - (shot.dur - XF - 0.1)) / 0.5)
    fade *= clamp(lt / 0.2)
    if fade <= 0:
        return
    if d.get("head"):
        y = int(H * d.get("y", 0.6))
        draw_head(img, d["head"], lt, y, fade)
        if d.get("sub"):
            t0, cps = 1.0, 24
            if shot.vo_dur:
                hl, sl = len(d["head"]) + 2, len(d["sub"])
                t0 = shot.vo_t0 + shot.vo_dur * hl / (hl + sl)
                cps = sl / max(0.6, shot.vo_dur * sl / (hl + sl)) * 1.1
            draw_typed(img, d["sub"], SUB_FONT, 40, lt, t0, cps, y + 52, fade, color=(245, 245, 245))
    elif d.get("quote"):
        y = int(H * d.get("y", 0.62))
        t0, cps = 0.5, 20
        if shot.vo_dur:
            t0, cps = shot.vo_t0 - 0.1, (len(d["quote"]) + 2) / shot.vo_dur * 1.12
        h = draw_typed(img, d["quote"], QUOTE_FONT, 56, lt, t0, cps, y, fade, max_w=W - 200, quotes=True)
        if d.get("sign"):
            appear = t0 + (len(d["quote"]) + 2) / cps + 0.6
            op = clamp((lt - appear) / 0.6) * fade
            if op > 0:
                f = _font(str(SUB_FONT), 34)
                lay = Image.new("RGBA", (W, 80), (0, 0, 0, 0))
                ImageDraw.Draw(lay).text((W / 2, 40), d["sign"], font=f, fill=(255, 235, 200, int(230 * op)), anchor="mm")
                img.alpha_composite(_shadowed(lay, 4, 0.8), (0, int(y + h + 40)))


# ---------------- khung hình ----------------

_CTX: dict = {}


def frame(i: int) -> bytes:
    shots, total = _CTX["shots"], _CTX["total"]
    t = i / FPS
    act = [s for s in shots if s.start <= t < s.start + s.dur]
    if not act:
        act = [shots[-1]]
    layers = []
    for s in act:
        lt = t - s.start
        base = np.asarray(place(s, lt)).astype(np.float32)
        base = grade(base, s.part)
        w = clamp(lt / XF) if s is not shots[0] else 1.0
        layers.append((s, lt, base, ease_in_out(w)))
    if len(layers) == 2:
        (s0, lt0, b0, _), (s1, lt1, b1, w1) = layers
        arr = b0 * (1 - w1) + b1 * w1
        cur = s1
    else:
        cur, lt1, arr, _ = layers[0]
    # vệt sáng: phần 2 luôn có nhẹ; cú loá khi chuyển sang phần 2
    lk = 0.0
    if cur.part == 2:
        lk = 0.55
    flash = 0.0
    for s in shots:
        if s.flash:
            dt = t - s.start
            if -0.4 < dt < 1.0:
                flash = max(flash, math.exp(-((dt - 0.25) / 0.28) ** 2))
    lk = max(lk, flash * 1.4)
    L = leak(t, lk)
    if L is not None:
        arr = screen(arr, L)
    if flash > 0:
        arr = arr + (255 - arr) * (0.75 * flash) * np.array([1.0, 0.93, 0.82], np.float32)
    arr = arr * vignette() + grain(i)
    # mở đầu và kết thúc mờ từ/đến đen
    fin = clamp(t / 0.6) * clamp((total - t) / 1.2)
    arr = arr * fin
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
    for s, lt, _, w in layers:
        if len(layers) == 2 and s is layers[0][0]:
            draw_text(img, s, lt)
        elif len(layers) == 1 or s is layers[1][0]:
            if w > 0.6 or len(layers) == 1:
                draw_text(img, s, lt)
    cr = _CTX["credit"]
    if cr:
        f = _font(str(SUB_FONT), 26)
        d = ImageDraw.Draw(img)
        d.text((W / 2, H - 120), cr, font=f, fill=(255, 255, 255, int(150 * fin)), anchor="mm")
    return img.convert("RGB").tobytes()


def _init(shots, total, credit):
    _CTX.update(shots=shots, total=total, credit=credit)


def render(path: str, out: str | None = None, preview: list[float] | None = None):
    raw, base, shots, total = load(Path(path))
    credit = raw.get("credit_on_video", "")
    out = Path(out or Path("out") / (Path(path).stem + "_9x16.mp4"))
    out.parent.mkdir(parents=True, exist_ok=True)
    _init(shots, total, credit)
    if preview:
        outs = []
        for k, tt in enumerate(preview):
            p = out.with_name(out.stem + f"_xem_{k}.jpg")
            Image.frombytes("RGB", (W, H), frame(int(tt * FPS))).save(p, quality=88)
            outs.append(p)
        return outs
    n = int(total * FPS)
    music = raw.get("music")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-"]
    vo_wav = None
    if any(s.vo for s in shots):
        import soundfile as sf
        sr = shots[0].vo[1]
        track = np.zeros(int((total + 1) * sr), np.float32)
        for s in shots:
            if s.vo:
                a = s.vo[0].astype(np.float32)
                i0 = int((s.start + s.vo_t0) * sr)
                track[i0:i0 + len(a)] += a[: len(track) - i0]
        pk = np.abs(track).max()
        if pk > 0:
            track *= 0.89 / pk
        from .sfx import whoosh
        for s in shots:
            if s.flash:
                w_ = whoosh(sr, 1.1) * 0.12
                i0 = int(max(0, s.start - 0.3) * sr)
                track[i0:i0 + len(w_)] += w_[: len(track) - i0]
        vo_wav = out.with_suffix(".giong.wav")
        sf.write(vo_wav, track, sr)
    if music and vo_wav:
        mp_ = base / music
        g = raw.get("music_gain", 0.55)
        cmd += ["-ss", str(raw.get("music_start", 0)), "-i", str(mp_), "-i", str(vo_wav),
                "-filter_complex",
                f"[1:a]afade=t=in:d=0.4,afade=t=out:st={total - 3:.2f}:d=3,volume={g}[m];"
                f"[2:a]aecho=0.85:0.6:45|90:0.18|0.1,volume=1.05,asplit=2[v][sc];"
                f"[m][sc]sidechaincompress=threshold=0.03:ratio=5:attack=60:release=700:makeup=1[md];"
                f"[md][v]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.95[a]",
                "-map", "0:v", "-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.2f}"]
    elif music:
        mp_ = base / music
        cmd += ["-ss", str(raw.get("music_start", 0)), "-i", str(mp_),
                "-af", f"afade=t=in:d=1.2,afade=t=out:st={total - 2.8:.2f}:d=2.8,volume={raw.get('music_gain', 0.9)}",
                "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.2f}"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "18", "-movflags", "+faststart", str(out)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    with mp.get_context("fork").Pool(min(8, mp.cpu_count()), initializer=_init, initargs=(shots, total, credit)) as pool:
        for k, buf in enumerate(pool.imap(frame, range(n), chunksize=1)):
            ff.stdin.write(buf)
            if k % 150 == 0:
                print(f"  🎞  {k}/{n}", flush=True)
    ff.stdin.close()
    ff.wait()
    print(f"✅ {out} ({total:.1f}s, {time.time() - t0:.0f}s dựng)")
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--xem" in args:
        args.remove("--xem")
        raw, base, shots, total = load(Path(args[0]))
        ts = [s.start + min(s.dur - XF - 0.4, 4.0) for s in shots]
        for p in render(args[0], preview=ts):
            print(p)
    else:
        render(args[0])
