"""Tạo nhạc nền u tối (drone) tự tổng hợp, không vướng bản quyền.

    python tools/nhac_nen.py [--giay 60] [-o assets/dienanh/nhac_nen.wav]
"""
import argparse
import wave

import numpy as np

SR = 48_000


def tao(giay: int) -> np.ndarray:
    t = np.arange(giay * SR) / SR
    rng = np.random.default_rng(4)
    x = np.zeros_like(t)
    # nốt La trầm + quãng năm, mỗi lớp thở theo chu kỳ khớp độ dài để lặp liền mạch
    for f, a in ((55, .5), (82.4, .28), (110, .22), (130.8, .12), (164.8, .06)):
        for lech in (-.15, .15):
            ff = round((f + lech) * giay) / giay
            tho = .6 + .4 * np.sin(2 * np.pi * t * rng.integers(2, 7) / giay + rng.random() * 6)
            x += a * tho * np.sin(2 * np.pi * ff * t + rng.random() * 6)
    # nhịp tim trầm mỗi 4 giây
    for s in np.arange(0, giay - 1, 4.0):
        i = int(s * SR)
        u = np.arange(int(.9 * SR)) / SR
        x[i:i + len(u)] += .8 * np.sin(2 * np.pi * (46 * u + 3 * (1 - np.exp(-u * 18)))) * np.exp(-u * 6) * np.minimum(u * 200, 1)
    return (x / np.abs(x).max() * .8).astype(np.float32)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--giay", type=int, default=60)
    ap.add_argument("-o", default="assets/dienanh/nhac_nen.wav")
    a = ap.parse_args()
    with wave.open(a.o, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((tao(a.giay) * 32767).astype("<i2").tobytes())
    print("✅", a.o)
