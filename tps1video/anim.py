"""Hàm chuyển động dùng chung."""
from __future__ import annotations

import math


def clamp(x: float, a: float = 0.0, b: float = 1.0) -> float:
    return a if x < a else b if x > b else x


def prog(t: float, start: float, dur: float) -> float:
    """Tiến độ 0..1 của một chuyển động bắt đầu lúc start, kéo dài dur giây."""
    if dur <= 0:
        return 1.0 if t >= start else 0.0
    return clamp((t - start) / dur)


def ease_out(x: float) -> float:
    return 1 - (1 - x) ** 3


def ease_in_out(x: float) -> float:
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def back_out(x: float, s: float = 1.70158) -> float:
    x -= 1
    return x * x * ((s + 1) * x + s) + 1


def pop(t: float, start: float, dur: float = 0.35) -> float:
    """Hệ số phóng to kiểu 'bật' 0 → 1 (vượt nhẹ rồi về 1)."""
    p = prog(t, start, dur)
    return back_out(p) if p > 0 else 0.0


def lerp(a: float, b: float, x: float) -> float:
    return a + (b - a) * x


def wobble(t: float, amp: float = 1.0, freq: float = 1.0, phase: float = 0.0) -> float:
    return amp * math.sin(2 * math.pi * freq * t + phase)
