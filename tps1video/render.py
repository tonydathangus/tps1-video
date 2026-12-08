"""Dựng khung hình và xuất MP4 qua ffmpeg, có canh treo (watchdog)."""
from __future__ import annotations

import os
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

from . import brand
from .anim import clamp, ease_out, prog
from .script import Script, plain
from .styles import get_style

FPS = 30
STALL_LIMIT = 60.0   # giây không ra được khung nào → dừng


class RenderStalled(RuntimeError):
    pass


@dataclass
class Layout:
    w: int
    h: int
    logo_xy: tuple[int, int]
    logo_h: int
    visual: tuple[int, int, int, int]
    caption: tuple[int, int, int, int]
    progress_y: int

    @property
    def portrait(self) -> bool:
        return self.h > self.w


def make_layout(w: int, h: int) -> Layout:
    if h > w:  # 9:16
        return Layout(w, h, (60, 70), 96, (40, 210, w - 40, 1330), (70, 1370, w - 70, 1620), 1680)
    return Layout(w, h, (48, 34), 62, (90, 120, w - 90, 800), (180, 840, w - 180, 1000), 1050)


class Ctx:
    """Thông tin chung cho các kiểu video khi vẽ."""

    def __init__(self, script: Script, layout: Layout, style):
        self.script = script
        self.layout = layout
        self.style = style
        self.fps = FPS
        self.cache: dict = {}
        self.styles: dict = {}


# ---------- lớp phủ chung ----------

def draw_caption(img: Image.Image, ctx: Ctx, t: float) -> None:
    sc_cues = [c for s in ctx.script.scenes for c in s.cues]
    cue = next((c for c in sc_cues if c.start <= t < c.end + 0.12), None)
    if cue is None:
        return
    L = ctx.layout
    x0, y0, x1, y1 = L.caption
    d = ImageDraw.Draw(img)
    st = ctx.style
    size = 64 if L.portrait else 52
    f = brand.font("extrabold", size)
    # tách từ; mỗi từ gồm các mảnh (chữ, có nhấn?) để dấu câu dính liền chữ nhấn
    words: list[list[tuple[str, bool]]] = []
    emph = False
    for tok in cue.text.split():
        segs = []
        for k, part in enumerate(tok.split("**")):
            if k > 0:
                emph = not emph
            if part:
                segs.append((part, emph))
        if segs:
            words.append(segs)

    def wlen(segs, fnt):
        return sum(d.textlength(p, font=fnt) for p, _ in segs)

    max_w = x1 - x0 - 40

    def layout(fnt):
        lines: list[list] = [[]]
        sp = d.textlength(" ", font=fnt)
        cur = 0.0
        for segs in words:
            wl = wlen(segs, fnt)
            if lines[-1] and cur + sp + wl > max_w:
                lines.append([])
                cur = 0
            cur += (sp if lines[-1] else 0) + wl
            lines[-1].append(segs)
        return lines, sp

    lines, space = layout(f)
    if len(lines) > 2:
        f = brand.font("extrabold", int(size * 0.82))
        lines, space = layout(f)
    lh = int(f.size * 1.22)
    block_h = lh * len(lines)
    cy = (y0 + y1) / 2 - block_h / 2
    a = ease_out(prog(t, cue.start, 0.18))
    dy = (1 - a) * 18
    fg, hl, stroke = st.caption_colors()
    for i, line in enumerate(lines):
        lw = sum(wlen(segs, f) for segs in line) + space * (len(line) - 1)
        x = (x0 + x1) / 2 - lw / 2
        y = cy + i * lh + dy
        for segs in line:
            for part, e in segs:
                d.text((x, y), part, font=f, fill=hl if e else fg, stroke_width=6 if stroke else 0,
                       stroke_fill=stroke)
                x += d.textlength(part, font=f)
            x += space


_SHADOW_CACHE: dict = {}


