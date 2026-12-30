# tps1-video

Ứng dụng dựng video giải thích tự động cho **Thực Phẩm Số Một (TPS1)**: viết kịch bản JSON → giọng đọc tiếng Việt (VieNeu-TTS, miễn phí, chạy CPU) → hình động + phụ đề → MP4 dọc 9:16 hoặc ngang 16:9.

## Năm kiểu video

| Kiểu | `style` | Hợp với |
|---|---|---|
| Người que | `nguoique` | hỏi đáp, tình huống đời thường, mẹo bếp |
| 3D Neon | `neon` | cơ chế khoa học, "vì sao", cơ thể, phân tử |
| Vẽ tay | `vetay` | hướng dẫn từng bước, quy trình |
| Bản tin | `bantin` | số liệu, thống kê, so sánh |
| Điện ảnh | `dienanh` | phim giả tưởng 2–6 phút, có nhân vật và chương hồi |

Một video có thể trộn kiểu: thêm `"style"` vào từng cảnh. Riêng Điện ảnh dùng cho cả video, không trộn.

## Cài đặt

```bash
pip install -r requirements.txt        # vieneu, numpy, pillow
# cần ffmpeg / ffprobe trong PATH
```

Lần đọc đầu tiên VieNeu tải mô hình (~550 MB) từ HuggingFace, cần mở mạng tới `huggingface.co` và `us.aws.cdn.hf.co`.

## Dùng

```bash
python -m tps1video examples/ra_dong_thit.json              # dựng video → out/ra_dong_thit_9x16.mp4
python -m tps1video examples/say_xe.json --ratio 16:9        # khung ngang
python -m tps1video examples/say_xe.json --ratio ca-hai      # xuất cả 9:16 và 16:9
python -m tps1video examples/tu_lanh.json --soat             # chỉ soát kịch bản + ảnh tĩnh từng cảnh (nhanh)
python -m tps1video --giong                                  # 25 giọng đọc
python -m tps1video --danh-muc                               # dáng, đồ vật, mô hình, hình vẽ… dùng được
```

Mỗi lần dựng, máy sẽ:
1. **Soát kịch bản**: luật claim TPS1 (không "100%", "tuyệt đối", "chữa bệnh", "10 năm kinh nghiệm", ISO/HACCP chưa có chứng từ, mượn uy tín mơ hồ…); cảnh có số liệu phải có `source`; tên dáng/đồ vật/mô hình phải có trong danh mục. Có lỗi ❌ thì dừng.
2. **Đọc lời** từng cảnh (có bộ đệm, đọc lại không tốn thời gian).
3. **Dựng hình** song song theo số CPU. **Canh treo**: 60 giây không ra khung mới thì dừng hẳn, đóng hết tiến trình, xoá file dở.
4. **Kiểm tra file**: kích thước, có tiếng, thời lượng; xuất `*_tongquan.jpg` gồm một khung mỗi cảnh để xem nhanh.

Tốc độ đo trên 4 CPU: Bản tin ~45 khung/giây, Neon/Người que/Vẽ tay ~10–13 khung/giây (video 30 giây mất khoảng 25–90 giây).

## Kịch bản

```json
{
  "title": "Rã đông thịt sao cho đúng?",
  "style": "nguoique",
  "ratio": "9:16",
  "voice": "Ngọc Huyền",
  "speed": 1.0,
  "music": "nhac_nen.mp3",
  "sources": [{"id": "usda", "name": "USDA FSIS – The Big Thaw", "url": "https://…"}],
  "scenes": [
    {"text": "Lời đọc. Dùng **dấu nhấn** để tô cam chữ trên phụ đề.",
     "source": "usda",
     "visual": { … tuỳ kiểu … }}
  ],
  "outro": {"cta": "Theo dõi Thực Phẩm Số Một…", "sub": "dòng phụ (tuỳ chọn)"}
}
```

`music` (tuỳ chọn) được trộn nhỏ và tự hạ khi có lời đọc.

