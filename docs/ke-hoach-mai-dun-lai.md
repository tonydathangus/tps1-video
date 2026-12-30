# Kế hoạch phim "MAI ĐUN LẠI"

**Kiến thức:** đồ ăn chín để ngoài quá 2 giờ thì nên bỏ. Đun lại diệt được nhiều vi khuẩn, nhưng có loại độc tố chịu nhiệt vẫn còn.

**Vì sao chọn:** bếp nào cũng gặp, câu "mai đun lại là ăn được" ai cũng từng nói, và có cú lật thật. Cơ chế nhân đôi cũng vẽ thành hình rất hợp kiểu phim mẫu.

**Người xem:** người nấu bếp ở nhà và phụ trách bếp ăn. **Bản chính:** ngang 16:9, khoảng 1 phút 45 giây. **Bản cắt dọc:** 60–75 giây cho Reels/TikTok. **Giọng:** nam kể chuyện (Thiện Minh).

## Bảng cảnh

| Phần | Lời chính | Hình | Tình trạng hình |
|---|---|---|---|
| Mở lạnh | "Ba giờ mười bốn phút sáng… nồi thịt kho vẫn nằm trên bếp." | Nồi trong bếp tối, đồng hồ đỏ; số đếm 1 → 262.144 | Có |
| Tên phim | "Đây là một câu chuyện giả tưởng…" | MAI ĐUN LẠI | Có |
| 1. Một câu nói quen | Chị Lan dọn mâm giỗ, tủ lạnh chật, viết giấy "Mai đun lại là ăn được." | Bếp sau giỗ; ô giấy gõ chữ | **Cần 2 ảnh có người** |
| 2. Hai mươi phút | Dưới 60°C, số vi khuẩn có thể tăng gấp đôi trong 20 phút; nồi thịt trông vẫn ngon | Vi khuẩn 3D, cây nhân đôi, cánh đồng khuẩn lạc | Có |
| 3. Lửa không cứu được | Đun sôi kỹ, nhưng có độc tố chịu nhiệt; quá 2 giờ thì bỏ, trên 32°C chỉ 1 giờ | Thẻ nguồn USDA, ba dòng chữ lớn | Có; **cần 1 ảnh bếp buổi sáng** |
| 4. Viết lại câu ấy | Chia hộp nông, cất tủ trong 2 giờ, 4°C, ăn trong 3–4 ngày, hâm 74°C | Đổi sang xanh lạnh, tủ lạnh 3D | Có |
| Vòng về | "Đêm nay, trên bếp không còn nồi nào… anh chị sẽ viết gì?" | 03:14 lần hai; tờ giấy với hai dòng trống | Có |
| Chữ cuối | Phần hư cấu, nguồn, công cụ | Bảng chữ | Có |

Lời đầy đủ từng cảnh nằm trong `examples/mai_dun_lai.json`.

## Ảnh cần bổ sung (hiện tạm dùng lại ảnh nồi)

1. Chị Lan khoảng 45 tuổi, nhìn nghiêng, đứng trước tủ lạnh đầy, đèn bếp cam.
2. Bàn tay dán tờ giấy lên cửa tủ lạnh, tối, một nguồn sáng đỏ.
3. Bếp sáng sớm, khói bốc từ nồi đang sôi, nắng xiên qua cửa chớp.

Ba ảnh này tạo bằng AI hoặc chụp thật. Khuôn lời nhắc có sẵn trong skill.

## Nguồn cho từng con số

| Ý | Nguồn |
|---|---|
| Vùng 4–60°C, tăng gấp đôi trong ít nhất 20 phút | USDA FSIS, Danger Zone (40°F – 140°F) |
| Quá 2 giờ thì bỏ, trên 32°C là 1 giờ | USDA FSIS, Danger Zone; Kitchen Companion |
| Độc tố chịu nhiệt không mất khi nấu | USDA FSIS [cần xác nhận đúng trang trích] |
| Hộp nông, 4°C, 3–4 ngày, hâm 74°C, món nước đun sôi | USDA FSIS, Leftovers and Food Safety |
| 262.144 con sau 6 giờ | phép tính 18 lần nhân đôi từ 1 con, ghi "mô phỏng" trên hình |

Các ý trên lấy từ trích đoạn công cụ tìm kiếm, vì môi trường dựng chưa mở được trang usda.gov. **Cần mở trang gốc đối chiếu trước khi đăng.**

## Các bước còn lại

1. Duyệt lời, tên phim, giọng đọc trên bản nháp.
2. Đối chiếu nguồn ở trang gốc.
3. Làm ba ảnh có người, thay vào kịch bản. Thêm logo thật vào `assets/logo-dark.png`.
4. Dựng bản ngang hoàn chỉnh, rồi cắt kịch bản dọc 60–75 giây: mở lạnh, tên phim, cây nhân đôi, thẻ nguồn, tủ lạnh, tờ giấy.
5. Xem lại từng khung và nghe hết một lượt trước khi đăng.
