# Vòng soát clip Spine

Năm lệnh cho một clip Spine 4.2 dạng JSON. Chỉ dùng thư viện chuẩn Python, không cần Spine Editor. Chạy từ thư mục gốc repo. Thêm `--loop` nếu clip lặp.

| Lệnh | Việc | Mã thoát |
| --- | --- | --- |
| `check FILE.json --clip CLIP` | Soát lưới, thứ tự vẽ và chuyển động | 0: không thấy lỗi trong phần đã kiểm, 1: có điểm cần xem |
| `page FILE.json --clip CLIP --preview THƯ_MỤC` | Tạo `review.html` để người xem đánh dấu hoặc duyệt | 2: còn lỗi, video bị thiếu hoặc không phải file, hoặc video của bản khác |
| `brief FILE.json MARKS.json` | In phần cần sửa, kèm xương và key liên quan | |
| `compare CŨ.json MỚI.json [MARKS.json]` | Kiểm chỉ chỗ được đánh dấu thay đổi. Bỏ file dấu để kiểm hình không đổi, ví dụ sau khi dọn key | 1: có thay đổi mà dấu không cho phép, hoặc dấu chưa được sửa |
| `handoff FILE.json --clip CLIP --approval DUYỆT.json --images ẢNH --output THƯ_MỤC` | Gom file bàn giao kèm SHA-256 | 2: chưa duyệt đúng bản này |

```sh
python scripts/t3lab.py run review-loop/loop check examples/lantern/lantern-v1.json --clip gust --loop
```

`page` cần thư mục do [`spine-preview`](../spine-preview/README.md) tạo ra. [Chạy trọn vòng trên mẫu đèn lồng](../../../examples/lantern/README.md)

