# Trợ lý AI đọc trang này trước

[English](ai-start.md) · **Tiếng Việt**

**Skill** là hướng dẫn Markdown bằng tiếng Anh cho từng loại việc. **Công cụ** là lệnh Python để soát file xuất từ Spine và PNG, đọc cấu trúc layer Photoshop, kiểm particle trong prefab Unity và ghép, tách hoặc xem sprite sheet PNG. Trả lời người dùng bằng ngôn ngữ của họ.

## Tự kiểm

Cần Git và Python 3.11 trở lên. Không cần cài gói nào, không lệnh nào dưới đây sửa file. Chạy từ thư mục gốc repo. Dùng `python3` nếu máy không có `python`.

| Lệnh, thêm `python scripts/t3lab.py run` ở đầu | Dòng cuối | Mã thoát |
| --- | --- | --- |
| `review-loop/loop check examples/lantern/lantern-v1.json --clip gust --loop` | `check: 2 error(s), 2 warning(s)` | 1 |
| `review-loop/loop compare examples/lantern/lantern-v2.json examples/lantern/lantern-v3.json examples/lantern/lantern-v2-marks.json` | `compare: only the marked parts and frames changed` | 0 |
| `rig-check/rig examples/lantern/lantern-v3.json --images examples/lantern/images` | `rig: 0 error(s), 0 warning(s)` | 0 |
| `png-check/sequence examples/glow-sequence/faults --fps 24 --loop` | `sequence: 1 error(s), 2 warning(s)` | 1 |
| `png-check/cutout examples/lantern/images` | `cutout: 5 piece(s), 1 warning(s)` | 1 |

Mã 1 ở đây là đúng: mẫu có lỗi cố ý, hoặc có chỗ cần nhìn. Mã 2 nghĩa là lệnh không đọc được file. Kiểm cấu trúc repo bằng `python scripts/t3lab.py check`, chạy toàn bộ test bằng `python scripts/run_tests.py all` (vài phút).

## Việc nào dùng skill nào

Chưa cài skill thì mở thẳng file trong cột giữa và làm theo.

| Người dùng muốn | Skill | Công cụ đi kèm |
| --- | --- | --- |
| Sửa clip Spine theo ghi chú, giữ nguyên phần đã duyệt | [t3-review-loop](../t3/.agents/skills/t3-review-loop/SKILL.md) | `review-loop/loop`, `spine-preview/preview` |
| Chia mảnh, đặt xương, mesh, weight, dọn key, kiểm trước khi xuất | [t3-spine-rigging](../t3/.agents/skills/t3-spine-rigging/SKILL.md) | `rig-check/rig` |
| Lập ý clip mới, tìm chỗ clip yếu, chọn nhịp cho UI | [t3-animation-fundamentals](../t3/.agents/skills/t3-animation-fundamentals/SKILL.md) | `motion-study/study` đọc nhịp key |
| Vẽ thêm hoặc sửa art cho hợp với game | [t3-art-direction](../t3/.agents/skills/t3-art-direction/SKILL.md) | Không có, cần người nhìn |
| Dựng hiệu ứng theo lớp, tìm chỗ chớp hoặc bị cắt | [t3-vfx-layers](../t3/.agents/skills/t3-vfx-layers/SKILL.md) | `png-check/sequence` |
| Tách chữ, logo, mảnh từ art có sẵn, xuất layer Photoshop | [t3-photoshop-assets](../t3/.agents/skills/t3-photoshop-assets/SKILL.md) | [`psd-check/psd`](../lab/tools/psd-check/README.md), `png-check/cutout` |
| Đặt tên layer, đóng atlas, kiểm màu và alpha | [t3-2d-art-prep](../t3/.agents/skills/t3-2d-art-prep/SKILL.md) | [`sprite-sheet/sheet`](../lab/tools/sprite-sheet/README.md) |
| Expression, Render Queue, xuất chuỗi PNG từ After Effects | [t3-after-effects-basics](../t3/.agents/skills/t3-after-effects-basics/SKILL.md) | `png-check/sequence` |
| Viết script After Effects | [t3-after-effects-scripting](../t3/.agents/skills/t3-after-effects-scripting/SKILL.md) | |
| Animator, Timeline, tween UI trong Unity | [t3-unity-animation](../t3/.agents/skills/t3-unity-animation/SKILL.md) | |
| Nhập và phát Spine trong Unity | [t3-spine-unity-runtime](../t3/.agents/skills/t3-spine-unity-runtime/SKILL.md) | |
| Particle, vật liệu, shader, hiệu năng trong Unity | [t3-unity-vfx-shaders](../t3/.agents/skills/t3-unity-vfx-shaders/SKILL.md) | [`unity-particle-check/particles`](../lab/tools/unity-particle-check/README.md) đọc prefab dạng text, còn script đi kèm tạo bản kiểm kê trong Unity Editor |
| Texture mobile, sắp xếp asset Unity | [t3-unity-mobile-textures](../t3/.agents/skills/t3-unity-mobile-textures/SKILL.md), [t3-unity-asset-organization](../t3/.agents/skills/t3-unity-asset-organization/SKILL.md) | |
| Chuyển asset qua nhiều ứng dụng | [t3-cross-app-handoff](../t3/.agents/skills/t3-cross-app-handoff/SKILL.md) | |
| File lớn trong Git | [t3-git-lfs-assets](../t3/.agents/skills/t3-git-lfs-assets/SKILL.md) | |
| Hỏi cách cài và dùng repo | [t3-help](../t3/.agents/skills/t3-help/SKILL.md) | `doctor` |

