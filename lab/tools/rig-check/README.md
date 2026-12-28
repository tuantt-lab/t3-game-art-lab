# Soát rig Spine trước khi bàn giao

Đọc file JSON của Spine 4.2 và thư mục ảnh, rồi báo chỗ sẽ hỏng khi nhập vào game hoặc làm artist khó sửa. Chỉ dùng thư viện chuẩn Python, không cần Spine Editor và không sửa file.

```sh
python scripts/t3lab.py run rig-check/rig examples/lantern/lantern-v3.json --images examples/lantern/images
```

```text
9 bones, 5 slots, 1 skin(s), 1 mesh(es) with 45 vertices, 1 weighted (up to 2 bones per vertex)
clip gust: 96 frames, 61 keys
rig: 0 error(s), 0 warning(s)
```

| Mã | Mức | Nghĩa |
| --- | --- | --- |
| `image-missing`, `image-case` | error | Thiếu file ảnh, hoặc tên khác chữ hoa chữ thường |
| `attachment-missing` | error | Slot hoặc key gọi một attachment không skin nào có |
| `mesh-weight-sum` | error | Tổng weight của đỉnh khác 1 |
| `mesh-triangle`, `mesh-triangle-area`, `mesh-uv-count` | error | Chỉ số tam giác sai, tam giác xẹp trong tư thế gốc trước constraint, hoặc số cặp UV lệch số đỉnh. Chỉ số bắt đầu từ 0 theo [định dạng Spine JSON](https://esotericsoftware.com/spine-json-format#Attachments) |
| `mesh-hull` | warn | Viền ngoài của tam giác không đi đúng thứ tự các đỉnh đầu danh sách, theo số `hull`. Clip vẫn phát được. Mở lại lưới trong Spine Editor để kiểm |
| `mesh-unused-vertex` | warn | Đỉnh không thuộc tam giác nào |
| `image-unused` | warn | Ảnh trong thư mục mà rig không dùng |
| `bone-idle` | warn | Xương không kéo ảnh, weight hay constraint nào. Giữ lại nếu code game cần |
| `key-off-grid` | warn | Key nằm giữa hai frame. Đặt `--fps` đúng với timeline của artist |
| `key-flat` | warn | Key của xương hoặc slot ở giữa đoạn giữ nguyên giá trị, xóa đi hình không đổi |

Mesh được soát trong mọi skin. Diện tích của tam giác có weight cần bộ tính pose hỗ trợ các chế độ inherit của rig. Mã thoát: 0 là sạch, 1 là có điểm cần xem, 2 là không đọc được hoặc file trỏ tới xương, slot không có.

Lệnh không phát clip. Dùng [`review-loop/loop check`](../review-loop/README.md) để tìm lưới gấp, điểm lặp hở và frame nhảy. Sau khi dọn key, dùng `compare` không kèm file dấu để kiểm hình không đổi. Clip phát ở track trên có thể cần cả key phẳng để đè track dưới: [xem trước khi xóa](../../../t3/.agents/skills/t3-spine-rigging/references/keys-and-cleanup.md).

Lệnh không đọc `.spine`, `.skel` hay atlas. Thiếu `--images` thì lệnh in `NOT CHECKED: image files`.

```sh
python scripts/run_tests.py lab --filter rig-check
```
