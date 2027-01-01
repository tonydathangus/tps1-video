"""Đo và chỉnh âm lượng về chuẩn đăng mạng xã hội (-14 LUFS)."""
from __future__ import annotations

import json
import math
import re
import subprocess
from pathlib import Path

TARGET_LUFS = -14.0
LIMIT_DB = -2.0      # trần đỉnh khi chỉnh, chừa chỗ cho AAC
MAX_PEAK = -1.0      # đỉnh thật tối đa của file giao
TOLERANCE = 1.0


def measure(path: Path) -> tuple[float, float]:
    """Trả (độ lớn LUFS, đỉnh thật dBTP); -inf nếu câm."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(path), "-vn",
                        "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\}", p.stderr)
    if p.returncode or not m:
        raise RuntimeError(f"không đo được âm lượng: {p.stderr[-300:]}")
    d = json.loads(m.group(0))
    return float(d["input_i"]), float(d["input_tp"])


def normalize(src: Path, dst: Path) -> bool:
    """Tăng/giảm đều cả bài về TARGET_LUFS, chỉ hãm các đỉnh vượt trần.
    Trả False (không tạo dst) nếu tiếng câm."""
    level, _ = measure(src)
    if not math.isfinite(level):
        return False
    gain = 0.0
    for _ in range(3):  # hãm đỉnh làm nhỏ đi chút ít → đo lại và bù
        gain += TARGET_LUFS - level
        # hãm ở 192 kHz để bắt cả đỉnh nằm giữa hai mẫu
        af = (f"volume={gain:.2f}dB,aresample=192000,"
              f"alimiter=limit={10 ** (LIMIT_DB / 20):.4f}:level=disabled:attack=5:release=50,aresample=48000")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-nostdin", "-i", str(src),
                        "-af", af, "-c:a", "pcm_s16le", str(dst)], check=True)
        level, _ = measure(dst)
        if abs(level - TARGET_LUFS) <= 0.3:
            break
    return True
