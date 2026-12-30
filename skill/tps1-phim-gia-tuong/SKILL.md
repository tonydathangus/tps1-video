---
name: tps1-phim-gia-tuong
description: Lên kế hoạch và dựng video kiểu "phim tài liệu giả tưởng" 2–6 phút cho Thực Phẩm Số Một (TPS1): tông đen–đỏ–cam, chia chương, một nhân vật, một câu nói sai lầm mở đầu và được viết lại ở cuối, cài kiến thức thực phẩm có nguồn thật. Dùng khi người dùng muốn làm video giống "BẰNG MỌI GIÁ / AI 2027", video kiểu phim khoa học, điện ảnh, kể chuyện, có chương hồi, hoặc nhắc "phim giả tưởng", "kiểu Mai đun lại". Video giải thích ngắn 30–45 giây thì dùng skill tps1-video.
---

# Phim giả tưởng TPS1

Thể loại này kể một kiến thức như một bộ phim ngắn: người xem theo nhân vật, kiến thức đến như một cú lật. Phân tích đầy đủ phim mẫu (nhịp, màu, chữ, bảng cảnh): đọc `references/phan-tich-phim-mau.md` khi cần bắt chước chi tiết hoặc giải thích cho người dùng.

Máy dựng nằm ở kho `tonydathangus/tps1-video`, kiểu `dienanh`. Kịch bản mẫu chạy được: `examples/mai_dun_lai.json`. Không có kho thì vẫn dùng được phần công thức để giao kế hoạch.

## Công thức kịch bản

1. **Mở lạnh (0–25 giây).** Mốc giờ + địa điểm cụ thể + một vật bất thường, chưa giải thích. Rồi phóng quy mô: một → hai → cả vùng, đi kèm số đếm chạy.
2. **Tên phim.** 2–4 chữ, lấy đúng câu nói sai lầm của nhân vật. Nói ngay đây là chuyện giả tưởng, nhưng xuất phát từ điều có thật.
3. **Chương 1, mầm mống.** Lùi thời gian. Nhân vật có tên, có lý do dễ thương cảm. Họ gõ/viết **một câu ngắn** (cảnh `o_lenh`).
4. **Chương 2, cơ chế.** Vì sao câu ấy gây chuyện. Mỗi cơ chế một hình đồ họa (cây nhân đôi, lưới chấm, số đếm).
5. **Chương 3, cú lật.** Cách chữa quen thuộc không có tác dụng. Đây là chỗ đặt **nguồn thật** (cảnh `the_nguon`).
6. **Chương cuối, tháo gỡ.** Đổi sang tông xanh lạnh. Nói cách làm đúng, làm được ngay tối nay.
7. **Vòng về.** Lặp lại đúng câu và mốc giờ mở phim, nhưng hình đã khác. Trở lại `o_lenh`, câu cũ được viết lại, bỏ trống vài dòng cho người xem tự điền. Kết bằng câu hỏi, không hô hào.
8. **Bảng chữ cuối.** Ghi phần nào hư cấu, nguồn kiến thức, công cụ đã dùng.

Phim không có kẻ ác: ai cũng làm điều hợp lý, hậu quả đến từ một câu nói quen miệng. Giữ giọng kể điềm tĩnh, để hình và con số gây sợ.

Độ dài: 2,5–3 phút = 4 chương; 5–6 phút = 6 chương. Bản cắt dọc 60–90 giây lấy mục 1, 2, một cơ chế, cú lật, vòng về.

## Quy trình

1. **Chọn chủ đề** có đủ ba thứ: câu nói quen miệng mà sai, cơ chế nhìn thấy được bằng hình, cách chữa quen thuộc vô tác dụng. Thiếu cú lật thì chủ đề hợp với skill `tps1-video` hơn. Gợi ý: `references/chu-de.md`.
2. **Tìm nguồn trước khi viết.** Mỗi con số cần nguồn chính thống (USDA, WHO, CDC, Bộ Y tế, Viện Dinh dưỡng, TCVN). Ghi rõ đã đọc trang gốc hay mới thấy trích đoạn tìm kiếm. Không có nguồn thì bỏ số hoặc ghi `[cần xác nhận]`.
3. **Viết lời** sau khi đọc skill `tps1-viet-content`. Câu 5–15 tiếng, một cảnh 1–3 câu. Chuyện giả tưởng thì mốc giờ viết bằng chữ ("ba giờ mười bốn phút"); số khoa học viết bằng số và có `source`.
4. **Giao kế hoạch cho duyệt** trước khi dựng bản đầy đủ: ý phim, bảng cảnh (thời gian · lời · hình · chữ), danh sách ảnh cần làm, nguồn, việc cần người dùng quyết.
5. **Làm ảnh nền** vào `assets/dienanh/<tên>.jpg` (bản dọc: `<tên>_doc.jpg`):
   - Vật thể, vi khuẩn, không gian: `python tools/canh3d.py <cảnh> --nhap` thử bố cục, bỏ `--nhap` dựng bản thật (`pip install bpy`; 1–2 phút mỗi ảnh trên 4 CPU, chạy nền). Cảnh mới thì thêm hàm vào `CANH`.
   - Có người: ảnh AI hoặc ảnh chụp, theo khuôn lời nhắc bên dưới. Không dùng mặt người thật khi chưa được phép.