### Khoá chung cho mọi kiểu
- `title`: tiêu đề cảnh ở đầu khung hình
- `title_card: true` + `kicker` ("HOÁ RA", "SỐ LIỆU"…) + `title` + `subtitle`: cảnh mở đầu chữ lớn
- `hold`: giữ cảnh thêm N giây sau lời đọc

### Người que (`nguoique`)
`pose`, `face`, `props` (≤ 6), `bubble` (bóng thoại), `board` (bảng viết, chữ hiện dần), `hat` (`dau_bep`, `non`), `shirt` (`xanh`, `cam`, `trang`), `char2` (nhân vật thứ hai, cùng các khoá trên). Với dáng `cam_do`, đồ vật đầu tiên nằm trên tay nhân vật.

### 3D Neon (`neon`)
Một mô hình: `model`, `color`, `label`, `spin`, `scale`, `pulse`, `yaw`, `tilt`. Nhiều mô hình: `models: [{…}, …]` (≤ 4). Thêm `callouts` (≤ 4 chú thích quanh mô hình), `big` + `big_sub` (chữ số lớn phát sáng).

### Vẽ tay (`vetay`)
`draw` (≤ 6 hình, vẽ lần lượt), `labels` (chữ dưới từng hình), `write` (dòng chữ viết tay), `connect: true` (mũi tên nối các hình). Muốn dùng ảnh bàn tay thật: đặt `assets/hand.png` (nền trong suốt, đầu bút ở góc dưới-trái).

### Bản tin (`bantin`)
`type` là một trong:
- `so_lon`: `value`, `prefix`, `suffix`, `decimals`, `label`. Số đếm dần lên.
- `cot` / `thanh` / `duong`: `data: [{"label", "value"}]`, `unit`, `highlight` (chỉ số cột tô cam)
- `vanh_khuyen`: `value` + `total` + `label`, hoặc `data` nhiều phần
- `bang`: `columns`, `rows`, `highlight_row`
- `so_sanh`: `left` / `right` = `{value, suffix, label, highlight}`, `vs`
- `danh_sach`: `items`

Thêm `note` để ghi chú nhỏ dưới thẻ.

### Điện ảnh (`dienanh`)
Mỗi cảnh có `loai`: `anh`, `ten_phim`, `chuong`, `o_lenh`, `dem`, `cay`, `cham`, `the_nguon`, `credits`. Bảng khoá đầy đủ và công thức kể chuyện: `skill/tps1-phim-gia-tuong/SKILL.md`. Mẫu: `examples/mai_dun_lai.json`.
- Ảnh nền đặt trong `assets/dienanh/`. Dựng cảnh 3D bằng Blender: `pip install bpy`, rồi `python tools/canh3d.py noi --nhap`.
- Nhạc nền tự tổng hợp: `python tools/nhac_nen.py`.

## Logo

Đặt logo thật vào `assets/logo.png` (và `assets/logo-dark.png` cho nền tối) là máy tự dùng. Chưa có file thì máy vẽ logo chữ "TPS①" thay thế.

## Skill cho Claude

`skill/tps1-phim-gia-tuong/SKILL.md`: lên kế hoạch và dựng phim giả tưởng có chương hồi.

`skill/tps1-video/SKILL.md`: quy trình để Claude tự chọn kiểu, viết lời theo giọng TPS1, kiểm nguồn số liệu, soát, dựng và xem lại khung hình.

## Cấu trúc

```
tps1video/
  cli.py        dòng lệnh
  script.py     đọc kịch bản, dòng thời gian, chia phụ đề
  tts.py        VieNeu-TTS + bộ đệm
  render.py     vẽ khung, ffmpeg, dựng song song, canh treo
  qa.py         soát kịch bản, kiểm tra video, ảnh tổng quan
  brand.py      màu, phông Inter, logo
  styles/       nguoique, neon, vetay, bantin, dienanh
  props.py      đồ vật cho Người que
  meshes.py     mô hình 3D cho Neon
  sketches.py   hình nét cho Vẽ tay
tools/          cảnh 3D Blender, nhạc nền
examples/       kịch bản mẫu
```
