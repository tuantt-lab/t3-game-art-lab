# Soát Particle System trong prefab Unity

Đọc prefab Unity dạng text để xem đường dẫn GameObject, Looping, Duration, Max Particles, Play on Awake, emission, render mode, GUID vật liệu và sorting. Lệnh chỉ dùng thư viện chuẩn Python và không mở Unity.

```sh
python scripts/t3lab.py run unity-particle-check/particles effect.prefab --project PROJECT_ROOT --json
```

Bỏ `--project` nếu chỉ cần đọc các giá trị trong prefab. Nếu lập chỉ mục kéo dài quá ba giây, lệnh in một dòng tiến độ ra stderr. Dùng `--one-shot` nếu hiệu ứng theo thiết kế chỉ phát một lần. `--particle-limit` đặt ngưỡng kiểm Max Particles, mặc định là 10000.

| Mã | Mức | Cách xử lý |
| --- | --- | --- |
| `missing-script` | error | MonoBehaviour cục bộ có `m_Script` rỗng. Gán lại script hoặc xóa component |
| `empty-component-slot` | warn | Kiểm slot component rỗng trong Inspector, vì dữ liệu không cho biết kiểu đã mất |
| `empty-material` | warn | Kiểm vật liệu hạt hoặc trail đang dùng và gán nếu code không cấp vật liệu khi chạy |
| `unresolved-material-guid`, `unresolved-texture-guid`, `unresolved-sprite-guid`, `unresolved-script-guid` | warn | Kiểm asset và file `.meta` trong project, có thể cần khôi phục hoặc gán lại |
| `loop-in-one-shot` | warn | Kiểm hệ tự phát, đang lặp và nằm dưới hệ cha tự phát đúng một burst, hoặc trong prefab đã khai báo `--one-shot`. Hệ được Sub Emitters đang bật trỏ tới được miễn kiểm này |
| `high-particle-limit` | warn | Đo số hạt đang hoạt động bằng Profiler trước khi giảm giới hạn |
| `renderer-no-mesh` | warn | Mesh mode đang bật, cả bốn ô mesh được lưu đều rỗng và trail tắt. Gán mesh hoặc chọn Billboard nếu cần vẽ |

Mã thoát 0 khi không có điểm cần xem, 1 khi có cảnh báo hoặc lỗi, 2 khi không đọc được file. Dùng Force Text trong Unity để lưu prefab dạng text. Giá trị mà file không ghi hoặc lệnh không nhận ra hiện dưới dạng `null` trong JSON.

Khi có `--project`, lệnh đọc GUID từ file `.meta` trong `Assets`, `Packages` và `Library/PackageCache`. Asset mặc định của Unity và GUID của package đã tìm thấy được bỏ qua trong kiểm GUID thiếu. Nếu package chưa có ở project hoặc chưa xác định được độ phủ, lệnh ghi giới hạn kiểm thay vì báo GUID thiếu. Texture được kiểm từ slot lưu trong vật liệu `.mat` dạng text của project, còn việc shader có dùng slot ở runtime cần xem trong Unity. Chế độ `None`, trail tắt, GameObject inactive và prefab dùng script để phát có thể là lựa chọn có chủ ý.

Lệnh liệt kê phần ghi trực tiếp trong file. Mỗi prefab variant, prefab lồng và tham chiếu rút gọn có mục chưa kiểm riêng. Đọc prefab nguồn nếu cần xem dữ liệu gốc và dùng Inspector để xem kết quả sau khi áp override. Lệnh không chạy script, dựng hình, đọc sub-asset theo fileID hoặc đo hiệu năng.

```sh
python scripts/run_tests.py lab --filter unity-particle-check
```

[Định dạng UnityYAML](https://docs.unity.com/en-us/engine/6000.3/manual/working-with-scenes/text-scene-format/format-description) · [Prefab và override](https://docs.unity.com/en-us/engine/6000.3/manual/working-with-scenes/text-scene-format/yaml-prefab-serialization) · [Renderer module](https://docs.unity.com/en-us/engine/6000.0/manual/visual-effects/particle-systems/particle-system-modules/part-sys-renderer-module) · [Sub Emitters](https://docs.unity.com/en-us/engine/6000.5/manual/visual-effects/particle-systems/particle-system-modules/part-sys-sub-emit-module)