6. **Soát:** `python -m tps1video <file>.json --soat`, mở `out/<tên>_16x9_soat/tong_quan.jpg` và từng khung có chữ. Kiểm chữ đè hình, ảnh có mâu thuẫn lời không (đã nói "không còn nồi nào" thì hình không được có nồi).
7. **Dựng:** `python -m tps1video <file>.json` (chạy nền). Xem lại ảnh tổng quan rồi mới giao.
8. **Lưu:** commit kịch bản và ảnh nền, không commit `out/`.

Lần đọc lời đầu tiên mất vài phút (tải mô hình ~550 MB). Đừng chạy cùng lúc với Blender vì hai bên tranh CPU.

## Các loại cảnh (`visual.loai`)

| `loai` | Dùng để | Khoá |
|---|---|---|
| `anh` (mặc định) | cảnh kể, máy quay tiến chậm | `anh`, `zoom` (`vao`/`ra`), `lop_chu` |
| `ten_phim` | thẻ tên phim | `title`, `subtitle`, `anh` |
| `chuong` | thẻ chương, `text` rỗng, `hold` 2.3 | `so`, `title`, `anh` |
| `o_lenh` | câu nói mầm mống, gõ từng chữ | `title`, `nhan`, `go`, `truong` (dòng trống) |
| `dem` | số đếm lớn | `nhan`, `tu`, `den`, `gap_doi`, `dong_ho` [phút đầu, phút cuối], `phu` |
| `cay` | nhân đôi, lan truyền | `the_he` (≤ 8), `nhan`, `phu` |
| `cham` | tỉ lệ hai phe đổi dần | `trai`, `phai` = `{nhan, tu, den, mau}` |
| `the_nguon` | dẫn nguồn thật | `ma`, `ten`, `tac_gia`, `trich`, `chu` [{`text`, `mau`}] |
| `credits` | bảng chữ cuối, `hold` 5 | `title`, `dong` (đầu dòng `# ` là tiêu đề nhỏ) |

Cảnh nào cũng thêm được `tag` (địa điểm · giờ, góc trái trên), `anh` làm nền, `toi` (0–1), `hold`. Các cảnh `anh` liền nhau dùng chung một ảnh sẽ chạy liền máy quay, không tối màn. `cham` là tỉ lệ thật: chỉ dùng khi con số có nguồn, hoặc ghi rõ là mô phỏng.

## Luật hình

- Khoảng 70% khung là tối. Đỏ = nguy hiểm, cam = điều cần nhớ, trắng ngà = chữ thường, xanh lạnh **chỉ** cho phần tháo gỡ.
- Một cảnh một nguồn sáng, một tiêu điểm. Tên phim, chương, số lớn dùng Anton viết hoa; phụ đề Inter, trọn câu, tối đa hai dòng.
- Không để quá ba cảnh ảnh liền nhau: xen đồ họa để mắt được đổi nhịp.

Khuôn lời nhắc ảnh AI (tiếng Anh cho công cụ tạo ảnh):
> cinematic still, [chủ thể + hành động], modest Vietnamese home kitchen at night, single red-orange practical light, deep black shadows, rim light, shallow depth of field, 35mm, film grain, negative space in lower third, no text, no logo, 16:9

## Rào chắn

- Theo luật claim trong `tps1-viet-content`: không "100%", "tuyệt đối", "chữa bệnh"; không dọa quá mức nguồn cho phép ("có thể", "nên bỏ").
- Tên phim, lời, hình phải là của mình: lấy thể loại, không chép lời hay cảnh của phim mẫu.
- Mô phỏng phải ghi chữ "mô phỏng" ngay trên hình.
- Không quảng cáo TPS1 trong lòng phim; chỉ logo góc và thẻ kết.
