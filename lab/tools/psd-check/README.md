# Soát cấu trúc PSD và PSB

Đọc cây layer, tên Unicode, vùng pixel, độ hiện, opacity, blend mode, clipping và dấu hiệu của mask, layer effect, Smart Object, adjustment và chữ. Lệnh chỉ dùng thư viện chuẩn Python, đọc cấu trúc bằng cách nhảy qua dữ liệu ảnh và không cần mở Photoshop.

```sh
python scripts/t3lab.py run psd-check/psd source.psd --json
```

| Mã | Mức | Cách xử lý |
| --- | --- | --- |
| `color-format` | warn | Kiểm xem ứng dụng đích có cần bản RGB 8 bit hay không |
| `duplicate-name` | warn | Kiểm tên đầu ra của các layer hiện cùng nhóm trước khi xuất riêng |
| `unsafe-filename` | warn | Đổi tên hoặc đặt đường dẫn xuất hợp lệ trên Windows |
| `empty-layer` | warn | Kiểm layer pixel có vùng lưu trữ bằng 0 chứa đúng ảnh cần xuất hay không |
| `outside-canvas` | warn | Kiểm vị trí layer nằm hẳn ngoài canvas nếu sẽ xuất ảnh theo canvas |
| `spine-blend` | warn | Thử import vào Spine và bake hiệu ứng blend nếu hình khác |

Mã thoát 0 khi không có cảnh báo, 1 khi có điểm cần xem, 2 khi không đọc được cấu trúc. Mỗi mục chỉ rõ layer và số bản ghi. Các layer ẩn, layer có thẻ `[ignore]` và nội dung nhóm `[merge]` vẫn hiện trong cây. Lệnh bỏ qua chúng trong kiểm tra xuất riêng. Đường dẫn có dấu `/` và thẻ định tên của Spine được xử lý theo quy ước thư mục. Kiểm ngoài canvas bỏ qua tài liệu có artboard.

Các ô bounds được lấy từ bản ghi layer. Lệnh chỉ nhận diện tính năng từ cờ và khóa mà định dạng lưu lại, vì vậy hiệu ứng xuất hiện trong báo cáo có thể đang tắt. Lệnh không giải nén ảnh, đọc nội dung chữ, truy Smart Object liên kết, ghép mask hay mô phỏng kết quả import.

```sh
python scripts/run_tests.py lab --filter psd-check
```

[Đặc tả PSD và PSB của Adobe](https://www.adobe.com/devnet-apps/photoshop/fileformatashtml/) · [Hướng dẫn nhập PSD vào Spine](https://esotericsoftware.com/spine-import-psd)