## Nên bắt đầu từ đâu

| Người dùng chủ yếu làm | Thử trước | Dùng kèm |
| --- | --- | --- |
| Spine | `t3-review-loop` với một clip thật | `t3-spine-rigging`, `t3-animation-fundamentals` |
| Photoshop | `t3-photoshop-assets` với vài mảnh PNG đã tách | `t3-2d-art-prep`, `t3-art-direction` |
| After Effects | `t3-after-effects-basics` với một chuỗi PNG đã render | `t3-vfx-layers`, `t3-after-effects-scripting` |
| Unity | `t3-unity-vfx-shaders` hoặc `t3-unity-animation` | `t3-spine-unity-runtime`, `t3-unity-mobile-textures` |

Chưa cần cài để thử: mở file skill rồi làm theo. Muốn cài thì chọn một cách:

- **Plugin** cho Claude Code hoặc Codex, mỗi mảng một plugin: `game-art-spine`, `game-art-2d`, `game-art-vfx`, `game-art-unity`. [Lệnh cài](../README.vi.md#cài-dạng-plugin)
- **Bộ cài** đăng ký cả 17 skill, hai skill dẫn đường (`t3-lab`, `t3-work-assistant`) và một khối có đánh dấu trong file chỉ dẫn chung của trợ lý. Nếu máy đã có skill cùng tên từ nơi khác, bộ cài dừng lại và không ghi đè: khi đó đọc thẳng file trong repo. [Lệnh cài](../README.vi.md#cài-bằng-bộ-cài)

Trợ lý chỉ nạp skill khớp với việc đang làm.

## Giới hạn thật

Công cụ không mở hay điều khiển Spine, Photoshop, After Effects hoặc Unity.

| Ứng dụng | Làm được | Không làm được |
| --- | --- | --- |
| Spine | Đọc và soát JSON 4.2, so hai bản, tạo video 1× khi có Spine Runtime và FFmpeg | Đọc `.spine` hoặc `.skel`. Tính IK, transform, path, physics, linked mesh: `check` in `NOT CHECKED`, `compare` in `NOT PLAYED` hoặc `NOT COMPARED`, có file dấu thì liệt kê phần mà constraint đã đổi có thể kéo |
| Photoshop | Soát cấu trúc layer PSD và PSB, hướng dẫn tách và xuất, soát PNG đã xuất | Giải nén pixel Photoshop, tự tách ảnh, vẽ bù |
| After Effects | Hướng dẫn expression, script, render, soát chuỗi PNG đã render | Đọc `.aep`, xem trước composition |
| Unity | Soát particle ghi trực tiếp trong prefab dạng text, hướng dẫn thiết lập và kiểm, soát bản kiểm kê Editor | Ghép dữ liệu prefab kế thừa, chạy game, đo hiệu năng |

- Rig có IK hoặc constraint khác: `rig-check` vẫn soát ảnh, xương, weight, key của xương và slot. `review-loop` vẫn chạy nhưng vị trí các xương bị constraint kéo có thể sai, nên phần đó cần người xem. `compare` có file dấu lần theo những gì từng constraint đọc. `OUTSIDE ... may have moved` nghĩa là một đầu vào đã đổi có thể kéo phần không được đánh dấu: bỏ thay đổi đó, hoặc nhờ người xem đúng các khung ấy. Dòng này chưa chứng minh phần đó đã di chuyển. `MAYBE` có cùng nghĩa, cho phần đã đánh dấu. `ROUNDED` nghĩa là lệch không quá mức làm tròn khi export đã được bỏ qua; nếu có chân tay IK gần duỗi thẳng thì nhờ người xem.
- Rig nhiều skin: `rig-check` soát mesh của mọi skin. `review-loop/loop check` soát một skin mỗi lần và in tên skin còn lại, chạy lại với `--skin TÊN`. `brief` và `compare` không có tuỳ chọn này: `compare` tìm thay đổi ngoài dấu ở mọi skin, nhưng in `MISSED` khi phần được đánh dấu chỉ đổi trong skin khác.
- `png-check/sequence` cần kênh alpha. Thiếu alpha thì lệnh dừng sau phần kiểm khung ảnh và số frame.
- Spine 4.3 chưa đọc được, lệnh sẽ báo rõ phiên bản.
- Công cụ tìm lỗi đo được. Chúng không chấm đẹp xấu, và không báo lỗi không có nghĩa là clip hay.
- Các mẫu tạo riêng cho repo gồm [rương kho báu](../examples/chest/README.md), [đèn lồng](../examples/lantern/README.md) và [chuỗi quầng sáng](../examples/glow-sequence/README.md).
- CI chạy test trên Windows, macOS và Linux. Bộ cài có cho Windows và macOS. Xem trước clip mới chạy thử trên Windows.
- Skill dựa trên tài liệu chính thức và cách làm chung. Menu có thể khác theo phiên bản ứng dụng, nên kiểm lại trong máy người dùng.

## Khi làm việc thật

1. Hỏi file nguồn, phiên bản ứng dụng và nơi dùng nếu người dùng chưa nói.
2. Ghi kết quả vào file mới cạnh file cũ.
3. Báo đã kiểm gì, chưa kiểm gì. Người dùng duyệt hình.

Muốn sửa chính repo này thì đọc [hướng dẫn đóng góp](../CONTRIBUTING.md).
