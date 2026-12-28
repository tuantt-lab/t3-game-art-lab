# Ghép và tách sprite sheet

Ghép chuỗi PNG có alpha hoặc khóa trong suốt thành một lưới PNG và file JSON. Mỗi frame dùng chung một vùng cắt và một độ lệch trên canvas gốc. Chỉ dùng thư viện chuẩn Python và giữ nguyên file nguồn.

```sh
python scripts/t3lab.py run sprite-sheet/sheet pack examples/glow-sequence/clean glow-sheet --fps 24 --padding 2 --max-size 4096
python scripts/t3lab.py run sprite-sheet/sheet preview glow-sheet/sheet.png glow-sheet/sheet.json glow-review.html
python scripts/t3lab.py run sprite-sheet/sheet split glow-sheet/sheet.png glow-sheet/sheet.json glow-frames
```

Mở `glow-review.html` trong trình duyệt. Trang nhúng ảnh và phát ở tốc độ đã đặt, mỗi pixel ảnh chiếm một pixel CSS trên nền tối, sáng và ca rô. Đặt mức phóng của trình duyệt ở 100% khi xem mép ảnh.

| Mã | Mức | Cách xử lý |
| --- | --- | --- |
| `alpha-missing` | error | Frame ghi trong báo cáo cần xuất kèm alpha hoặc khóa trong suốt |
| `frame-format` | error | Xuất frame được nêu cùng kích thước canvas và độ sâu mẫu với frame đầu |
| `texture-limit` | error | Tăng giới hạn nếu thiết bị đích cho phép, giảm lề hoặc chia chuỗi thành nhiều sheet |

Mã thoát 0 khi đã ghi đầu ra, 1 khi frame đọc được nhưng chưa thể ghép theo yêu cầu, 2 khi không đọc được file hoặc không ghi được đầu ra. Thêm `--json` sau tên lệnh con để nhận kết quả JSON trên stdout. Dùng đường dẫn đầu ra mới và giữ hai file của sheet đi cùng nhau.

Tên frame được xếp theo số tự nhiên, ví dụ `frame2.png` trước `frame10.png`. `grid` là số cột và hàng, `cell` là rộng và cao, `gap` là lề giữa ô. `crop` là trái, trên, phải, dưới trên canvas gốc, với mép phải và dưới không tính vào vùng cắt. `offset` là vị trí vùng cắt khi đặt lại, còn `rect` của mỗi frame là x, y, rộng, cao trên sheet. Vùng cắt chung giữ cả alpha nhỏ nhất. Chuỗi hoàn toàn trong suốt dùng ô 1×1.

Khi tách, lệnh giữ nguyên canvas và các mẫu RGBA, kể cả RGB ở pixel trong suốt. JSON giữ phần RGB ngoài vùng cắt nếu có. Các file tách ra dùng định dạng RGBA, giữ độ sâu mẫu và có thể khác file gốc về nén, bảng màu, profile màu và metadata khác. Hỗ trợ PNG tĩnh 8 hoặc 16 bit không interlace, kể cả PNG bảng màu 8 bit, với giới hạn 8192 pixel mỗi chiều. Với nguồn có profile riêng, kiểm màu trong ứng dụng sẽ nhận sheet.

```sh
python scripts/run_tests.py lab --filter sprite-sheet
```

[Đặc tả PNG của W3C](https://www.w3.org/TR/png-3/)
