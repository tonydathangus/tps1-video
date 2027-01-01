"""Giọng đọc tiếng Việt bằng VieNeu-TTS (chạy CPU, miễn phí), có bộ đệm theo câu."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import wave
from pathlib import Path

import numpy as np

CACHE_DIR = Path(os.environ.get("TPS1_TTS_CACHE", Path.home() / ".cache" / "tps1-video" / "tts"))
DEFAULT_VOICE = "Ngọc Huyền"
SAMPLE_RATE = 48_000

_engine = None


def _get_engine():
    global _engine
    if _engine is None:
        from vieneu import Vieneu  # nhập muộn: chỉ cần khi thật sự đọc

        _materialize_hf_cache()
        try:
            _engine = Vieneu()
        except Exception:
            # Máy mới (hoặc mô hình vừa có bản mới): file chỉ được tải về trong Vieneu(),
            # nên symlink xuất hiện sau bước xử lý ở trên. Xử lý lại rồi thử đúng một lần nữa.
            if not _materialize_hf_cache():
                raise
            _engine = Vieneu()
    return _engine


def _materialize_hf_cache() -> int:
    """onnxruntime bản mới từ chối file .data nằm sau symlink của bộ đệm HuggingFace.
    Thay symlink trong snapshots bằng file thật; trả về số file đã thay."""
    from huggingface_hub.constants import HF_HUB_CACHE

    done = 0
    for repo in ("models--pnnbao-ump--VieNeu-TTS-v3-Turbo",
                 "models--OpenMOSS-Team--MOSS-Audio-Tokenizer-Nano-ONNX"):
        for p in list((Path(HF_HUB_CACHE) / repo / "snapshots").rglob("*")):
            if not p.is_symlink() or not p.exists():
                continue
            tmp = p.with_name(f"{p.name}.{os.getpid()}.tmp")
            try:
                os.link(p.resolve(), tmp)  # liên kết cứng: không tốn thêm đĩa
            except OSError:
                shutil.copyfile(p, tmp)
            os.replace(tmp, p)  # đổi một lần, bị ngắt giữa chừng cũng không hỏng file
            done += 1
    return done


def list_voices() -> list[str]:
    return [name for _, name in _get_engine().list_preset_voices()]


def _key(text: str, voice: str, speed: float) -> str:
    h = hashlib.sha1(json.dumps([text, voice, round(speed, 3), "v3turbo"]).encode()).hexdigest()
    return h[:20]


def synth(text: str, voice: str = DEFAULT_VOICE, speed: float = 1.0) -> tuple[np.ndarray, int]:
    """Đọc một đoạn, trả (mẫu float32 mono, sample_rate). Có đệm trên đĩa."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / f"{_key(text, voice, speed)}.wav"
    if path.exists():
        return read_wav(path)
    eng = _get_engine()
    names = [n for _, n in eng.list_preset_voices()]
    if voice not in names:
        raise ValueError(f"Không có giọng '{voice}'. Các giọng: {', '.join(names)}")
    audio = eng.infer(text, voice=voice)
    audio = np.asarray(audio, dtype=np.float32).reshape(-1)
    sr = getattr(eng, "sample_rate", SAMPLE_RATE)
    if abs(speed - 1.0) > 1e-3:
        audio = _tempo(audio, sr, speed)
    audio = _trim_silence(audio, sr)
    write_wav(path, audio, sr)
    return audio, sr


def _tempo(audio: np.ndarray, sr: int, speed: float) -> np.ndarray:
    """Đổi tốc độ đọc, giữ cao độ (dùng librosa có sẵn theo VieNeu)."""
    import librosa

    return librosa.effects.time_stretch(audio, rate=speed).astype(np.float32)


def _trim_silence(audio: np.ndarray, sr: int, thresh: float = 0.01, keep: float = 0.06) -> np.ndarray:
    idx = np.where(np.abs(audio) > thresh)[0]
    if len(idx) == 0:
        return audio
    pad = int(keep * sr)
    return audio[max(0, idx[0] - pad): min(len(audio), idx[-1] + pad)]


def write_wav(path: Path, audio: np.ndarray, sr: int) -> None:
    a = np.clip(audio, -1, 1)
    pcm = (a * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as w:
        sr = w.getframerate()
        data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32767
        if w.getnchannels() == 2:
            data = data.reshape(-1, 2).mean(axis=1)
    return data, sr
