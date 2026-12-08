"""Hiệu ứng âm thanh tự tổng hợp (không cần file): 'vút' khi chuyển cảnh, 'pop' khi thẻ/khoanh hiện."""
from __future__ import annotations

import numpy as np


def whoosh(sr: int, dur: float = 0.45) -> np.ndarray:
    n = int(sr * dur)
    rng = np.random.default_rng(7)
    noise = rng.standard_normal(n).astype(np.float32)
    # lọc thông thấp đơn giản với tần số cắt quét lên rồi xuống
    t = np.linspace(0, 1, n, dtype=np.float32)
    cut = 0.02 + 0.25 * np.sin(np.pi * t) ** 2
    out = np.zeros(n, np.float32)
    y = 0.0
    for i in range(n):
        y += cut[i] * (noise[i] - y)
        out[i] = y
    env = np.sin(np.pi * t) ** 2
    out *= env
    return out / (np.abs(out).max() + 1e-6)


def pop(sr: int, dur: float = 0.12, f0: float = 900.0) -> np.ndarray:
    n = int(sr * dur)
    t = np.arange(n, dtype=np.float32) / sr
    f = f0 * (1 + 0.6 * np.exp(-t * 40))
    ph = 2 * np.pi * np.cumsum(f) / sr
    env = np.exp(-t * 38) * np.minimum(1, t * 800)
    return (np.sin(ph) * env).astype(np.float32)


def _add(audio, clip, at, sr, gain):
    i = int(at * sr)
    if i < 0 or i >= len(audio):
        return
    j = min(len(audio), i + len(clip))
    audio[i:j] += clip[: j - i] * gain


def apply(script) -> np.ndarray:
    from .styles.anhthat import _marks, chip_times
    sr = script.sr
    audio = script.audio.copy()
    w = whoosh(sr)
    p = pop(sr)
    for sc in script.scenes:
        if sc.index > 0:
            _add(audio, w, sc.start - 0.2, sr, 0.10)
        for k, ct in enumerate(chip_times(sc)):
            _add(audio, pop(sr, f0=850 + 120 * k), sc.start + ct, sr, 0.16)
        for m in _marks(sc.visual):
            _add(audio, p, sc.start + float(m.get("t", 0.6)), sr, 0.12)
    last = script.scenes[-1]
    _add(audio, w, last.start + last.dur - 0.2, sr, 0.10)
    peak = np.abs(audio).max()
    if peak > 0.98:
        audio *= 0.98 / peak
    return audio
