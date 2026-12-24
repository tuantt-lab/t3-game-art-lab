"""Read PNG files into RGBA bytes and measure them, with the standard library only.

Covers what game art exports use: 8 or 16 bits, gray, RGB, palette, with or
without alpha, not interlaced. Anything else raises PngError.
"""
from __future__ import annotations

from dataclasses import dataclass
from operator import mul
from pathlib import Path
import struct
import zlib

SIGNATURE = b"\x89PNG\r\n\x1a\n"
CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
VISIBLE = 8  # alpha above this counts as seen
SEEN = bytes(1 if value > VISIBLE else 0 for value in range(256))


class PngError(ValueError):
    """The file is not a PNG this reader supports."""


@dataclass(frozen=True)
class Image:
    width: int
    height: int
    rgba: bytes
    has_alpha: bool  # the file stores transparency, whatever the values are

    @property
    def alpha(self) -> bytes:
        return self.rgba[3::4]


def chunks(data: bytes, name: str):
    cursor = len(SIGNATURE)
    while cursor + 8 <= len(data):
        size, kind = struct.unpack(">I4s", data[cursor:cursor + 8])
        body = data[cursor + 8:cursor + 8 + size]
        if len(body) != size:
            break
        yield kind, body
        if kind == b"IEND":
            return
        cursor += 12 + size
    raise PngError(f"{name}: the file is cut short")


def unfilter(raw: bytes, stride: int, height: int, step: int, name: str) -> bytes:
    if len(raw) < (stride + 1) * height:
        raise PngError(f"{name}: the file is cut short")
    out, before = bytearray(), bytearray(stride)
    for row in range(height):
        start = row * (stride + 1)
        kind, line = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        if kind == 1:
            for i in range(step, stride):
                line[i] = (line[i] + line[i - step]) & 255
        elif kind == 2:
            line = bytearray((a + b) & 255 for a, b in zip(line, before))
        elif kind == 3:
            for i in range(stride):
                left = line[i - step] if i >= step else 0
                line[i] = (line[i] + ((left + before[i]) >> 1)) & 255
        elif kind == 4:
            for i in range(stride):
                a, c = (line[i - step], before[i - step]) if i >= step else (0, 0)
                b = before[i]
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        elif kind:
            raise PngError(f"{name}: unknown row filter {kind}")
        out += line
        before = line
    return bytes(out)


def read(path) -> Image:
    path = Path(path)
    data = path.read_bytes()
    if not data.startswith(SIGNATURE):
        raise PngError(f"{path.name}: not a PNG file")
    header, palette, clear, packed = None, b"", None, []
    for kind, body in chunks(data, path.name):
        if kind == b"IHDR" and len(body) == 13:
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            palette = body
        elif kind == b"tRNS":
            clear = body
        elif kind == b"IDAT":
            packed.append(body)
    if header is None:
        raise PngError(f"{path.name}: no header")
    width, height, depth, color, _, _, interlaced = header
    if not width or not height or (color == 3 and not palette):
        raise PngError(f"{path.name}: damaged header")
    if color not in CHANNELS or interlaced or depth not in (8, 16) or (color == 3 and depth != 8):
        raise PngError(f"{path.name}: {depth}-bit color type {color}{', interlaced' if interlaced else ''} is not supported; "
                       "export 8-bit RGBA without interlacing")
    count, size = CHANNELS[color], depth // 8
    try:
        raw = zlib.decompress(b"".join(packed))
    except zlib.error as error:
        raise PngError(f"{path.name}: damaged image data ({error})") from None
    flat = unfilter(raw, width * count * size, height, count * size, path.name)
    if size == 2:
        flat = flat[::2]
    rgba = bytearray(b"\xff") * (width * height * 4)
    if color == 3:
        table = [bytes((palette[i::3] + bytes(256))[:256]) for i in range(3)]
        for channel in range(3):
            rgba[channel::4] = flat.translate(table[channel])
        if clear:
            rgba[3::4] = flat.translate((clear + b"\xff" * 256)[:256])
    else:
        for channel in range(3):
            rgba[channel::4] = flat[channel if count > 2 else 0::count]
        if color in (4, 6):
            rgba[3::4] = flat[count - 1::count]
        elif clear:
            # One color stands for "transparent" in files without an alpha channel.
            key = clear[1::2] if size == 1 else clear[::2]
            key = key if count == 3 else key * 3
            for i in range(0, len(rgba), 4):
                if rgba[i:i + 3] == key:
                    rgba[i + 3] = 0
    return Image(width, height, bytes(rgba), color in (4, 6) or clear is not None)


def box(image: Image):
    """(left, top, right, bottom) of the visible pixels, right and bottom excluded, or None."""
    seen, width = image.alpha.translate(SEEN), image.width
    first, last = seen.find(1), seen.rfind(1)
    if first < 0:
        return None
    left, right = width, 0
    for row in range(first // width, last // width + 1):
        line = seen[row * width:(row + 1) * width]
        start = line.find(1)
        if start >= 0:
            left, right = min(left, start), max(right, line.rfind(1) + 1)
    return left, first // width, right, last // width + 1


def light(image: Image) -> float:
    """Brightness the image adds to the screen: color times alpha, in full white pixels."""
    alpha = image.alpha
    total = sum(weight * sum(map(mul, image.rgba[channel::4], alpha))
                for channel, weight in enumerate((0.2126, 0.7152, 0.0722)))
    return total / (255 * 255)
