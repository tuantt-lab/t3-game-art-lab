"""Check a PNG frame sequence before it goes into an atlas, Spine or a game engine.

  sequence.py FOLDER [--fps 24] [--loop]

FOLDER holds one sequence of numbered PNG files, such as an After Effects render.
Files are only read. An `error` breaks the import or the playback. A `warn` is a
place to look at: a hit is allowed to flash.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import re
from statistics import median
import sys
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pngs  # noqa: E402

THERE = 0.05       # share of the strongest frame: below this the effect is still entering or already gone
LIGHT_STEP = 0.25  # share of the brightest frame, gained or lost in one frame
SIZE_STEP = 0.25   # share of the largest frame
RATIO = 3.0        # against the steps around it
SEAM_RATIO = 2.0
QUICK = 4          # frames in which an effect may appear from nothing or vanish
NUMBER = re.compile(r"(\d+)\)?$")  # fx_012, or fx (12) from Windows
GRID = 24          # the picture is averaged on a grid this wide to compare the loop seam


def measure(path: str) -> dict:
    image = pngs.read(path)
    found = pngs.box(image)
    left, top, right, bottom = found or (0, 0, 0, 0)
    alpha = image.alpha
    return {"name": Path(path).name, "size": [image.width, image.height], "alpha": image.has_alpha,
            "opaque": min(alpha) == 255, "box": found, "light": pngs.light(image),
            "side": ((right - left) * (bottom - top)) ** 0.5, "hash": zlib.crc32(image.rgba), "grid": grid(image),
            "touches": [side for side, hit in (("left", left == 0), ("top", top == 0), ("right", right == image.width),
                                               ("bottom", bottom == image.height)) if found and hit]}


def grid(image: pngs.Image) -> list[float]:
    """Average alpha and light in GRID x GRID cells: enough to see a jump, small enough to keep."""
    green = image.rgba[1::4]
    alpha, out = image.alpha, []
    for row in range(GRID):
        rows = range(row * image.height // GRID, max((row + 1) * image.height // GRID, row * image.height // GRID + 1))
        for column in range(GRID):
            a, b = column * image.width // GRID, max((column + 1) * image.width // GRID, column * image.width // GRID + 1)
            cover = shine = 0
            for y in rows:
                start = y * image.width
                part = alpha[start + a:start + b]
                cover += sum(part)
                shine += sum(x * y for x, y in zip(part, green[start + a:start + b])) / 255
            area = len(rows) * (b - a)
            out += [cover / area, shine / area]
    return out


def number(name: str):
    found = NUMBER.search(Path(name).stem)
    return int(found[1]) if found else None


def frames_in(folder: Path) -> list[Path]:
    paths = [path for path in folder.iterdir() if path.suffix.lower() == ".png" and path.is_file()]
    if not paths:
        raise pngs.PngError(f"{folder}: no PNG files")
    plain = sorted(path.name for path in paths if number(path.name) is None)
    if len(paths) > 1 and plain:
        raise pngs.PngError(f"{folder}: every file name needs a frame number at the end, unlike {plain[0]}")
    stems = {NUMBER.sub("", path.stem) for path in paths}
    if len(stems) > 1:
        raise pngs.PngError(f"{folder}: more than one sequence ({short(sorted(stems))}); keep one per folder")
    return sorted(paths, key=lambda path: (number(path.name) or 0, path.name))


def finding(level, kind, names, message):
    return {"level": level, "kind": kind, "files": names, "message": message}


def ramp(values, step, floor):
    """True when step `step` belongs to a quick rise from nothing or a quick fall to nothing."""
    rising = values[step + 1] > values[step]
    at, move = (step, -1) if rising else (step + 1, 1)
    for _ in range(QUICK):
        if values[at] < floor:
            return True
        if not 0 <= at + move < len(values) or values[at + move] >= values[at]:
            return False
        at += move
    return values[at] < floor


def dropout(values, step, floor, share):
    """True when step `step` leads into or out of one nearly empty frame between two strong ones."""
    at = step + 1 if values[step + 1] < values[step] else step
    # A frame with nothing at all is reported as empty-frame.
    return 0 < at < len(values) - 1 and 0 < values[at] < floor and min(values[at - 1], values[at + 1]) >= share


def jumps(values: list[float], numbers: list[int], share: float) -> list[tuple[int, str]]:
    """[(index, text)] for frames that stand out while the effect is on screen.

    A quick entrance from nothing or exit to nothing is not a jump. Missing files make a step look bigger
    than it plays, so steps are counted per frame number.
    """
    peak = max(values, default=0)
    steps = [(b - a) / max(n - m, 1) for a, b, m, n in zip(values, values[1:], numbers, numbers[1:])]
    out: dict[int, str] = {}
    for i, step in enumerate(steps):
        if abs(step) < share * peak or (ramp(values, i, THERE * peak) and not dropout(values, i, THERE * peak, share * peak)):
            continue
        near = [abs(steps[j]) for j in range(max(0, i - 4), min(len(steps), i + 5)) if abs(j - i) > 1]
        if not near or abs(step) <= RATIO * median(near):
            continue
        # One frame that leaves and comes back: name that frame, not the step after it.
        for j, single in ((i - 1, i), (i + 1, i + 1)):
            if 0 <= j < len(steps) and steps[j] * step < 0 and abs(steps[j]) >= share * peak / 2:
                around = (values[single - 1] + values[single + 1]) / 2
                out[single] = f"is {values[single]:.0f} for one frame, about {around:.0f} on both sides"
                break
        else:
            out[i + 1] = f"goes {'up' if step > 0 else 'down'} from {values[i]:.0f} to {values[i + 1]:.0f} in one frame"
    return sorted(out.items())


def inspect(rows: list[dict], loop=False) -> list[dict]:
    out, names = [], [row["name"] for row in rows]
    seen = [number(name) for name in names]
    if len(rows) > 1:
        gaps = [f"{a + 1}" if b == a + 2 else f"{a + 1}-{b - 1}" for a, b in zip(seen, seen[1:]) if b > a + 1]
        if gaps:
            out.append(finding("error", "frame-missing", [], f"no file for frame {', '.join(gaps)}"))
        twice = sorted({b for a, b in zip(seen, seen[1:]) if a == b})
        if twice:
            out.append(finding("error", "frame-twice", [], f"two files for frame {', '.join(map(str, twice))}"))
    size = rows[0]["size"]
    odd = [row["name"] for row in rows if row["size"] != size]
    if odd:
        out.append(finding("error", "canvas-differs", odd, f"not {size[0]}x{size[1]} like the first frame, so the effect will shift"))
    if not any(row["alpha"] for row in rows) or all(row["opaque"] for row in rows):
        out.append(finding("error", "no-transparency", [], "every pixel is opaque; render RGB + Alpha, or use the effect as additive on purpose"))
        return out
    empty = [i for i, row in enumerate(rows) if row["box"] is None]
    if len(empty) == len(rows):
        out.append(finding("error", "all-empty", [], "no visible pixel in any frame"))
        return out
    shown = [i for i in range(len(rows)) if i not in empty]
    inside = [names[i] for i in empty if shown[0] < i < shown[-1]]
    if inside:
        out.append(finding("warn", "empty-frame", inside, "nothing visible between two visible frames"))
    if len(empty) - len(inside):
        out.append(finding("warn", "empty-ends", [names[i] for i in empty if names[i] not in inside], "nothing visible; trim them unless the timing needs them"))
    cut = [row for row in rows if row["touches"]]
    if cut:
        sides = sorted({side for row in cut for side in row["touches"]})
        out.append(finding("warn", "canvas-edge", [row["name"] for row in cut], f"the effect touches the {', '.join(sides)} edge and may be cut off"))
    for kind, what, key, share in (("light-jump", "brightness", "light", LIGHT_STEP), ("size-jump", "visible size", "side", SIZE_STEP)):
        for i, text in jumps([row[key] for row in rows], [n or 0 for n in seen], share):
            out.append(finding("warn", kind, [names[i]], f"{what} {text}"))
    if loop and len(rows) > 2 and not odd:
        if rows[0]["hash"] == rows[-1]["hash"]:
            out.append(finding("warn", "loop-double", [names[-1]], "same picture as the first frame, so the loop holds it twice; drop one"))
        else:
            change = [distance(a["grid"], b["grid"]) for a, b in zip(rows, rows[1:])]
            seam = distance(rows[-1]["grid"], rows[0]["grid"])
            if seam > SEAM_RATIO * max(median(change), 0.25):
                out.append(finding("warn", "loop-seam", [names[-1]], f"the step back to the first frame is {seam / max(median(change), 0.25):.1f}x a normal step"))
    return out


def distance(a, b) -> float:
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def summary(rows: list[dict], fps: float) -> str:
    width, height = rows[0]["size"]
    boxes = [row["box"] for row in rows if row["box"]]
    text = f"{len(rows)} frames, {width}x{height}, {len(rows) / fps:.2f}s at {fps:g} fps"
    if boxes:
        w, h = max(b[2] for b in boxes) - min(b[0] for b in boxes), max(b[3] for b in boxes) - min(b[1] for b in boxes)
        text += f"; the effect uses {w}x{h} ({100 * w * h / (width * height):.0f}% of the canvas)"
    return text


def run(folder: Path, loop=False, jobs=4) -> tuple[list[dict], list[dict]]:
    paths = [str(path) for path in frames_in(folder)]
    workers = min(jobs, os.cpu_count() or 1, len(paths))
    # Small sequences finish sooner than a pool starts.
    if workers < 2 or sum(os.path.getsize(path) for path in paths) < 2_000_000:
        rows = [measure(path) for path in paths]
    else:
        with ProcessPoolExecutor(workers) as pool:
            rows = list(pool.map(measure, paths))
    return rows, inspect(rows, loop)


def short(names: list[str]) -> str:
    return ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--fps", type=float, default=30, help="playback rate, for the duration only (default 30)")
    parser.add_argument("--loop", action="store_true", help="the sequence repeats: also check the seam")
    parser.add_argument("--json", type=Path, help="also write the findings to this file")
    args = parser.parse_args(argv)
    if args.fps <= 0:
        parser.error("--fps must be positive")
    try:
        rows, findings = run(args.folder, args.loop)
        if args.json:
            args.json.write_text(json.dumps({"frames": [{k: v for k, v in row.items() if k != "grid"} for row in rows],
                                             "findings": findings}, indent=1) + "\n", encoding="utf-8")
    except (pngs.PngError, OSError) as error:
        print(f"sequence: {error}", file=sys.stderr)
        return 2
    print(summary(rows, args.fps))
    for item in findings:
        where = f"{short(item['files'])}: " if item["files"] else ""
        print(f"{item['level'].upper():5} {item['kind']:<15} {where}{item['message']}")
    errors = sum(item["level"] == "error" for item in findings)
    print(f"sequence: {errors} error(s), {len(findings) - errors} warning(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
