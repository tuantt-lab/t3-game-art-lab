# Xem clip Spine đúng tốc độ

Biến JSON Spine 4.2 và ảnh thành video MP4 chạy 1×, một ảnh tổng hợp pose và GIF nếu cần. File nguồn chỉ được đọc.

```sh
python scripts/t3lab.py run spine-preview/preview examples/lantern/lantern-v2.json --output review-v2 --gif
```

Thư mục `--output` phải chưa tồn tại. Ảnh được tìm theo thứ tự: `--images` hoặc `--atlas`, file `.atlas` cùng tên, rồi thư mục `images` ghi trong JSON.

Khi đọc atlas, lệnh bỏ khoảng trắng cuối dòng, giữ dòng trống phân cách trang và giữ dấu cách, dấu tiếng Việt trong tên. Nếu ảnh trang không tải được, lệnh nêu tên file ảnh.

## Cần chuẩn bị

| Thứ cần | Cách lấy | Chỉ đường dẫn |
| --- | --- | --- |
| Spine Runtime | `npm install --prefix spine-runtime @esotericsoftware/spine-webgl@~4.2.0`, file nằm ở `spine-runtime/node_modules/@esotericsoftware/spine-webgl/dist/iife/spine-webgl.js` | `--runtime` hoặc `LAB_SPINE_RUNTIME` |
| Chrome, Edge hoặc Chromium | Bản cài thông thường | `--browser` hoặc `T3LAB_BROWSER` |
| FFmpeg có libx264 | [ffmpeg.org](https://ffmpeg.org/download.html) | `--ffmpeg`, mặc định lấy từ PATH |

Repo không kèm Spine Runtime vì nó có giấy phép riêng. Đọc [Spine Runtimes License](https://esotericsoftware.com/spine-runtimes-license) trước khi dùng trong sản phẩm. Để thư mục runtime ngoài Git.

## Script tự viết

Script Python dựng ảnh hay video bằng trình duyệt nên mở Chrome qua [`headless_chrome.py`](../headless_chrome.py), đừng tự gọi `chrome.exe`:

```python
import sys
sys.path.insert(0, "<thư mục repo>/lab/tools")
import headless_chrome

with headless_chrome.session("--screenshot=C:/shots/a.png", "--window-size=1280,720", url) as chrome:
    chrome.wait(60)
```

Trên Windows, Chrome mở với hồ sơ trắng sẽ thử đăng nhập tài khoản máy bằng mật khẩu trống, và Windows tính đó là một lần nhập sai. Máy có ngưỡng khóa thì mở nhiều lần có thể làm tài khoản bị khóa. Module ghi sẵn hồ sơ để Chrome bỏ qua bước thử này. Nó cũng đóng Chrome cùng mọi process con khi xong, khi lỗi hoặc khi script bị tắt ngang, rồi xóa hồ sơ tạm. Hồ sơ còn sót sau khi bị tắt ngang được lượt sau dọn. Script cần thư mục tạm riêng thì dùng `lab_temp.folder("tên-")` để được dọn theo cách đó.

## Giới hạn

Clip được phát một mình, từ setup pose, không mix. Kết quả trong Spine Editor và trong game cần kiểm riêng.
