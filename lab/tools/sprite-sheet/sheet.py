"""Pack and split alpha PNG frames, or build a standalone preview at actual size."""
from __future__ import annotations

import argparse
import base64
from contextlib import contextmanager
import json
import math
from pathlib import Path
import re
import struct
import sys
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "png-check"))
import pngs  # noqa: E402


SCHEMA = "lab.sprite-sheet/1"
MAX_SIDE = 8192
BAD_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
DEVICES = {"CON", "PRN", "AUX", "NUL"} | {f"{prefix}{n}" for prefix in ("COM", "LPT") for n in "123456789¹²³"}


class PackError(ValueError):
    """The input PNGs could be read but cannot be packed as requested."""

    def __init__(self, code, location, message):
        super().__init__(message)
        self.finding = {"severity": "error", "code": code, "location": str(location), "message": message}


def read_image(path):
    return pngs.read(path, native=True, max_dimension=MAX_SIDE)


def png_bytes(pixels, width, height, depth):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(data, zlib.crc32(kind)))

    stride = width * 4 * (depth // 8)
    compressor = zlib.compressobj()
    packed = bytearray()
    for row in range(height):
        packed += compressor.compress(b"\0" + pixels[row * stride:(row + 1) * stride])
    packed += compressor.flush()
    return (pngs.SIGNATURE + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, 6, 0, 0, 0))
            + chunk(b"IDAT", packed) + chunk(b"IEND", b""))


def natural_name(path):
    return [int(part) if i % 2 else part for i, part in enumerate(re.split(r"([0-9]+)", path.name.casefold()))], path.name


def check_names(names):
    seen = set()
    for name in names:
        if (not isinstance(name, str) or not name.lower().endswith(".png")
                or BAD_NAME.search(name) or name.split(".")[0].rstrip().upper() in DEVICES
                or name.casefold() in seen):
            raise ValueError(f"unsafe or duplicate frame filename: {name!r}; use distinct portable PNG names")
        seen.add(name.casefold())


