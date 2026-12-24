# Soát chuỗi PNG và mảnh ảnh đã tách

Hai lệnh cho file PNG, dùng được với ảnh xuất từ Photoshop, After Effects hoặc ứng dụng khác. Chỉ dùng thư viện chuẩn Python và chỉ đọc file đầu vào. Chạy từ thư mục gốc repo.

| Lệnh | Việc |
| --- | --- |
| `sequence THƯ_MỤC [--fps 24] [--loop]` | Soát một chuỗi frame hiệu ứng trước khi đưa vào atlas, Spine hoặc Unity |
| `cutout THƯ_MỤC_HOẶC_FILE [--page XEM.html]` | Soát mảnh ảnh đã tách khỏi nền, tạo trang xem mép ảnh trên ba màu nền |

Mã thoát: 0 là sạch, 1 là có điểm cần xem, 2 là không đọc được.

## Chuỗi frame

```sh
python scripts/t3lab.py run png-check/sequence examples/glow-sequence/faults --fps 24 --loop
```

| Mã | Mức | Nghĩa |
| --- | --- | --- |
| `frame-missing`, `frame-twice` | error | Thiếu số frame hoặc hai file cùng số |
| `canvas-differs` | error | Có frame khác kích thước, hiệu ứng sẽ lệch chỗ |
| `no-transparency` | error | Mọi pixel đều đặc, thường do quên xuất alpha |
| `all-empty` | error | Không frame nào có hình |
| `light-jump`, `size-jump` | warn | Độ sáng hoặc kích thước nhảy, hoặc hiệu ứng gần như mất, trong một frame khi đang hiện |
| `canvas-edge` | warn | Hiệu ứng chạm mép khung, có thể bị cắt cụt |
| `empty-frame`, `empty-ends` | warn | Frame trống ở giữa, hoặc ở đầu và cuối |
| `loop-seam`, `loop-double` | warn | Điểm lặp nhảy, hoặc frame cuối trùng frame đầu |

Tên file cần số frame ở cuối, ví dụ `glow_0001.png` hoặc `glow (1).png`. `light-jump` và `size-jump` chỉ báo khi thay đổi từ 25% mức cao nhất trở lên và lớn hơn hẳn các frame quanh nó. Hiệu ứng hiện từ trống hoặc tắt về trống trong khoảng bốn frame không bị báo, kể cả khi chỉ hiện một frame. Đòn đánh có thể cố ý chớp, nên `warn` chỉ là chỗ cần nhìn.

## Mảnh đã tách

```sh
python scripts/t3lab.py run png-check/cutout examples/lantern/images --page parts-review.html
```

| Mã | Nghĩa |
| --- | --- |
| `no-transparency` | Còn nguyên nền |
| `straight-cut` | Nét vẽ kết thúc bằng đường thẳng ở mép ảnh, có thể bị cắt cụt |
| `specks` | Đốm rời, thường là phần còn sót của mảnh bên cạnh |
| `fringe` | Viền mềm sáng hoặc tối hơn hẳn màu bên trong, thường do nền cũ còn bám. Art có viền tối vẽ sẵn cũng có thể bị báo |
| `empty` | Không có hình |

## Giới hạn

- Đọc PNG 8 và 16 bit không interlace, kể cả ảnh bảng màu 8 bit. PNG đã nén xuống 1, 2 hoặc 4 bit thì xuất lại dạng RGBA 8 bit.
- Lệnh không tách ảnh, không vẽ bù và không biết nét vẽ có đúng phong cách hay không. Mép ảnh vẫn cần người nhìn.
- Viết bằng Python thuần nên ảnh lớn chạy chậm: khoảng một giây cho 1–2 frame 1024×1024.

```sh
python scripts/run_tests.py lab --filter png-check
```
