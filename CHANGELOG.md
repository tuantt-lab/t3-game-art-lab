# Nhật ký thay đổi

Xem [phiên bản hiện hành](t3/VERSION) và [nhật ký T3](t3/CHANGELOG.md).

## Chưa phát hành

- The PNG sequence checker now skips folders named like frames instead of trying to open them as images.
- Thêm mẫu rương kho báu với PSD nhiều lớp, clip Spine 4.2, sprite sheet nổ sáng và prefab hạt Unity. README hai ngôn ngữ minh họa sáu đầu ra của công cụ.
- Cài được dạng plugin trong Claude Code và Codex, chọn riêng từng mảng: Spine, art 2D, hiệu ứng, Unity. Bộ cài cũ vẫn dùng như trước.
- README và trang cho trợ lý AI mặc định là tiếng Anh. Bản tiếng Việt ở [README.vi.md](README.vi.md) và [docs/ai-start.vi.md](docs/ai-start.vi.md). Thêm `llms.txt` trỏ tới trang cho trợ lý.
- Thêm [trang cho trợ lý AI đọc trước](docs/ai-start.md): việc nào dùng skill nào, lệnh tự kiểm và giới hạn.
- Thêm ba skill: chia rig và dọn key Spine, làm art hợp với game, dựng hiệu ứng theo lớp. Mở rộng skill animation, Photoshop và vòng soát.
- Thêm `rig-check` để soát rig Spine và `png-check` để soát chuỗi frame hiệu ứng, mảnh ảnh đã tách. Thêm mẫu quầng sáng để chạy thử.
- `rig-check` cảnh báo cạnh viền không khớp thứ tự đỉnh, báo lỗi tam giác có chỉ số sai hoặc bị xẹp, và đỉnh thiếu cặp UV hoặc UV bị thừa.
- `review-loop check` báo hiệu ứng chớp sáng trong một frame. `compare` chạy được khi không có file dấu.
- `review-loop compare` báo khi phần đã đánh dấu bị đổi ảnh, blend mode, kích thước, lưới hoặc tư thế gốc. Dấu chỉ cho phép đổi chuyển động trong khung đã đánh dấu; đổi ảnh bằng key trong khung đó vẫn hợp lệ.
- `review-loop compare` có file dấu báo khi IK, transform, path hoặc physics constraint có thể kéo phần không được đánh dấu, kèm khung, constraint và nguyên nhân, rồi thoát 1. Trước đây lệnh vẫn đạt. Key thừa và lệch do làm tròn khi export không bị báo. Rig không có constraint cho kết quả như cũ.
- Trang đánh dấu vẫn tua frame bằng phím ← và → sau khi bấm một nút. Phím cách vẫn bấm nút đang chọn.
- `review-loop check` liệt kê tên clip khi thiếu `--clip`.
- `review-loop page` báo tên video xem trước bị thiếu hoặc không phải file, thoát 2 và không tạo hay ghi đè trang đánh dấu.
- Vòng soát clip hướng dẫn gửi demo 1× để chốt hướng, kiểm sâu sau và xác nhận cách hiểu góp ý về hình trước khi sửa.
- `spine-preview` không còn làm Windows ghi nhận một lần nhập sai mật khẩu mỗi lượt chạy. Chrome được đóng cùng mọi process con cả khi lệnh bị tắt ngang, và lượt sau dọn thư mục tạm còn sót. Script tự viết dùng được cùng cách mở này qua [`headless_chrome.py`](lab/tools/spine-preview/README.md#script-tự-viết).
- `spine-preview` đọc atlas có khoảng trắng cuối tên vùng, giữ dấu cách và dấu tiếng Việt trong tên, và báo tên ảnh trang không tải được.
- Thêm `psd-check` để đọc cây layer PSD và PSB và soát điểm cần xem trước khi xuất.
- Thêm `sprite-sheet` để ghép, tách và xem chuỗi PNG có alpha trên ba nền ở 1×.
- Thêm `unity-particle-check` để soát particle, renderer và tham chiếu asset trong prefab Unity dạng text.

## 0.13.0 — 2026-12-24

- Thêm vòng soát clip Spine: kiểm lưới, thứ tự vẽ và chuyển động, trang đánh dấu đúng khung, so bản sửa với phần được đánh dấu, gom file bàn giao.
- Thêm `spine-preview` để xem JSON Spine 4.2 thành video 1×. Người dùng tự tải Spine Runtime.
- Thêm mẫu đèn lồng chạy trọn vòng, gồm bản lỗi cố ý, bản đã sửa và bản sửa theo dấu.
- Gộp và bỏ ba skill chung chung. [Chi tiết](t3/CHANGELOG.md)
- Phát hành theo giấy phép MIT. Thêm quy tắc ứng xử và hướng dẫn đóng góp tiếng Việt, tiếng Anh.
- Viết lại README hai ngôn ngữ, mẫu issue và mẫu pull request. Nêu cách chạy bộ cài khi Windows chặn script.
- CI kiểm lỗi Python bằng Ruff.

## 0.12.0 — 2026-12-07

- Thêm skill và hướng dẫn tối ưu token cho agent art và animation, gồm nạp ngữ cảnh theo nhu cầu, prompt caching, chọn model và xử lý tác vụ theo lô.

## 0.11.0 — 2026-12-07

- Thêm bảng năng lực, sơ đồ kiến trúc, mục lục tài liệu và ví dụ chạy thử với timeline Spine, danh mục tài nguyên và After Effects.
- Thêm hướng dẫn After Effects về expression, Render Queue và chuỗi PNG có alpha.

## 0.10.0 — 2026-12-07

- Thêm hướng dẫn cài spine-unity, nhập asset, chọn renderer và kiểm mix, track, event, skin trong Unity.
- Thêm ví dụ Particle System trong URP về module, vật liệu và thứ tự hiển thị.

## 0.9.0 — 2026-12-07

- Thêm hướng dẫn chuẩn bị art 2D với quy ước layer, cắt sprite, đóng gói atlas, không gian màu và alpha.
- Bổ sung tài liệu Photoshop Generator, Export As và Actions/Batch. Thêm câu hỏi thường gặp và cách xử lý lỗi cài đặt.

## 0.8.0 — 2026-12-07

- Thêm hướng dẫn Unity cho Animator Controller, Blend Tree, Timeline, Animation Events, tween UI và đo hiệu năng animation trên mobile.
- Thêm checklist kiểm Spine export, chuỗi PNG từ After Effects, pivot và scale khi nhập vào Unity.

## 0.7.0 — 2026-12-06

- Thêm hướng dẫn easing cho UI game, bảng tra thời lượng và checklist về trạng thái, input, giảm chuyển động và tính nhất quán.

## 0.6.0 — 2026-12-04

- Bổ sung skill nền tảng animation và VFX, cùng hướng dẫn kỹ thuật về Git LFS, nhập texture mobile và tổ chức asset Unity.
- Mở rộng checklist Unity VFX cho profiling, overdraw, vật liệu, atlas và bộ nhớ.
- Phân phối các công cụ Lab đọc timeline, tạo pose track và kiểm danh mục tài nguyên bằng thư viện chuẩn Python.
- Cập nhật danh mục skill, bộ cài và kiểm thử trên Linux, Windows và macOS. Khi nâng cấp, bộ cài xử lý các đăng ký cũ dựa trên biên nhận.

## 0.5.0 — 2026-12-04

- Chuẩn hóa hướng dẫn công việc và tài liệu xuất PSD, Spine, tối ưu Unity VFX.
- Cập nhật danh mục, bộ cài và cơ chế sao lưu khi nâng cấp.
- Mở rộng kiểm dữ liệu animation và xác minh hash tài nguyên.

## 0.4.8 — 2026-12-04

- Cập nhật hướng dẫn cài đặt, cập nhật và danh mục skill.
- Bổ sung dữ liệu tổng hợp cho kiểm thử và chạy CI với phiên bản thư viện xác định.
- Bộ cài Windows sao lưu và gỡ bản chép do nó quản lý khi nâng cấp.

## Các thay đổi trước 0.4.8

- Mở rộng hỗ trợ đọc dữ liệu Spine và xuất asset Photoshop.
- Bổ sung bộ cài Claude Code trên macOS.
- Tích hợp T3 và Lab với CLI và kiểm tra cấu trúc repo.
