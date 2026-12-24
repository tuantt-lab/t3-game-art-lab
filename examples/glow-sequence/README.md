# Mẫu chuỗi frame hiệu ứng

Một quầng sáng thở theo vòng lặp, dựng từ `glow.png` của [mẫu đèn lồng](../lantern/README.md) bằng cách đổi cỡ và độ mờ. Khung 96×96, dùng để thử [máy soát chuỗi PNG](../../lab/tools/png-check/README.md).

| Thư mục | Nội dung |
| --- | --- |
| `clean/` | 16 frame, không có gì cần báo |
| `faults/` | Ba lỗi cố ý: thiếu frame 5, frame 11 chớp sáng, frame 13–14 bị cắt ở mép phải |

```sh
python scripts/t3lab.py run png-check/sequence examples/glow-sequence/faults --fps 24 --loop
```

```text
15 frames, 96x96, 0.62s at 24 fps; the effect uses 80x67 (58% of the canvas)
ERROR frame-missing   no file for frame 5
WARN  canvas-edge     glow_0013.png, glow_0014.png: the effect touches the right edge and may be cut off
WARN  light-jump      glow_0011.png: brightness is 823 for one frame, about 513 on both sides
sequence: 1 error(s), 2 warning(s)
```

Lệnh trả mã 1. Chạy với `clean` thì kết quả là `sequence: 0 error(s), 0 warning(s)`.
