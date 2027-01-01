---
name: tps1-video
description: Làm video giải thích ngắn (kiểu "HOÁ RA…") cho Thực Phẩm Số Một (TPS1) bằng ứng dụng tps1-video – từ chủ đề tới file MP4 có giọng đọc tiếng Việt, phụ đề, logo. Dùng khi người dùng nhờ làm video, clip, reels, shorts, TikTok giải thích/khoa học/mẹo bếp/số liệu cho TPS1, hoặc nhờ sửa, dựng lại một kịch bản video TPS1.
---

# Làm video TPS1

Ứng dụng nằm ở kho `tonydathangus/tps1-video`. Chạy từ thư mục gốc của kho: `python -m tps1video …`. Xem README để biết đầy đủ các khoá trong kịch bản.

## Quy trình

1. **Chốt đề bài.** Chủ đề, người xem, độ dài (mặc định 30–45 giây, 6–9 cảnh), tỉ lệ (mặc định 9:16; cần YouTube/web thì thêm 16:9 bằng `--ratio ca-hai`). Thiếu thì tự chọn mặc định hợp lý và nói ra, không hỏi dồn.

2. **Chọn kiểu** theo nội dung chính:
   - Có số liệu, thống kê, so sánh → `bantin`
   - Giải thích cơ chế, "vì sao", bên trong cơ thể, phân tử → `neon`
   - Hướng dẫn từng bước, quy trình, mẹo làm → `vetay`
   - Tình huống đời thường, hỏi đáp, ngộ nhận phổ biến → `nguoique`
   Được trộn kiểu theo cảnh (`"style"` trong cảnh), nhưng một video không nên quá hai kiểu.

3. **Tìm nguồn trước khi viết số liệu.** Mỗi con số, nhiệt độ, tỉ lệ, mốc thời gian phải lấy từ nguồn thật (WHO, FAO, UNEP, USDA, NHS, Bộ Y tế, Viện Dinh dưỡng, TCVN…) và khai báo trong `sources` (`id`, `name`, `url`). Không tìm được nguồn thì bỏ số hoặc ghi `[cần xác nhận]` để người dùng kiểm, **không bịa**.

4. **Viết lời đọc.** Đọc skill `tps1-viet-content` trước rồi viết theo giọng TPS1: tự nhiên như người Việt nói, xưng "anh chị", câu ngắn (mỗi cảnh 10–35 tiếng), không văn dịch, không khẩu hiệu ba nhịp. Mở bằng câu hỏi hoặc ngộ nhận, chốt bằng một mẹo dùng được ngay. Nhấn 1–3 chữ quan trọng bằng `**…**`. Viết số theo cách đọc tự nhiên ("4 độ C", "1,05 tỉ tấn").
   Luật claim (máy cũng soát): không "100%", "tuyệt đối", "chữa/trị/phòng bệnh", "tốt nhất/duy nhất/số 1 thị trường", "10 năm kinh nghiệm" (TPS1 thành lập 2017), không ISO/HACCP khi chưa có chứng từ, không "nghiên cứu chỉ ra" mà không nêu nguồn.

5. **Viết kịch bản JSON** vào `examples/<ten_khong_dau>.json` (hoặc thư mục người dùng chỉ định). Cảnh 1 thường là `title_card` (kicker "HOÁ RA" hoặc "SỐ LIỆU"). Chọn dáng, đồ vật, mô hình, hình vẽ **chỉ trong danh mục**: chạy `python -m tps1video --danh-muc`. Giọng: `python -m tps1video --giong` (mặc định "Ngọc Huyền"; nam kể chuyện: "Thiện Minh"; tin tức: "Mai Anh").

6. **Soát nhanh:** `python -m tps1video <file>.json --soat`. Sửa hết lỗi ❌, cân nhắc các cảnh báo ⚠️. Mở `out/<tên>_9x16_soat/tong_quan.jpg` và tự nhìn: chữ có tràn, đè nhau không; hình có khớp lời không; tiêu đề có quá dài không.

7. **Dựng:** `python -m tps1video <file>.json [--ratio ca-hai]`. Máy tự dừng nếu 60 giây không ra khung mới. Nếu bị dừng, **không chạy lại y nguyên**: tìm cảnh gây kẹt (xem số khung trong thông báo ÷ 30 = giây), đơn giản hoá cảnh đó rồi dựng lại.

8. **Kiểm tra và giao:** đọc kết quả kiểm tra file (kích thước, có tiếng, âm lượng -14 LUFS, thời lượng), xem `out/<tên>_<tỉ lệ>_tongquan.jpg`. Gửi người dùng file MP4 cùng ảnh tổng quan, liệt kê nguồn đã dùng và chỗ nào cần họ xác nhận.

9. **Lưu lại:** commit kịch bản (không commit thư mục `out/`) và đẩy lên kho, để máy tạm có bị thu hồi thì không mất.

## Mẹo hình ảnh

- Mỗi cảnh một ý, hình minh hoạ đúng ý đó. Tiêu đề cảnh ≤ 6 chữ.
- Người que: đổi dáng và biểu cảm theo cảm xúc lời đọc (ngộ nhận → `nhun_vai`/`suy_nghi`; phát hiện → `ngac_nhien`; mẹo → `chi`/`chi_len`; kết → `an_mung`). Dùng `board` cho con số hoặc khái niệm.
- Neon: 1 mô hình + 2–4 `callouts` dễ hiểu hơn nhiều mô hình. `big` cho thông điệp chốt.
- Vẽ tay: 2–3 hình mỗi cảnh, `labels` ngắn; `connect: true` khi có trình tự.
- Bản tin: một biểu đồ mỗi cảnh; dùng `highlight` để chỉ vào con số đang nói tới.
