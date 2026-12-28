# Công cụ Lab

Lab cung cấp công cụ Python để soát clip, rig và ảnh, phân tích animation và kiểm danh mục tài nguyên. Các lệnh chạy bằng thư viện chuẩn Python 3.11 trở lên trên Windows, macOS và Linux.

| Công việc | Hướng dẫn |
| --- | --- |
| Soát, đánh dấu, so bản và bàn giao một clip Spine 4.2 | [Vòng soát clip](tools/review-loop/README.md) |
| Soát ảnh, xương, weight và key của rig trước khi xuất | [Soát rig](tools/rig-check/README.md) |
| Soát chuỗi frame hiệu ứng và mảnh ảnh đã tách | [Soát PNG](tools/png-check/README.md) |
| Ghép, tách và xem sprite sheet | [Sprite sheet](tools/sprite-sheet/README.md) |
| Đọc cây layer PSD và PSB, soát chỗ cần xem trước khi xuất | [Soát PSD](tools/psd-check/README.md) |
| Soát particle và tham chiếu vật liệu trong prefab Unity dạng text | [Soát particle](tools/unity-particle-check/README.md) |
| Viết script dựng ảnh hay video bằng Chrome | [Mở Chrome ngầm](tools/spine-preview/README.md#script-tự-viết) |
| Đọc keyframe, curve và cấu trúc clip trong JSON Spine | [Phân tích chuyển động](tools/motion-study/README.md) |
| Tạo pose track và chỉnh curve số cho Spine 4.2 | [Timeline và pose track](tools/animation-authoring/README.md) |
| Tra cứu tài nguyên theo danh mục và kiểm SHA-256 | [Danh mục tham khảo](refs/README.md) |

Chạy `t3lab doctor` để kiểm môi trường, `t3lab list` để tìm lệnh và `t3lab run <tên> --help` để xem đối số. Xem [hướng dẫn cài đặt](../docs/getting-started.md) và [manifest công cụ](config/lab-capabilities.json).