Khi cần chốt hướng, gửi video demo 1× sau khi xem nhanh. Khi hướng đã chốt, chạy `check` rồi tạo trang đánh dấu theo [vòng soát clip](../../../t3/.agents/skills/t3-review-loop/SKILL.md#3-show-a-direction-demo-then-check-the-agreed-clip).

## Máy soát tìm gì

| Mã | Mức | Nghĩa |
| --- | --- | --- |
| `mesh-fold` | error | Tam giác lật mặt khi clip chạy, texture tự gấp lên nhau |
| `mesh-weight-sum` | error | Tổng weight của đỉnh khác 1 |
| `loop-seam` | error | Frame cuối khác frame đầu |
| `order-effect-over-body` | warn | Quầng sáng, khói hoặc hạt vẽ trên thân. Dựa vào tên, sửa bằng `--body` và `--role` |
| `order-flicker` | warn | Thứ tự vẽ đổi 1–2 frame rồi trở lại |
| `pop` | warn | Một frame nhảy xa hơn hẳn các frame quanh nó |
| `flash` | warn | Hiệu ứng đang hiện thì sáng lên, tối đi hoặc biến mất trong một frame. Đòn đánh có thể cố ý chớp |
| `loop-speed` | warn | Tốc độ đổi đột ngột qua điểm lặp |
| `mesh-unused-vertex` | warn | Đỉnh không thuộc tam giác nào |

`warn` là chỗ cần nhìn, chưa chắc sai. Máy soát không chấm chuyển động đẹp hay xấu.

## Giới hạn

- Bộ tính pose đọc rotate, translate, scale, shear, màu, attachment, deform và draw order. Với IK, transform, path, physics, linked mesh và các chế độ inherit ít dùng, lệnh in `NOT CHECKED`, `NOT PLAYED` hoặc `NOT COMPARED`.
- `check` soát một skin mỗi lần và in tên các skin còn lại. Chạy lại với `--skin TÊN`. `brief` và `compare` không có tuỳ chọn này, nên `compare` in `MISSED` khi phần được đánh dấu chỉ đổi trong skin khác.
- `flash` không báo hiệu ứng chỉ hiện đúng một frame từ trống, vì đòn đánh thường cố ý làm vậy. `flash` chỉ xét phần có tên hoặc blend mode giống hiệu ứng, nên phần thường hiện hoặc mất đúng một frame cũng không bị báo.
- Dấu chỉ cho phép đổi chuyển động của phần đó trong khung đã đánh dấu, kể cả đổi ảnh bằng key và thêm ảnh mới cho key đó. Ảnh, màu gốc, blend mode, kích thước, lưới, weight, tư thế gốc của xương và thứ tự vẽ gốc mà đổi thì `compare` báo `OUTSIDE`. Key màu hai lớp và chuỗi ảnh của phần đó được so theo key, nên key không đổi hình vẫn có thể bị báo.
- `compare` xem mọi frame và mọi key nằm giữa hai frame, sai số 0,05 đơn vị. Không có file dấu thì tính 30 fps. Event, chuỗi ảnh và dữ liệu của mọi skin được so nguyên văn. Không có file dấu thì constraint cũng được so nguyên văn, và dòng `NOT PLAYED` nghĩa là dữ liệu của phần đó giống nhau và xương đứng sau chuyển động như cũ, nhưng lệnh không phát được để xem hình. `NOT COMPARED` nghĩa là chuyển động của phần đó chưa được so.
- Có file dấu thì `compare` không giải constraint mà lần theo thứ tự chạy: xương, path, key hay thông số nào đã đổi, constraint nào đọc nó, constraint đó kéo xương và phần nào, rồi tới constraint kế tiếp.
  - `OUTSIDE ... may have moved at frames ..., pulled by ...` nêu phần không được đánh dấu có thể bị kéo, khung, constraint và nguyên nhân. Mã thoát là 1. `MAYBE` là phần đã đánh dấu, trong khung đã đánh dấu, nên không tính là lỗi.
  - Hai dòng này nói phần đó có thể đã di chuyển, không nói lệch bao nhiêu. Cần chắc thì xem hai bản ở đúng khung đó.
  - Không tính là thay đổi: lệch không quá mức làm tròn khi export (vị trí và góc 0,01, scale 0,001, mix và các số còn lại 0,0005), key thừa có giá trị như cũ, thông số gốc đã bị key của clip ghi đè, thứ tự mới giữa các constraint không chung xương, và constraint không kéo phần nào đang hiện.
  - `ROUNDED` nghĩa là có lệch nhỏ đã được bỏ qua như trên. Chân tay IK gần duỗi thẳng hoặc path dài vẫn có thể xê dịch tới khoảng một đơn vị.
  - Đổi thông số gốc của constraint, tức phần không đặt key được hoặc chưa bị key ghi đè, là đổi rig. Phần bị kéo theo luôn là `OUTSIDE`, kể cả phần đã đánh dấu.
  - Key đặt thẳng lên xương mà IK hoặc path đang điều khiển vẫn được ghi là `changed` hoặc `CHANGED`, dù trong Spine constraint có thể ghi đè nó và hình không đổi.
  - Physics nhớ các khung trước, nên thay đổi được báo tới hết clip hoặc tới key reset kế tiếp. Phần bị ảnh hưởng khi clip lặp lại hoặc nối sang clip khác không được xét.
  - Constraint và xương chỉ bật theo skin được coi như luôn bật, nên có thể báo thừa.
  - Có thể sót phần nằm dưới xương có scale gần 0 mà constraint phóng to lên.
  - Khi rig có constraint, xương, kích thước, vị trí gốc và weight của mọi phần đều phải giữ nguyên, kể cả phần không được đánh dấu.
- `handoff` kiểm file duyệt khớp SHA-256 của JSON. File duyệt không phải chữ ký: ai cũng có thể tạo nó, nên quy trình dựa vào việc người xem tự bấm Duyệt.

Test đối chiếu kết quả với Spine Runtime chính thức khi có Node.js và biến `LAB_SPINE_RUNTIME`. Thiếu một trong hai thì test được bỏ qua.

```sh
python scripts/run_tests.py lab --filter review-loop
```
