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
| `light-jump`, `size-jump` | warn | Độ sáng hoặc kích thước nhảy trong một frame khi hiệu ứng đang hiện |
| `canvas-edge` | warn | Hiệu ứng chạm mép khung, có thể bị cắt cụt |
| `empty-frame`, `empty-ends` | warn | Frame trống ở giữa, hoặc ở đầu và cuối |
| `loop-seam`, `loop-double` | warn | Điểm lặp nhảy, hoặc frame cuối trùng frame đầu |

Hiện nhanh từ trống hoặc tắt nhanh về trống trong khoảng bốn frame không bị báo. Đòn đánh có thể cố ý chớp, nên `warn` chỉ là chỗ cần nhìn.

## Mảnh đã tách

```sh
python scripts/t3lab.py run png-check/cutout examples/lantern/images --page parts-review.html
```

| Mã | Nghĩa |
| --- | --- |
| `no-transparency` | Còn nguyên nền |
| `straight-cut` | Nét vẽ kết thúc bằng đường thẳng ở mép ảnh, có thể bị cắt cụt |
| `specks` | Đốm rời, thường là phần còn sót của mảnh bên cạnh |
| `fringe` | Viền mềm sáng hoặc tối hơn hẳn màu bên trong, thường do nền cũ còn bám |
| `empty` | Không có hình |

## Giới hạn

- Đọc PNG 8 và 16 bit không interlace. Lưu lại file nếu lệnh báo không đọc được.
- Lệnh không tách ảnh, không vẽ bù và không biết nét vẽ có đúng phong cách hay không. Mép ảnh vẫn cần người nhìn.
- Viết bằng Python thuần nên ảnh lớn chạy chậm: khoảng một giây cho 1–2 frame 1024×1024.

```sh
python scripts/run_tests.py lab --filter png-check
```
