# Sử dụng T3 và Lab

T3 cung cấp skill về animation, VFX và chuẩn bị asset cho Codex và Claude Code. Lab cung cấp công cụ dòng lệnh để soát clip và rig Spine, chuỗi PNG, mảnh ảnh đã tách, và kiểm danh mục tài nguyên.

## Cài hoặc cập nhật

Từ thư mục gốc Game Art Lab, chạy `.\setup.ps1` trên Windows hoặc `./setup.sh` trên macOS để xem thay đổi. Thêm `-Apply` trên Windows hoặc `--apply` trên macOS để cài. Khi cập nhật, chạy `git pull --ff-only` trước rồi mở phiên trợ lý mới sau khi cài xong.

Trên Windows, `.\t3lab doctor` kiểm điều kiện cho từng công cụ. Trên macOS, dùng `./t3lab.sh doctor`. Dùng `t3lab list` để tìm lệnh và `t3lab run <tên> --help` để xem đối số.

## Chọn skill

- `t3-review-loop` hướng dẫn làm và sửa clip Spine: soát bằng số, xem 1×, đánh dấu, chỉ sửa chỗ được đánh dấu, bàn giao.
- `t3-spine-rigging` hướng dẫn chia mảnh, mesh, weight, draw order, dọn key và kiểm trước khi xuất.
- `t3-art-direction` giúp art mới hợp với art có sẵn của game.
- `t3-vfx-layers` hướng dẫn dựng hiệu ứng theo lớp, xếp trước sau và soát chớp sáng.
- `t3-cross-app-handoff` giúp xác định nguồn, phiên bản và kiểm asset khi chuyển giữa các ứng dụng.
- `t3-animation-fundamentals` hướng dẫn lập ý chuyển động, timing, spacing và tìm chỗ yếu của clip.
- `t3-unity-animation` hướng dẫn Animator, Timeline, tween UI và đo hiệu năng animation trên mobile.
- `t3-spine-unity-runtime` hướng dẫn cài, nhập và phát Spine trong Unity.
- `t3-2d-art-prep` hướng dẫn layer, atlas, không gian màu và alpha.
- `t3-after-effects-basics` hướng dẫn expression, Render Queue và chuỗi PNG.
- `t3-photoshop-assets` hướng dẫn tách chữ, logo và mảnh từ art có sẵn, xuất layer và chạy Actions theo lô.
- `t3-after-effects-scripting` và `t3-unity-vfx-shaders` hướng dẫn theo ứng dụng.
- `t3-unity-mobile-textures`, `t3-unity-asset-organization` và `t3-git-lfs-assets` hướng dẫn texture mobile, sắp xếp asset và file lớn trong Git.

[Xem danh mục và lệnh cài đặt](https://github.com/tuantt-lab/t3-game-art-lab).