def _logo_shadowed(h: int) -> Image.Image:
    """Logo nền trong suốt kèm quầng tối mờ phía sau để nổi trên ảnh."""
    if h not in _SHADOW_CACHE:
        from PIL import ImageFilter
        lg = brand.logo(h, on_dark=False)
        pad = 20
        out = Image.new("RGBA", (lg.width + 2 * pad, lg.height + 2 * pad), (0, 0, 0, 0))
        a = Image.new("L", out.size, 0)
        a.paste(lg.getchannel("A"), (pad, pad))
        a = a.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(9))
        a = a.point(lambda v: int(v * 0.75))
        out.paste(Image.new("RGBA", out.size, (0, 0, 0, 255)), (0, 0), a)
        out.alpha_composite(lg, (pad, pad))
        _SHADOW_CACHE[h] = out
    return _SHADOW_CACHE[h]


def draw_chrome(img: Image.Image, ctx: Ctx, t: float, st=None) -> None:
    L = ctx.layout
    st = st or ctx.style
    if ctx.script.raw.get("logo", True):
        h = int(L.logo_h * getattr(st, "logo_scale", 1.0))
        if getattr(st, "logo_plain", False):
            lg = _logo_shadowed(h)
            img.paste(lg, (L.logo_xy[0] - 20, L.logo_xy[1] - 20), lg)
        else:
            lg = brand.logo(h, on_dark=st.dark)
            img.paste(lg, L.logo_xy, lg)
    # thanh tiến độ
    d = ImageDraw.Draw(img)
    total = ctx.script.total
    p = clamp(t / max(total, 0.01))
    x0, x1 = (60, L.w - 60)
    y = L.progress_y
    d.rounded_rectangle((x0, y, x1, y + 8), 4, fill=st.track_color())
    d.rounded_rectangle((x0, y, x0 + max(8, (x1 - x0) * p), y + 8), 4, fill=brand.ORANGE)


def draw_source(img: Image.Image, ctx: Ctx, scene) -> None:
    if not scene.source:
        return
    src = ctx.script.sources.get(scene.source)
    if not src:
        return
    L = ctx.layout
    d = ImageDraw.Draw(img)
    f = brand.font("semibold", 26 if L.portrait else 22)
    txt = f"Nguồn: {src.get('name', scene.source)}"
    y = L.caption[3] + (6 if L.portrait else 0)
    w = d.textlength(txt, font=f)
    d.text(((L.w - w) / 2, y), txt, font=f, fill=ctx.style.muted_color())


def draw_outro(img: Image.Image, ctx: Ctx, lt: float) -> None:
    if ctx.script.outro.get("hotline") or ctx.script.outro.get("web"):
        return draw_outro_card(img, ctx, lt)
    L = ctx.layout
    d = ImageDraw.Draw(img)
    a = ease_out(prog(lt, 0, 0.5))
    bg = Image.new("RGB", img.size, brand.GREEN)
    img.paste(Image.blend(img, bg, a))
    d = ImageDraw.Draw(img)
    lg = brand.logo(int(L.h * (0.09 if L.portrait else 0.16)), on_dark=True)
    if not ctx.script.raw.get("logo", True):
        lg = Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    s = 0.85 + 0.15 * ease_out(prog(lt, 0.2, 0.5))
    lg2 = lg.resize((max(1, int(lg.width * s)), max(1, int(lg.height * s))))
    cy = L.h * (0.42 if L.portrait else 0.38)
    if a > 0.3:
        img.paste(lg2, (int(L.w / 2 - lg2.width / 2), int(cy - lg2.height / 2)), lg2)
        cta = ctx.script.outro.get("cta", "Theo dõi Thực Phẩm Số Một để biết thêm nhé!")
        brand.draw_text_block(d, (L.w / 2, cy + lg2.height / 2 + 50), cta, "bold",
                              54 if L.portrait else 46, brand.WHITE, int(L.w * 0.8))
        sub = ctx.script.outro.get("sub", "")
        if sub:
            brand.draw_text_block(d, (L.w / 2, cy + lg2.height / 2 + 200), sub, "semibold",
                                  36, (220, 250, 230), int(L.w * 0.8))


