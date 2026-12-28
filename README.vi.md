# Game Art Lab

[English](README.md) · **Tiếng Việt**

**Skill và công cụ soát art game 2D, từ layer Photoshop đến rig và clip Spine, hiệu ứng đã render và prefab particle Unity.**

<p align="center"><img src="docs/assets/chest-open.webp" alt="Rương gỗ rung rồi bật mở trong tia vàng, tung mười hai viên đá và đồng xu" width="900"></p>

<table>
  <tbody>
    <tr>
      <td width="33%"><a href="examples/chest/README.md#marked-spine-revision"><img src="docs/assets/chest-review.webp" width="320" alt="Trang đánh dấu đồng xu nghiêng ở khung 58"></a><br><a href="examples/chest/README.md#marked-spine-revision">Đánh dấu chỗ sửa clip Spine</a> rồi so các khung đã đổi.</td>
      <td width="33%"><a href="examples/chest/README.md#spine-rig"><img src="docs/assets/chest-rig.webp" width="320" alt="Dáng rương mở cạnh kết quả soát rig"></a><br><a href="examples/chest/README.md#spine-rig">Soát rig Spine</a> để tìm lỗi ảnh, xương, lưới và key.</td>
      <td width="33%"><a href="examples/chest/README.md#photoshop-layers"><img src="docs/assets/chest-psd.webp" width="320" alt="Các phần rương đã tách cạnh ba cảnh báo từ psd-check"></a><br><a href="examples/chest/README.md#photoshop-layers">Chuẩn bị mảnh tách và soát layer PSD</a> trước khi xuất.</td>
    </tr>
    <tr>
      <td><a href="examples/chest/README.md#burst-and-sprite-sheet"><img src="docs/assets/chest-burst.webp" width="320" alt="Sprite sheet nổ sáng được xem trên nền tối, sáng và ca rô"></a><br><a href="examples/chest/README.md#burst-and-sprite-sheet">Ghép hiệu ứng thành sprite sheet</a> rồi xem trên ba nền.</td>
      <td><a href="examples/chest/README.md#unity-particles"><img src="docs/assets/chest-particles.webp" width="320" alt="Báo cáo prefab ghi một burst và ô material trống"></a><br><a href="examples/chest/README.md#unity-particles">Soát particle Unity</a> trong prefab dạng text.</td>
      <td><a href="examples/chest/README.md#cutout-edges"><img src="docs/assets/chest-cutout.webp" width="320" alt="Mảnh rương được png-check phóng trên nền tối, sáng và xanh"></a><br><a href="examples/chest/README.md#cutout-edges">Soi mép ảnh đã tách</a> để tìm viền hoặc pixel thừa.</td>
    </tr>
  </tbody>
</table>

## Thử trong một phút

Cần Git và Python 3.11 trở lên.

```sh
git clone https://github.com/tuantt-lab/t3-game-art-lab.git
cd t3-game-art-lab
python scripts/t3lab.py run rig-check/rig examples/chest/chest.json --images examples/chest/images
```

Mẫu cho kết quả `rig: 0 error(s), 0 warning(s)`. Dùng `python3` nếu máy không có lệnh `python`. [Chạy các lệnh còn lại trên mẫu rương](examples/chest/README.md) hoặc [thử trọn vòng sửa clip Spine](examples/lantern/README.md).

## Giới hạn hiện tại

- Công cụ đọc JSON Spine 4.2, cấu trúc layer PSD/PSB, PNG và thiết lập particle ghi trực tiếp trong prefab Unity dạng text.
- Công cụ không đọc `.spine`, `.skel`, `.aep`, không giải nén pixel PSD và không mở hay điều khiển Spine, Photoshop, After Effects hoặc Unity.
- Người xem chốt art và chuyển động. Xem [giới hạn với constraint, alpha PNG và prefab kế thừa](docs/ai-start.vi.md#giới-hạn-thật).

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

Mỗi plugin mang theo một bản chép của repo nên có sẵn công cụ soát; công cụ cần Python 3.11 trở lên. Cập nhật trong Claude Code bằng `claude plugin update game-art-spine@t3-game-art-lab`, gỡ bằng `claude plugin uninstall game-art-spine@t3-game-art-lab`.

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

Xem [danh mục skill](t3/README.md), [hướng dẫn dùng cùng trợ lý](docs/ai-start.vi.md) và [các mẫu khác](examples/README.md).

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
