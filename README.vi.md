# Game Art Lab

[![CI](https://github.com/tuantt-lab/t3-game-art-lab/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/tuantt-lab/t3-game-art-lab/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg?logo=python&logoColor=white)](docs/getting-started.md)

[English](README.md) · **Tiếng Việt**

**Skill và công cụ soát lỗi giúp Claude Code hoặc Codex làm art game 2D: rig và animation Spine, VFX, Photoshop, After Effects và Unity.**

Dành cho artist, animator và người làm VFX game 2D. Bạn không cần viết mã: trợ lý đọc hướng dẫn, chạy lệnh trên file bạn xuất ra, còn bạn xem hình và quyết định.

Công cụ Python soát file xuất từ Spine 4.2 và PNG đã render, [đọc cấu trúc layer PSD và PSB](lab/tools/psd-check/README.md), đồng thời [ghép, tách và xem sprite sheet PNG](lab/tools/sprite-sheet/README.md). Với Unity, có thể [soát thiết lập particle và tham chiếu asset trong prefab dạng text](lab/tools/unity-particle-check/README.md) trước khi mở Editor. [Giới hạn hiện tại](#giới-hạn-hiện-tại)

## Thử trong một phút

Cần Git và Python 3.11 trở lên. Chưa cần cài gì khác. Lệnh này soát một clip Spine mẫu:

```sh
git clone https://github.com/tuantt-lab/t3-game-art-lab.git
cd t3-game-art-lab
python scripts/t3lab.py run review-loop/loop check examples/lantern/lantern-v1.json --clip gust --loop
```

Lệnh tìm ra bốn lỗi cố ý và trả mã 1:

```text
ERROR mesh-fold              frames 32-35, tassel: 1 triangle(s) turn over, so the texture folds on itself
ERROR loop-seam              frame 96, tassel: last frame is 14.0 units away from the first
WARN  order-effect-over-body frames 20-32, glow: looks like a back effect by name but is drawn over hook, cord, tassel, lantern
WARN  pop                    frames 50-51, tassel: moves much further in this frame than in the frames around it
check: 2 error(s), 2 warning(s)
```

Kiểm rằng bản 3 chỉ đổi phần được đánh dấu:

```sh
python scripts/t3lab.py run review-loop/loop compare examples/lantern/lantern-v2.json examples/lantern/lantern-v3.json examples/lantern/lantern-v2-marks.json
```

```text
CHANGED  tassel: frames 35-95 (marked)
compare: only the marked parts and frames changed
```

Rig, chuỗi frame hiệu ứng và mảnh ảnh đã tách cũng có mẫu để thử. [Lệnh và kết quả đúng của từng mẫu](docs/ai-start.vi.md#tự-kiểm)

Trên macOS và Linux, dùng `python3` nếu máy không có lệnh `python`.

## Giúp được việc gì

| Việc hằng ngày | Đưa cho trợ lý | Nhận lại |
| --- | --- | --- |
| Sửa clip theo góp ý mà không động phần đã duyệt | File JSON xuất từ Spine và ghi chú | Bản mới, kèm kết quả so từng frame với bản cũ |
| Soát rig trước khi giao | File JSON và thư mục ảnh | Danh sách ảnh thiếu, xương thừa, weight sai, key lệch frame |
| Soát hiệu ứng render từ After Effects | Thư mục chuỗi PNG | Frame thiếu, chỗ chớp sáng, chỗ bị cắt mép, điểm lặp hở |
| Kiểm mảnh vừa tách trong Photoshop | Các file PNG đã tách | Trang xem mép ảnh trên ba màu nền và chỗ nghi còn sót nền |
| Vẽ thêm art, dựng hiệu ứng, lập ý clip mới | Ảnh trong game và yêu cầu | Trợ lý làm theo các bước có sẵn, bạn duyệt |

**Nhờ trợ lý xem repo này:** gửi link repo và bảo trợ lý đọc [docs/ai-start.vi.md](docs/ai-start.vi.md) trước. Trang đó ghi việc nào dùng skill nào, lệnh tự kiểm và giới hạn.

## Vòng sửa clip Spine

Phần lớn nhất của repo là vòng làm và sửa clip Spine: máy soát lỗi trước, người xem đánh dấu đúng khung cần sửa, trợ lý chỉ sửa chỗ đó.

![Ba bản của một clip đèn lồng: máy báo bốn lỗi, người xem đánh dấu tua đèn, bản sửa chỉ đổi tua đèn](docs/assets/review-loop.webp)

*Mẫu có sẵn trong repo, chạy đúng tốc độ. Bản 1 có bốn lỗi cố ý, bản 2 đã sạch lỗi và có một chỗ được đánh dấu, bản 3 chỉ đổi tua đèn.*

Nhờ trợ lý sửa "tua đèn cứng quá", bạn thường nhận lại một clip mà vài chỗ đã duyệt cũng đổi theo. Vòng này giữ ba điều:

- **Người chốt hình.** Trợ lý không tự duyệt. Bước bàn giao đòi file duyệt đúng bản đang giao.
- **Chỉ sửa chỗ được đánh dấu.** Mỗi dấu gồm khoảng frame, phần hình và ghi chú. Lệnh `compare` so từng frame và báo nếu phần khác bị đổi. Dấu chỉ cho phép đổi chuyển động: phần được đánh dấu mà đổi ảnh, blend mode, kích thước hoặc lưới thì cũng bị báo.
- **Máy soát trước.** Lưới gấp, điểm lặp hở, frame nhảy và thứ tự vẽ được kiểm bằng số trước khi gửi người xem.

| Bước | Ai làm | Kết quả |
| --- | --- | --- |
| 1. Đề bài ngắn | Người và trợ lý | Năm dòng, mỗi dòng kiểm được |
| 2. Dựng hoặc sửa clip | Trợ lý hoặc artist | File JSON mới, bản cũ còn nguyên |
| 3. `check` | Máy | Danh sách lỗi theo frame |
| 4. `preview` và `page` | Người xem | Video 1× và danh sách chỗ cần sửa |
| 5. `brief` rồi sửa | Trợ lý | Chỉ đổi key trong vùng được đánh dấu |
| 6. `compare` | Máy | Xác nhận phần còn lại đứng yên |
| 7. `handoff` | Người duyệt, máy gom file | Bản giao kèm SHA-256 và phần chưa kiểm |

### Xem trước, đánh dấu và bàn giao

Các bước này cần thêm Spine Runtime (bạn tự tải, có giấy phép riêng), Chrome hoặc Edge, và FFmpeg. Lệnh `npm` có sẵn khi cài Node.js. [Cách chuẩn bị](lab/tools/spine-preview/README.md)

```sh
npm install --prefix spine-runtime "@esotericsoftware/spine-webgl@~4.2.0"
python scripts/t3lab.py run spine-preview/preview examples/lantern/lantern-v3.json --output review-v3 --runtime spine-runtime/node_modules/@esotericsoftware/spine-webgl/dist/iife/spine-webgl.js
python scripts/t3lab.py run review-loop/loop page examples/lantern/lantern-v3.json --clip gust --loop --preview review-v3 --lang vi
```

Mở `review-v3/review.html`. Dừng ở một frame, kéo ô quanh một phần, viết ghi chú rồi tải danh sách sửa, hoặc bấm Duyệt để tải `lantern-v3-approval.json`. Chép file đó vào thư mục gốc repo, rồi chạy:

```sh
python scripts/t3lab.py run review-loop/loop handoff examples/lantern/lantern-v3.json --clip gust --loop --approval lantern-v3-approval.json --images examples/lantern/images --preview review-v3 --output handoff-v3
```

[Chạy trọn vòng trên mẫu đèn lồng](examples/lantern/README.md) giải thích từng bước.

![Trang đánh dấu trong trình duyệt, ô cam quanh tua đèn](docs/assets/review-page.png)

## Giới hạn hiện tại

- Đọc JSON của Spine 4.2. Clip dùng IK, transform, path, physics hoặc linked mesh thì công cụ in rõ phần chưa kiểm. `compare` có file dấu cũng không giải constraint. Lệnh lần theo những gì constraint đọc, và báo không đạt khi một thay đổi, ví dụ dời IK target, có thể kéo phần không được đánh dấu, kèm tên phần, khung và constraint. Lệnh không biết phần đó lệch bao xa hay mắt có thấy không. Lệch không quá mức làm tròn khi export thì được bỏ qua, kèm dòng `ROUNDED`.
- Lệnh soát chuỗi PNG cần kênh alpha. Với hiệu ứng render trên nền đen, lệnh báo thiếu alpha rồi bỏ qua phần soát độ sáng, mép và điểm lặp.
- `check` không báo phần chỉ hiện đúng một frame, vì đòn đánh có thể cố ý chớp. Phần mất đi một frame chỉ bị báo khi nó giống một hiệu ứng.
- Máy soát không chấm chuyển động đẹp hay xấu. Công cụ không tách ảnh, không vẽ và không đọc file `.spine`, `.psd`, `.aep`.
- Công cụ không điều khiển Spine, Photoshop, After Effects hay Unity. Clip trong game vẫn cần người mở kiểm.
- Các mẫu còn nhỏ: một đèn lồng chín xương và một quầng sáng. Chưa có mẫu nhân vật, và xem trước clip mới chạy thử trên Windows.
- File duyệt không phải chữ ký. Ai cũng tạo được nó, nên vòng này dựa vào việc người xem tự bấm Duyệt.

## Cài đặt

Có hai cách cài. Chọn một, nếu không cùng một skill sẽ hiện hai lần. Bạn cũng có thể chưa cài và để trợ lý đọc thẳng file skill trong repo.

### Cài dạng plugin

Dùng được với Claude Code và Codex. Chỉ chọn mảng bạn cần:

| Plugin | Skill cho |
| --- | --- |
| `game-art-spine` | Clip và rig Spine, lập ý và nhịp chuyển động |
| `game-art-2d` | Phong cách art, sprite và atlas, Photoshop, bàn giao giữa ứng dụng, Git LFS |
| `game-art-vfx` | Hiệu ứng theo lớp, After Effects |
| `game-art-unity` | Animation, Spine runtime, particle và shader, texture mobile, sắp xếp asset |

Claude Code, trong terminal:

```sh
claude plugin marketplace add tuantt-lab/t3-game-art-lab
claude plugin install game-art-spine@t3-game-art-lab
```

Codex:

```sh
codex plugin marketplace add tuantt-lab/t3-game-art-lab
codex plugin add game-art-spine@t3-game-art-lab
```

Mỗi plugin mang theo một bản chép của repo (khoảng 4 MB) nên có sẵn công cụ soát; công cụ cần Python 3.11 trở lên. Cập nhật trong Claude Code bằng `claude plugin update game-art-spine@t3-game-art-lab`, gỡ bằng `claude plugin uninstall game-art-spine@t3-game-art-lab`.

### Cài bằng bộ cài

Đăng ký cả 17 skill từ bản clone của bạn; plugin không có `t3-help` vì skill đó giải thích bộ cài này. Windows, cho Codex và Claude Code:

```powershell
.\setup.ps1          # xem trước, không ghi gì
.\setup.ps1 -Apply   # cài
.\t3lab doctor       # kiểm
```

macOS, cho Claude Code:

```sh
./setup.sh
./setup.sh --apply
./t3lab.sh doctor
```

Bộ cài thêm skill và một khối có đánh dấu vào file chỉ dẫn chung của trợ lý (`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`), giữ nguyên phần bạn đã viết. Muốn thử trong thư mục riêng, thêm `-TargetHome <thư-mục>` (Windows) hoặc `--home <thư-mục>` (macOS). Cập nhật, gỡ cài, Linux và lỗi thường gặp có trong [hướng dẫn cài đặt](docs/getting-started.md).

### Rồi giao việc như bình thường

Mở phiên trợ lý mới để thấy skill. Skill [`t3-review-loop`](t3/.agents/skills/t3-review-loop/SKILL.md) hướng dẫn trợ lý đi đúng bảy bước ở trên:

> Sửa clip `gust` trong `lantern-v2.json` theo `lantern-v2-marks.json`. Giữ nguyên phần không được đánh dấu.

## Các skill khác

Ngoài vòng soát, repo có 16 skill ngắn mà trợ lý tự nạp khi gặp đúng việc. [Danh mục đầy đủ](t3/README.md)

| Mảng | Nội dung |
| --- | --- |
| Rig Spine | Chia mảnh, mesh, weight, draw order, dọn key, kiểm trước khi xuất. [Skill](t3/.agents/skills/t3-spine-rigging/SKILL.md) |
| Hiệu ứng | Lớp lõi, viền, quầng, hạt, khói, xếp trước sau và nhịp từng lớp. [Skill](t3/.agents/skills/t3-vfx-layers/SKILL.md) |
| Phong cách art | Làm art mới hợp với art có sẵn, kiểm ở cỡ hiển thị. [Skill](t3/.agents/skills/t3-art-direction/SKILL.md) |
| Spine trong Unity | Chọn runtime và renderer, nhập skeleton, kiểm mix, event và skin. [Skill](t3/.agents/skills/t3-spine-unity-runtime/SKILL.md) |
| Unity | [Animation](t3/.agents/skills/t3-unity-animation/SKILL.md), [VFX và shader](t3/.agents/skills/t3-unity-vfx-shaders/SKILL.md), [texture mobile](t3/.agents/skills/t3-unity-mobile-textures/SKILL.md), [sắp xếp asset](t3/.agents/skills/t3-unity-asset-organization/SKILL.md) |
| Art 2D và Photoshop | Tách chữ, logo và mảnh, đặt tên layer, cắt sprite, kiểm màu và alpha, xuất theo lô. [Art 2D](t3/.agents/skills/t3-2d-art-prep/SKILL.md) · [Photoshop](t3/.agents/skills/t3-photoshop-assets/SKILL.md) |
| After Effects | Expression, Render Queue, chuỗi PNG có alpha. [Cơ bản](t3/.agents/skills/t3-after-effects-basics/SKILL.md) · [Scripting](t3/.agents/skills/t3-after-effects-scripting/SKILL.md) |
| Nền tảng và bàn giao | [Lập ý, timing và easing](t3/.agents/skills/t3-animation-fundamentals/SKILL.md), [Git LFS](t3/.agents/skills/t3-git-lfs-assets/SKILL.md), [bàn giao giữa ứng dụng](t3/.agents/skills/t3-cross-app-handoff/SKILL.md), [hỏi cách dùng](t3/.agents/skills/t3-help/SKILL.md) |

Công cụ Python đi kèm: [`rig-check`](lab/tools/rig-check/README.md) soát rig Spine, [`png-check`](lab/tools/png-check/README.md) soát chuỗi PNG và mảnh đã tách, [`motion-study`](lab/tools/motion-study/README.md) tóm tắt nhịp key của một clip, [`animation-authoring`](lab/tools/animation-authoring/README.md) giúp soạn key Spine 4.2 bằng số, [`refs`](lab/refs/README.md) kiểm thư viện tham khảo bằng SHA-256.

Skill viết bằng tiếng Anh cho trợ lý đọc, tài liệu viết bằng tiếng Việt. README và trang cho trợ lý AI có thêm bản tiếng Anh.

## Tài liệu

- [Trang cho trợ lý AI đọc trước](docs/ai-start.vi.md)
- [Mục lục tài liệu](docs/README.md)
- [Cài và cập nhật](docs/getting-started.md)
- [Lộ trình](ROADMAP.md)
- [Kiến trúc](docs/architecture.md)
- [Tối ưu token cho agent](docs/token-efficiency.md)
- [Nhật ký thay đổi](CHANGELOG.md)

## Đóng góp

Rất hoan nghênh báo lỗi, đề xuất và pull request, bằng tiếng Việt hoặc tiếng Anh. Công cụ và test không cần Spine, Photoshop hay Unity. Xem [lộ trình](ROADMAP.md) để chọn việc, [hướng dẫn đóng góp](CONTRIBUTING.md), [quy tắc ứng xử](CODE_OF_CONDUCT.md) và [cách báo lỗi bảo mật](SECURITY.md).

## Giấy phép

[MIT](LICENSE). Spine, Photoshop, After Effects và Unity là sản phẩm của chủ sở hữu tương ứng, có giấy phép riêng và không đi kèm repo này.
