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
    depth: int = 8

    @property
    def alpha(self) -> bytes:
        size = self.depth // 8
        return self.rgba[3 * size::4 * size]


def chunks(data: bytes, name: str, *, strict=False):
    cursor = len(SIGNATURE)
    while cursor + 8 <= len(data):
        size, kind = struct.unpack(">I4s", data[cursor:cursor + 8])
        body = data[cursor + 8:cursor + 8 + size]
        if len(body) != size:
            break
        if strict:
            end = cursor + 8 + size
            if end + 4 > len(data):
                break
            if zlib.crc32(body, zlib.crc32(kind)) != int.from_bytes(data[end:end + 4], "big"):
                raise PngError(f"{name}: damaged {kind!r} chunk checksum")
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


def read(path, *, native=False, max_dimension=None) -> Image:
    path = Path(path)
    data = path.read_bytes()
    if not data.startswith(SIGNATURE):
        raise PngError(f"{path.name}: not a PNG file")
    header, palette, clear, packed = None, b"", None, []
    for kind, body in chunks(data, path.name, strict=native):
        if kind == b"IHDR" and len(body) == 13:
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            palette = body
        elif kind == b"tRNS":
            clear = body
        elif kind == b"IDAT":
            packed.append(body)
        elif native and kind == b"acTL":
            raise PngError(f"{path.name}: animated PNG; export individual frames")
    if header is None:
        raise PngError(f"{path.name}: no header")
    width, height, depth, color, compression, filters, interlaced = header
    if not width or not height or compression or filters or (color == 3 and not palette):
        raise PngError(f"{path.name}: damaged header")
    if max_dimension is not None and max(width, height) > max_dimension:
        raise PngError(f"{path.name}: canvas exceeds {max_dimension} pixels per side")
    if color not in CHANNELS or interlaced or depth not in (8, 16) or (color == 3 and depth != 8):
        raise PngError(f"{path.name}: {depth}-bit color type {color}{', interlaced' if interlaced else ''} is not supported; "
                       "export 8-bit RGBA without interlacing")
    count, size = CHANNELS[color], depth // 8
    stride = width * count * size
    expected = (stride + 1) * height
    try:
        decoder = zlib.decompressobj()
        raw = decoder.decompress(b"".join(packed), expected + 1)
    except zlib.error as error:
        raise PngError(f"{path.name}: damaged image data ({error})") from None
    if not decoder.eof or len(raw) != expected or decoder.unused_data:
        raise PngError(f"{path.name}: damaged image data length")
    flat = unfilter(raw, stride, height, count * size, path.name)
    rgba = bytearray(b"\xff") * (width * height * 4 * size)
    if color == 3:
        entries = len(palette) // 3
        if (not 1 <= entries <= 256 or len(palette) % 3 or max(flat) >= entries
                or (clear is not None and not 1 <= len(clear) <= entries)):
            raise PngError(f"{path.name}: damaged palette or palette index")
        table = [palette[i::3] + bytes(256 - entries) for i in range(3)]
        for channel in range(3):
            rgba[channel::4] = flat.translate(table[channel])
        if clear:
            rgba[3::4] = flat.translate((clear + b"\xff" * 256)[:256])
    else:
        rgba = bytearray(flat) if color == 6 else rgba
        if color != 6:
            channels = (0, 0, 0, 1) if color == 4 else (0, 1, 2) if color == 2 else (0, 0, 0)
            for target, source in enumerate(channels):
                for byte in range(size):
                    rgba[target * size + byte::4 * size] = flat[source * size + byte::count * size]
        if clear is not None:
            if color in (4, 6) or len(clear) != 2 * count or (size == 1 and any(clear[::2])):
                raise PngError(f"{path.name}: damaged transparency key")
            # Compare at source precision before reducing samples for existing checks.
            key = clear[1::2] if size == 1 else clear
            for index in range(width * height):
                start = index * count * size
                if flat[start:start + count * size] == key:
                    alpha = (index * 4 + 3) * size
                    rgba[alpha:alpha + size] = bytes(size)
    if not native and size == 2:
        rgba, depth = rgba[::2], 8
    return Image(width, height, bytes(rgba), color in (4, 6) or clear is not None, depth)


def box(image: Image, *, include_faint=False):
    """(left, top, right, bottom) of the visible pixels, right and bottom excluded, or None."""
    if include_faint:
        alpha = image.alpha
        if image.depth == 16:
            alpha = bytes(high | low for high, low in zip(alpha, image.rgba[7::8]))
        seen = alpha.translate(bytes([0]) + bytes([1]) * 255)
    else:
        seen = image.alpha.translate(SEEN)
    width = image.width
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
