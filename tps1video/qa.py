"""Kiểm tra kịch bản trước khi dựng và kiểm tra file video sau khi dựng."""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from . import brand, loudness
from .script import RATIOS, STYLES, Script, plain, split_cues
from .styles import get_style

# Luật claim TPS1 (theo skill tps1-viet-content) + luật quảng cáo thực phẩm.
BANNED = [
    (r"\b10 năm kinh nghiệm\b", "TPS1 thành lập 2017, không dùng '10 năm kinh nghiệm'"),
    (r"100\s?%", "không cam kết tuyệt đối '100%'"),
    (r"\btuyệt đối\b", "không cam kết tuyệt đối"),
    (r"\b(ISO|HACCP)\b", "chỉ nhắc ISO/HACCP khi đã có chứng từ (ghi nguồn)"),
    (r"\b(chữa|điều trị|trị dứt|đặc trị)\b", "thực phẩm không được nói chữa/trị bệnh"),
    (r"\b(phòng ngừa|ngăn ngừa) (ung thư|tiểu đường|bệnh)", "không claim phòng bệnh cho thực phẩm"),
    (r"\b(tốt nhất|số 1 thị trường|hàng đầu Việt Nam|duy nhất)\b", "không dùng so sánh tuyệt đối khi không có nguồn"),
    (r"\b(nhiều chuyên gia cho rằng|nghiên cứu chỉ ra|khoa học chứng minh)\b", "mượn uy tín mơ hồ: nêu nguồn thật hoặc bỏ"),
]
NUM_RE = re.compile(r"\d")
MAX_WORDS_SCENE = 45


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def text(self) -> str:
        out = []
        for e in self.errors:
            out.append(f"❌ {e}")
        for w in self.warnings:
            out.append(f"⚠️  {w}")
        for n in self.notes:
            out.append(f"ℹ️  {n}")
        if not out:
            out.append("✅ Kịch bản ổn")
        return "\n".join(out)


def check_script(script: Script) -> Report:
    r = Report()
    if not script.scenes:
        r.errors.append("kịch bản không có cảnh nào")
        return r
    words_total = 0
    for sc in script.scenes:
        tag = f"cảnh {sc.index + 1}"
        txt = plain(sc.text)
        words = len(txt.split())
        words_total += words
        if not txt and not sc.visual.get("title_card"):
            r.warnings.append(f"{tag}: không có lời đọc")
        if words > MAX_WORDS_SCENE:
            r.warnings.append(f"{tag}: lời đọc dài ({words} tiếng) – nên tách cảnh (tối đa ~{MAX_WORDS_SCENE})")
        if sc.text.count("**") % 2:
            r.errors.append(f"{tag}: dấu nhấn ** bị lẻ")
        for pat, why in BANNED:
            if re.search(pat, txt, flags=re.IGNORECASE):
                r.errors.append(f"{tag}: '{re.search(pat, txt, flags=re.IGNORECASE).group(0)}' – {why}")
        vis_text = json.dumps(sc.visual, ensure_ascii=False)
        for pat, why in BANNED:
            m = re.search(pat, vis_text, flags=re.IGNORECASE)
            if m:
                r.errors.append(f"{tag} (chữ trên hình): '{m.group(0)}' – {why}")
        has_num = NUM_RE.search(txt) or sc.style == "bantin" and sc.visual.get("type") not in (None, "tieu_de", "danh_sach")
        if has_num and not sc.source:
            r.errors.append(f"{tag}: có số liệu nhưng chưa ghi nguồn (thêm \"source\")")
        if sc.source and sc.source not in script.sources:
            r.errors.append(f"{tag}: nguồn '{sc.source}' chưa khai báo trong \"sources\"")
        try:
            st = get_style(sc.style)
        except ValueError as e:
            r.errors.append(f"{tag}: {e}")
            continue
        for e in st.validate(sc.visual):
            r.errors.append(f"{tag}: {e}")
        for cue in split_cues(sc.text):
            if len(plain(cue)) > 60:
                r.warnings.append(f"{tag}: cụm phụ đề dài: “{plain(cue)[:40]}…”")
    if not brand.has_logo():
        r.warnings.append("thiếu file assets/logo.png – video sẽ dùng logo chữ thay thế, không phải logo thật")
    for sid, s in script.sources.items():
        if not s.get("name"):
            r.errors.append(f"nguồn '{sid}' thiếu tên")
        if not s.get("url") and not s.get("note"):
            r.warnings.append(f"nguồn '{sid}' chưa có link hoặc ghi chú để kiểm chứng")
    est = words_total / 3.6 + len(script.scenes) * 0.4 + 3
    r.notes.append(f"{len(script.scenes)} cảnh, {words_total} tiếng, dự kiến ~{est:.0f} giây")
    if script.ratio == "9:16" and est > 90:
        r.warnings.append("video dọc dài hơn 90 giây – Reels/Shorts nên ngắn hơn")
    return r


def probe(path: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "stream=codec_type,codec_name,width,height,r_frame_rate:format=duration",
                          "-of", "json", str(path)], capture_output=True, text=True)
    return json.loads(out.stdout or "{}")


def check_video(path: Path, script: Script) -> Report:
    r = Report()
    if not path.exists() or path.stat().st_size < 10_000:
        r.errors.append("không có file video hoặc file quá nhỏ")
        return r
    info = probe(path)
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not v:
        r.errors.append("không có luồng hình")
    elif (v["width"], v["height"]) != RATIOS[script.ratio]:
        r.errors.append(f"sai kích thước {v['width']}x{v['height']}")
    if not a:
        r.errors.append("không có tiếng")
    dur = float(info.get("format", {}).get("duration", 0))
    if abs(dur - script.total) > 0.5:
        r.warnings.append(f"thời lượng {dur:.1f}s lệch so với dự kiến {script.total:.1f}s")
    # kiểm tra âm lượng
    sound = ""
    if a:
        lufs, peak = loudness.measure(path)
        sound = f", {lufs:.1f} LUFS"
        if lufs < -40:
            r.errors.append(f"tiếng quá nhỏ hoặc câm ({lufs:.1f} LUFS)")
        elif abs(lufs - loudness.TARGET_LUFS) > loudness.TOLERANCE:
            r.warnings.append(f"âm lượng {lufs:.1f} LUFS, lệch chuẩn {loudness.TARGET_LUFS:.0f} LUFS")
        if peak > loudness.MAX_PEAK:
            r.warnings.append(f"đỉnh tiếng {peak:.1f} dBTP, dễ bị rè (nên ≤ {loudness.MAX_PEAK:.0f})")
    r.notes.append(f"{path.name}: {v['width']}x{v['height']}, {dur:.1f}s, {path.stat().st_size / 1e6:.1f} MB{sound}"
                   if v else path.name)
    return r


def contact_sheet(frames: list[Path], out: Path, cols: int = 4) -> Path | None:
    """Ghép các khung mẫu thành một ảnh để soát nhanh."""
    from PIL import Image

    frames = sorted(frames)
    if not frames:
        return None
    ims = [Image.open(f) for f in frames]
    w, h = ims[0].size
    tw = 360 if h > w else 480
    th = int(h * tw / w)
    rows = -(-len(ims) // cols)
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * 8, rows * th + (rows + 1) * 8), (40, 40, 40))
    for i, im in enumerate(ims):
        r_, c = divmod(i, cols)
        sheet.paste(im.resize((tw, th)), (8 + c * (tw + 8), 8 + r_ * (th + 8)))
    sheet.save(out, quality=85)
    return out
