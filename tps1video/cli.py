"""Dòng lệnh: python -m tps1video <kịch bản.json> [tuỳ chọn]"""
from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path

from . import qa, render
from .script import build_timeline, load


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="tps1video", description="Dựng video giải thích TPS1 từ kịch bản JSON")
    ap.add_argument("script", nargs="?", help="file kịch bản .json")
    ap.add_argument("-o", "--out", help="file MP4 đầu ra (mặc định: out/<tên kịch bản>_<tỉ lệ>.mp4)")
    ap.add_argument("--ratio", choices=["9:16", "16:9", "ca-hai"], help="tỉ lệ khung; 'ca-hai' xuất cả hai")
    ap.add_argument("--style", help="ép kiểu video: nguoique | neon | vetay | bantin | dienanh")
    ap.add_argument("--soat", action="store_true", help="chỉ soát kịch bản + xuất vài khung tĩnh, không dựng video")
    ap.add_argument("--khong-kiem-tra", action="store_true", help="bỏ qua lỗi soát kịch bản (không khuyến khích)")
    ap.add_argument("--giong", action="store_true", help="liệt kê các giọng đọc")
    ap.add_argument("--danh-muc", action="store_true", help="liệt kê dáng/đồ vật/mô hình... của từng kiểu")
    a = ap.parse_args(argv)

    if a.giong:
        from . import tts
        print("\n".join(tts.list_voices()))
        return 0
    if a.danh_muc:
        from .styles import ALL, get_style
        for name in ALL:
            st = get_style(name)
            print(f"\n## {name} – {st.label}")
            for k, vals in st.catalog().items():
                print(f"  {k}: {', '.join(vals)}")
        return 0
    if not a.script:
        ap.print_help()
        return 1

    ratios = ["9:16", "16:9"] if a.ratio == "ca-hai" else [a.ratio]
    rc = 0
    for ratio in ratios:
        rc |= run_one(a, ratio)
    return rc


def run_one(a, ratio) -> int:
    script = load(a.script, ratio=ratio, style=a.style)
    print(f"📄 {script.title or Path(a.script).stem} · kiểu {script.style} · {script.ratio} · giọng {script.voice}")
    rep = qa.check_script(script)
    print(rep.text())
    if not rep.ok and not a.khong_kiem_tra:
        print("⛔ Sửa các lỗi ❌ ở trên rồi chạy lại.")
        return 2
    stem = Path(a.script).stem
    tag = script.ratio.replace(":", "x")
    out = Path(a.out) if a.out else Path("out") / f"{stem}_{tag}.mp4"
    if a.out and a.ratio == "ca-hai":
        out = Path(a.out).with_name(f"{Path(a.out).stem}_{tag}.mp4")

    t0 = time.time()
    print("🎙  Đọc lời…")
    build_timeline(script)
    print(f"   tổng {script.total:.1f}s ({time.time() - t0:.0f}s)")

    if a.soat:
        d = out.with_suffix("").parent / f"{out.stem}_soat"
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
        frames = []
        for sc in script.scenes:
            t = sc.start + (min(sc.dur * 0.75, sc.audio_dur + 0.1) if sc.audio_dur else sc.dur * 0.75)
            frames.append(render.still(script, t, d / f"canh_{sc.index + 1:02d}.jpg"))
        sheet = qa.contact_sheet(frames, d / "tong_quan.jpg")
        print(f"🖼  Khung soát: {d}  (tổng quan: {sheet})")
        return 0

    frames_dir = out.parent / f"{out.stem}_khung"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    print("🎬 Dựng hình…")
    try:
        render.render(script, out, preview_frames=frames_dir)
    except render.RenderStalled as e:
        print(f"❌ {e}")
        return 3
    rep2 = qa.check_video(out, script)
    print(rep2.text())
    sheet = qa.contact_sheet(sorted(frames_dir.glob("*.jpg")), out.with_name(f"{out.stem}_tongquan.jpg"))
    shutil.rmtree(frames_dir, ignore_errors=True)
    if sheet:
        print(f"🖼  Ảnh tổng quan: {sheet}")
    print(f"⏱  {time.time() - t0:.0f}s")
    return 0 if rep2.ok else 4


if __name__ == "__main__":
    sys.exit(main())