def draw_outro_card(img: Image.Image, ctx: Ctx, lt: float) -> None:
    """Thẻ cuối nền trắng: logo thật + hotline + website (không lời đọc)."""
    from .anim import back_out
    L = ctx.layout
    o = ctx.script.outro
    a = ease_out(prog(lt, 0, 0.35))
    img.paste(Image.blend(img, Image.new("RGB", img.size, brand.WHITE), a))
    if a < 0.5:
        return
    d = ImageDraw.Draw(img)
    cx = L.w / 2
    lh = int(L.h * (0.20 if L.portrait else 0.30))
    b = back_out(prog(lt, 0.15, 0.45))
    if b > 0.02:
        lg = brand.logo(max(2, int(lh * b)), on_dark=False)
        cy = L.h * (0.36 if L.portrait else 0.32)
        img.paste(lg, (int(cx - lg.width / 2), int(cy - lg.height / 2)), lg)
    y = L.h * (0.36 if L.portrait else 0.32) + lh / 2 + (90 if L.portrait else 50)
    hot = o.get("hotline")
    if hot:
        c = back_out(prog(lt, 0.5, 0.4))
        f = brand.font("black", 64 if L.portrait else 52)
        txt = f"Hotline {hot}"
        tw = d.textlength(txt, font=f)
        hw = (tw / 2 + 60) * c
        if hw > 4:
            d.rounded_rectangle((cx - hw, y - 56, cx + hw, y + 56), 56, fill=brand.ORANGE)
        if c > 0.7:
            d.text((cx, y), txt, font=f, fill=brand.WHITE, anchor="mm")
        y += 150 if L.portrait else 120
    web = o.get("web")
    if web:
        e = ease_out(prog(lt, 0.8, 0.4))
        if e > 0:
            f = brand.font("extrabold", 56 if L.portrait else 46)
            d.text((cx, y + (1 - e) * 30), web, font=f, fill=brand.GREEN_DARK, anchor="mm")


# ---------- khung hình ----------

def scene_at(script: Script, t: float):
    for sc in script.scenes:
        if sc.start <= t < sc.start + sc.dur:
            return sc
    return None


TRANS = 0.3  # giây chuyển cảnh


def style_of(ctx: Ctx, sc):
    if sc.style == ctx.script.style:
        return ctx.style
    st = ctx.styles.get(sc.style)
    if st is None:
        st = ctx.styles[sc.style] = get_style(sc.style)
        st.prepare(ctx)
    return st


def paint_scene(ctx: Ctx, sc, lt: float, t: float) -> Image.Image:
    st = style_of(ctx, sc)
    img = st.background(ctx, t).copy()
    st.draw(img, sc, lt, ctx)
    return img


def render_frame(ctx: Ctx, t: float) -> Image.Image:
    script = ctx.script
    L = ctx.layout
    sc = scene_at(script, t)
    last = script.scenes[-1]
    end_t = last.start + last.dur
    if sc is not None:
        lt = t - sc.start
        img = paint_scene(ctx, sc, lt, t)
        if lt < TRANS and sc.index > 0:
            prev = script.scenes[sc.index - 1]
            pimg = paint_scene(ctx, prev, prev.dur, t)
            img = Image.blend(pimg, img, ease_out(lt / TRANS))
        draw_source(img, ctx, sc)
    elif t < (script.scenes[0].start if script.scenes else 0):
        img = paint_scene(ctx, script.scenes[0], 0, t)
    else:
        img = paint_scene(ctx, last, last.dur, t)
    draw_caption(img, ctx, t)
    draw_chrome(img, ctx, t, style_of(ctx, sc) if sc is not None else None)
    if t >= end_t:
        draw_outro(img, ctx, t - end_t)
    return img


_WCTX: Ctx | None = None


def _worker_init(ctx: Ctx) -> None:
    global _WCTX
    _WCTX = ctx


def _worker_frame(i: int) -> bytes:
    img = render_frame(_WCTX, i / FPS)
    if img.mode != "RGB":
        img = img.convert("RGB")
    return img.tobytes()