def layout(count, cell, gap, limit):
    width, height = cell
    choices = []
    for columns in range(1, min(count, (limit + gap) // (width + gap)) + 1):
        rows = (count + columns - 1) // columns
        sheet = columns * (width + gap) - gap, rows * (height + gap) - gap
        if sheet[1] <= limit:
            choices.append((max(sheet), sheet[0] * sheet[1], columns, rows, sheet))
    if not choices:
        raise PackError("texture-limit", "sheet", f"{count} cells of {width}×{height} with gap {gap} cannot fit "
                        f"within {limit}×{limit}; raise --max-size, reduce padding, or pack shorter sequences")
    return min(choices)[2:]


def origin(index, columns, cell, gap):
    return index % columns * (cell[0] + gap), index // columns * (cell[1] + gap)


def copy_rect(source, source_width, target, target_width, source_xy, target_xy, cell, step):
    sw, tw = source_width * step, target_width * step
    start = source_xy[1] * sw + source_xy[0] * step
    end = target_xy[1] * tw + target_xy[0] * step
    span = cell[0] * step
    for row in range(cell[1]):
        src, dst = start + row * sw, end + row * tw
        target[dst:dst + span] = source[src:src + span]


def outside_spans(canvas, offset, cell, step):
    width, height = canvas
    left, top = offset
    right, bottom = left + cell[0], top + cell[1]
    stride = width * step
    if top:
        yield 0, top * stride
    for row in range(top, bottom):
        if left:
            yield row * stride, row * stride + left * step
        if right < width:
            yield row * stride + right * step, (row + 1) * stride
    if bottom < height:
        yield bottom * stride, height * stride


def pack(folder, fps, gap, limit):
    paths = sorted((p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".png"), key=natural_name)
    if not paths:
        raise ValueError(f"{folder}: no PNG frames")
    check_names(p.name for p in paths)
    boxes = []
    canvas, depth = None, None
    for path in paths:
        image = read_image(path)
        size = (image.width, image.height)
        if not image.has_alpha:
            raise PackError("alpha-missing", path.name, "PNG has no alpha or transparency key; export with transparency")
        if canvas is None:
            canvas, depth = size, image.depth
        elif (size, image.depth) != (canvas, depth):
            raise PackError("frame-format", path.name, f"expected {canvas[0]}×{canvas[1]} at {depth} bits per sample; "
                            "export every frame at the same canvas size and sample depth")
        box = pngs.box(image, include_faint=True)
        if box:
            boxes.append(box)
    left, top, right, bottom = (0, 0, 1, 1) if not boxes else (
        min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
    cell, offset = (right - left, bottom - top), (left, top)
    columns, rows, size = layout(len(paths), cell, gap, limit)
    step = 4 * (depth // 8)
    pixels = bytearray(size[0] * size[1] * step)
    frames = []
    for index, path in enumerate(paths):
        image = read_image(path)
        box = pngs.box(image, include_faint=True)
        if ((image.width, image.height, image.depth, image.has_alpha) != (*canvas, depth, True)
                or (box and not (left <= box[0] and top <= box[1] and box[2] <= right and box[3] <= bottom))):
            raise ValueError(f"{path.name}: source changed while packing; run again after export finishes")
        x, y = origin(index, columns, cell, gap)
        copy_rect(image.rgba, canvas[0], pixels, size[0], offset, (x, y), cell, step)
        frame = {"file": path.name, "rect": [x, y, *cell]}
        outside = b"".join(image.rgba[start:end] for start, end in outside_spans(canvas, offset, cell, step))
        if outside.strip(b"\0"):
            frame["outside_rgba"] = base64.b64encode(zlib.compress(outside)).decode("ascii")
        frames.append(frame)
    meta = {"schema": SCHEMA, "size": size, "canvas": canvas, "depth": depth, "fps": fps,
            "grid": [columns, rows], "cell": cell, "gap": gap, "offset": offset,
            "crop": [left, top, right, bottom], "count": len(frames), "frames": frames}
    return meta, png_bytes(pixels, *size, depth)


def validate_metadata(meta, image):
    def ints(key, length, minimum=0):
        values = meta[key]
        if (not isinstance(values, list) or len(values) != length
                or any(type(n) is not int or not minimum <= n <= MAX_SIDE for n in values)):
            raise ValueError(f"invalid {key} in sheet metadata")
        return values

    if not isinstance(meta, dict) or meta.get("schema") != SCHEMA:
        raise ValueError(f"expected {SCHEMA} metadata")
    canvas, offset, cell = ints("canvas", 2, 1), ints("offset", 2), ints("cell", 2, 1)
    columns, rows = ints("grid", 2, 1)
    gap, count, frames, fps = meta["gap"], meta["count"], meta["frames"], meta["fps"]
    if type(gap) is not int or not 0 <= gap < MAX_SIDE or type(count) is not int or not isinstance(frames, list):
        raise ValueError("invalid gap or frame list in sheet metadata")
    if type(fps) not in (int, float) or not 0 < fps <= 1000:
        raise ValueError("invalid frame rate in sheet metadata")
    left, top = offset
    width, height = cell
    right, bottom = left + width, top + height
    actual_size = (image.width, image.height)
    if (right > canvas[0] or bottom > canvas[1] or ints("crop", 4) != [left, top, right, bottom]
            or tuple(ints("size", 2, 1)) != actual_size or meta["depth"] != image.depth or not image.has_alpha
            or actual_size != (columns * (width + gap) - gap, rows * (height + gap) - gap)
            or not columns * (rows - 1) < count == len(frames) <= columns * rows):
        raise ValueError("sheet and metadata dimensions, crop or frame count disagree")
    for i, frame in enumerate(frames):
        if (not isinstance(frame, dict) or frame.get("rect") != [*origin(i, columns, cell, gap), *cell]
                or any(type(n) is not int for n in frame["rect"])
                or ("outside_rgba" in frame and not isinstance(frame["outside_rgba"], str))):
            raise ValueError(f"invalid rectangle or saved pixels for frame {i + 1}")
    check_names(f["file"] for f in frames)


def load(sheet, metadata):
    image = read_image(sheet)
    meta = json.loads(metadata.read_text(encoding="utf-8"))
    try:
        validate_metadata(meta, image)
    except KeyError as error:
        raise ValueError(f"{metadata.name}: missing {error.args[0]} in sheet metadata") from None
    return meta, image


def restore_outside(frame, pixels, spans, step):
    expected = sum(end - start for start, end in spans)
    decoder = zlib.decompressobj()
    try:
        outside = decoder.decompress(base64.b64decode(frame["outside_rgba"], validate=True), expected + 1)
    except (ValueError, zlib.error) as error:
        raise ValueError(f"{frame['file']}: damaged saved transparent pixels ({error})") from None
    if (len(outside) != expected or not decoder.eof or decoder.unused_data
            or any(any(outside[i::step]) for i in range(3 * step // 4, step))):
        raise ValueError(f"{frame['file']}: invalid saved transparent pixels")
    cursor = 0
    for start, end in spans:
        pixels[start:end] = outside[cursor:cursor + end - start]
        cursor += end - start


@contextmanager
def new_folder(path):
    path.mkdir()
    created = []

    def write(name, data):
        file = path / name
        with file.open("xb") as stream:
            created.append(file)
            stream.write(data)

    try:
        yield write
    except BaseException:
        for file in created:
            file.unlink()
        path.rmdir()
        raise


def split(meta, image, output):
    canvas, cell, offset = meta["canvas"], meta["cell"], meta["offset"]
    step = 4 * (image.depth // 8)
    spans = list(outside_spans(canvas, offset, cell, step))
    with new_folder(output) as write:
        for frame in meta["frames"]:
            pixels = bytearray(canvas[0] * canvas[1] * step)
            copy_rect(image.rgba, image.width, pixels, canvas[0], frame["rect"][:2], offset, cell, step)
            if "outside_rgba" in frame:
                restore_outside(frame, pixels, spans, step)
            write(frame["file"], png_bytes(pixels, *canvas, image.depth))


def preview(meta, sheet, output):
    config = {key: meta[key] for key in ("fps", "canvas", "offset")}
    config["rects"] = [frame["rect"] for frame in meta["frames"]]
    template = Path(__file__).with_name("preview.html").read_text(encoding="utf-8")
    page = template.replace("@CONFIG@", json.dumps(config))
    page = page.replace("@PNG@", base64.b64encode(sheet.read_bytes()).decode("ascii"))
    with output.open("x", encoding="utf-8") as stream:
        stream.write(page)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    packing = commands.add_parser("pack", help="write sheet.png and sheet.json to a new directory")
    packing.add_argument("frames", type=Path)
    packing.add_argument("output", type=Path)
    packing.add_argument("--fps", type=float, default=24)
    packing.add_argument("--padding", type=int, default=2, help="transparent gap between cells (default 2)")
    packing.add_argument("--max-size", type=int, default=4096, help="texture side limit (default 4096)")
    for name, help_text in (("split", "restore original canvas and RGBA samples to a new directory"),
                            ("preview", "write a standalone HTML page")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("sheet", type=Path)
        command.add_argument("metadata", type=Path)
        command.add_argument("output", type=Path)
    for command in commands.choices.values():
        command.add_argument("--json", action="store_true", help="print a JSON result to stdout")
    args = parser.parse_args(argv)
    try:
        if args.command == "pack":
            if (not math.isfinite(args.fps) or not 0 < args.fps <= 1000
                    or not 0 <= args.padding < MAX_SIDE or not 1 <= args.max_size <= MAX_SIDE):
                raise ValueError(f"require 0 < fps ≤ 1000, 0 ≤ padding < {MAX_SIDE}, "
                                 f"and 1 ≤ max-size ≤ {MAX_SIDE}")
            meta, pixels = pack(args.frames, args.fps, args.padding, args.max_size)
            with new_folder(args.output) as write:
                write("sheet.png", pixels)
                write("sheet.json", (json.dumps(meta, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        else:
            meta, image = load(args.sheet, args.metadata)
            if args.command == "split":
                split(meta, image, args.output)
            else:
                preview(meta, args.sheet, args.output)
        report, code = {"operation": args.command, "output": str(args.output), "count": meta["count"],
                        "size": meta["size"], "findings": []}, 0
    except PackError as error:
        report, code = {"findings": [error.finding]}, 1
    except (OSError, ValueError, RecursionError) as error:
        report, code = {"error": str(error)}, 2
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    elif code == 1:
        finding = report["findings"][0]
        print(f"{finding['location']}: {finding['message']}", file=sys.stderr)
    elif code == 2:
        print(f"sheet: {report['error']}", file=sys.stderr)
    else:
        print(f"{args.command}: {meta['count']} frame(s), sheet {meta['size'][0]}×{meta['size'][1]} → {args.output}")
    return code


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
