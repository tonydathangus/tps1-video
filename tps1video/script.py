"""Đọc kịch bản JSON và dựng dòng thời gian (âm thanh + mốc cảnh + phụ đề)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

STYLES = ("nguoique", "neon", "vetay", "bantin", "dienanh")
STYLE_ALIASES = {
    "stickman": "nguoique", "nguoi-que": "nguoique", "người que": "nguoique",
    "neon3d": "neon", "3d": "neon", "3d-neon": "neon",
    "handdrawn": "vetay", "ve-tay": "vetay", "vẽ tay": "vetay",
    "news": "bantin", "ban-tin": "bantin", "bản tin": "bantin", "data": "bantin",
    "dien-anh": "dienanh", "điện ảnh": "dienanh", "cinematic": "dienanh",
}
RATIOS = {"9:16": (1080, 1920), "16:9": (1920, 1080)}

LEAD_IN = 0.5      # im lặng đầu video
GAP = 0.35         # nghỉ giữa các cảnh
OUTRO = 2.6        # thẻ kết thúc
MIN_SCENE = 1.6


def plain(text: str) -> str:
    """Bỏ dấu nhấn **...** để đưa vào giọng đọc."""
    return text.replace("**", "")


@dataclass
class Cue:
    start: float
    end: float
    text: str            # có thể chứa **nhấn**


@dataclass
class Scene:
    index: int
    text: str
    visual: dict
    source: str | None
    start: float = 0.0
    dur: float = 0.0
    audio_dur: float = 0.0
    cues: list[Cue] = field(default_factory=list)
    style: str = ""


@dataclass
class Script:
    title: str
    style: str
    ratio: str
    voice: str
    speed: float
    scenes: list[Scene]
    sources: dict[str, dict]
    outro: dict
    music: str | None
    raw: dict
    path: Path | None = None
    audio: np.ndarray | None = None
    sr: int = 48_000
    total: float = 0.0

    @property
    def size(self) -> tuple[int, int]:
        return RATIOS[self.ratio]


def norm_style(s: str) -> str:
    s = (s or "").strip().lower()
    s = STYLE_ALIASES.get(s, s)
    if s not in STYLES:
        raise ValueError(f"Kiểu video '{s}' không có. Chọn một trong: {', '.join(STYLES)}")
    return s


def load(path: str | Path, ratio: str | None = None, style: str | None = None) -> Script:
    p = Path(path)
    raw = json.loads(p.read_text(encoding="utf-8"))
    st = norm_style(style or raw.get("style", ""))
    r = ratio or raw.get("ratio", "9:16")
    if r not in RATIOS:
        raise ValueError(f"Tỉ lệ '{r}' không hỗ trợ. Dùng 9:16 hoặc 16:9")
    sources = {s["id"]: s for s in raw.get("sources", []) if "id" in s}
    scenes = []
    for i, sc in enumerate(raw.get("scenes", [])):
        scenes.append(Scene(index=i, text=sc.get("text", "").strip(), visual=sc.get("visual", {}) or {},
                            source=sc.get("source"), style=norm_style(sc["style"]) if sc.get("style") else st))
    return Script(title=raw.get("title", ""), style=st, ratio=r, voice=raw.get("voice", "Ngọc Huyền"),
                  speed=float(raw.get("speed", 1.0)), scenes=scenes, sources=sources,
                  outro=raw.get("outro", {}) or {}, music=raw.get("music"), raw=raw, path=p)


# ---------- phụ đề ----------

_PUNCT_WEIGHT = {",": 2.0, ";": 3.0, ":": 3.0, ".": 4.0, "!": 4.0, "?": 4.0, "…": 4.0}


def split_cues(text: str, max_words: int = 7) -> list[str]:
    """Chia lời đọc thành các cụm phụ đề ngắn, ưu tiên ngắt ở dấu câu."""
    parts = re.split(r"(?<=[,.;:!?…])\s+", text.strip())
    out: list[str] = []
    for part in parts:
        words = part.split()
        if not words:
            continue
        n = len(words)
        if n <= max_words + 2:
            out.append(part)
            continue
        chunks = -(-n // max_words)
        size = -(-n // chunks)
        for k in range(0, n, size):
            out.append(" ".join(words[k:k + size]))
    # không để ** bị cắt đôi giữa hai cụm
    fixed, carry = [], False
    for c in out:
        if carry:
            c = "**" + c
        cnt = c.count("**")
        carry = cnt % 2 == 1
        if carry:
            c = c + "**"
        fixed.append(c)
    return fixed


def _weight(chunk: str) -> float:
    s = plain(chunk)
    syl = len(s.split())
    w = syl + 0.15 * len(s)
    if s and s[-1] in _PUNCT_WEIGHT:
        w += _PUNCT_WEIGHT[s[-1]] * 0.4
    return max(w, 1.0)


def split_sentences(text: str) -> list[str]:
    """Phụ đề kiểu phim: mỗi cụm là trọn một câu."""
    return [s for s in re.split(r"(?<=[.!?…”])\s+", text.strip()) if s]


def make_cues(text: str, start: float, audio_dur: float, ca_cau: bool = False) -> list[Cue]:
    chunks = split_sentences(text) if ca_cau else split_cues(text)
    if not chunks:
        return []
    weights = [_weight(c) for c in chunks]
    tot = sum(weights)
    cues, t = [], start
    for c, w in zip(chunks, weights):
        d = audio_dur * w / tot
        cues.append(Cue(t, t + d, c))
        t += d
    return cues


# ---------- dòng thời gian ----------

def build_timeline(script: Script, synth=None, log=print) -> Script:
    """Đọc từng cảnh, ghép âm thanh, tính mốc thời gian. synth(text, voice, speed)->(audio, sr)."""
    if synth is None:
        from . import tts
        synth = tts.synth
    sr = 48_000
    pieces: list[np.ndarray] = []
    t = LEAD_IN
    pieces.append(np.zeros(int(LEAD_IN * sr), np.float32))
    for sc in script.scenes:
        log(f"  🎙  cảnh {sc.index + 1}/{len(script.scenes)}: {plain(sc.text)[:60]}")
        if sc.text:
            a, asr = synth(plain(sc.text), script.voice, script.speed)
            if asr != sr:
                import soxr
                a = soxr.resample(a, asr, sr).astype(np.float32)
        else:
            a = np.zeros(0, np.float32)
        sc.audio_dur = len(a) / sr
        hold = float(sc.visual.get("hold", 0))
        sc.dur = max(MIN_SCENE, sc.audio_dur + GAP + hold)
        sc.start = t
        sc.cues = make_cues(sc.text, t, sc.audio_dur, script.style == "dienanh") if sc.text else []
        seg = np.zeros(int(round(sc.dur * sr)), np.float32)
        seg[:len(a)] = a[:len(seg)]
        pieces.append(seg)
        t += sc.dur
    pieces.append(np.zeros(int(OUTRO * sr), np.float32))
    script.audio = np.concatenate(pieces)
    script.sr = sr
    script.total = len(script.audio) / sr
    if script.music:
        script.audio = _mix_music(script, Path(script.music))
    return script


def _moving_avg(x: np.ndarray, k: int) -> np.ndarray:
    """Trung bình trượt, bằng np.convolve(x, ones(k)/k, "same") nhưng tính tuyến tính."""
    c = np.concatenate([[0.0], np.cumsum(x, dtype=np.float64)])
    i = np.arange(len(x)) + (k - 1) // 2 + 1
    return (c[np.clip(i, 0, len(x))] - c[np.clip(i - k, 0, len(x))]) / k


def _mix_music(script: Script, path: Path) -> np.ndarray:
    """Trộn nhạc nền nhỏ (-20 dB), tự hạ thêm khi có lời đọc."""
    if script.path and not path.is_absolute():
        path = script.path.parent / path
    import librosa

    m, _ = librosa.load(str(path), sr=script.sr, mono=True)
    n = len(script.audio)
    if len(m) < n:
        m = np.tile(m, n // max(len(m), 1) + 1)
    m = m[:n] * 0.1
    env = np.abs(script.audio)
    k = int(0.3 * script.sr)
    env = _moving_avg(env, k)
    duck = 1.0 - 0.6 * np.clip(env / 0.02, 0, 1)
    fade = np.ones(n, np.float32)
    f = int(1.5 * script.sr)
    fade[-f:] = np.linspace(1, 0, f)
    return np.clip(script.audio + m * duck * fade, -1, 1).astype(np.float32)