def render(script: Script, out: Path, log=print, preview_frames: Path | None = None,
           stall_limit: float = STALL_LIMIT, max_seconds: float | None = None,
           workers: int | None = None) -> Path:
    """Dựng video. Khung được vẽ song song trên nhiều tiến trình; canh treo dừng hẳn nếu
    quá stall_limit giây không ra khung mới, hoặc tổng thời gian vượt max_seconds."""
    import multiprocessing as mp

    w, h = script.size
    layout = make_layout(w, h)
    style = get_style(script.style)
    ctx = Ctx(script, layout, style)
    style.prepare(ctx)
    n = int(round(script.total * FPS))
    if max_seconds is None:
        max_seconds = max(600.0, n * 0.5)  # trần tổng: 0,5 giây/khung
    if workers is None:
        workers = max(1, min(int(os.environ.get("TPS1_WORKERS", 0)) or (os.cpu_count() or 1), 8))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)

    from .tts import write_wav
    tmpdir = Path(tempfile.mkdtemp(prefix="tps1v_"))
    wav = tmpdir / "voice.wav"
    write_wav(wav, script.audio, script.sr)

    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-",
           "-i", str(wav),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
           "-movflags", "+faststart", "-shortest", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    started = time.time()
    reason = None
    pool = None
    sample_at = set()
    if preview_frames:
        preview_frames.mkdir(parents=True, exist_ok=True)
        for sc in script.scenes:
            sample_at.add(int((sc.start + min(sc.dur * 0.7, sc.audio_dur + 0.2)) * FPS))
        sample_at.add(n - int(FPS * 1.0))
    try:
        if workers > 1:
            pool = mp.get_context("fork").Pool(workers, initializer=_worker_init, initargs=(ctx,))
            it = pool.imap(_worker_frame, range(n))  # chunksize 1: giữ được next(timeout)
            get = lambda: it.next(timeout=stall_limit)  # noqa: E731
        else:
            _worker_init(ctx)
            seq = iter(range(n))
            get = lambda: _worker_frame(next(seq))  # noqa: E731
        last_log = 0.0
        for i in range(n):
            if time.time() - started > max_seconds:
                reason = f"vượt trần thời gian dựng {max_seconds:.0f} giây"
                break
            try:
                buf = get()
            except mp.TimeoutError:
                reason = f"không ra khung mới trong {stall_limit:.0f} giây (kẹt ở khung {i})"
                break
            try:
                proc.stdin.write(buf)
            except (BrokenPipeError, ValueError):
                reason = "ffmpeg dừng giữa chừng"
                break
            if i in sample_at:
                Image.frombytes("RGB", (w, h), buf).save(preview_frames / f"frame_{i:05d}.jpg", quality=85)
            if time.time() - last_log > 5:
                last_log = time.time()
                el = time.time() - started
                eta = el / (i + 1) * (n - i - 1)
                log(f"  🎞  {i + 1}/{n} khung ({(i + 1) / n:.0%}), còn ~{eta:.0f}s")
    except KeyboardInterrupt:
        reason = reason or "người dùng dừng"
    finally:
        if pool is not None:
            pool.terminate()
            pool.join()
        if reason:
            proc.kill()
        try:
            proc.stdin.close()
        except Exception:
            pass
        rc = proc.wait()
        for f in tmpdir.iterdir():
            f.unlink()
        tmpdir.rmdir()
    if reason:
        if out.exists():
            out.unlink()
        raise RenderStalled(f"Đã dừng dựng: {reason}")
    if rc != 0:
        raise RuntimeError(f"ffmpeg lỗi (mã {rc})")
    log(f"  ✅ xong {n} khung trong {time.time() - started:.0f}s ({workers} luồng) → {out}")
    return out


def still(script: Script, t: float, path: Path) -> Path:
    """Xuất một khung hình tĩnh (dùng để soát nhanh)."""
    w, h = script.size
    style = get_style(script.style)
    ctx = Ctx(script, make_layout(w, h), style)
    style.prepare(ctx)
    render_frame(ctx, t).save(path)
    return path
