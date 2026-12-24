"""Check separated layers: straight cuts, stray specks and a leftover background color on the edges.

  cutout.py FOLDER_OR_FILES... [--page REVIEW.html]

Files are only read. The numbers find places to look at; `--page` puts every
piece on dark, light and green, enlarged, because an edge is judged by eye.
"""
from __future__ import annotations

import argparse
import base64
from html import escape
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pngs  # noqa: E402

SOLID = 250
STRAIGHT = 0.25     # share of the side that ends in one hard line on the canvas border
SPECK = 0.002       # share of the largest island
FRINGE_STEP = 60    # of 255, against the solid pixels beside it
FRINGE = 0.05       # share of the edge pixels that could be compared


def finding(kind, message):
    return {"level": "warn", "kind": kind, "message": message}


def longest(line: bytes) -> int:
    """Longest run of solid pixels."""
    return max(map(len, bytes(1 if value >= SOLID else 0 for value in line).split(b"\0")), default=0)


def straight_cuts(image: pngs.Image) -> list[str]:
    alpha, width = image.alpha, image.width
    sides = {"left": alpha[::width], "top": alpha[:width], "right": alpha[width - 1::width], "bottom": alpha[-width:]}
    return [f"{side} ({longest(line)} px)" for side, line in sides.items() if longest(line) >= max(8, STRAIGHT * len(line))]


def islands(image: pngs.Image) -> list[tuple[int, tuple[int, int]]]:
    """[(pixels, (x, y) of the first one)] for each group of touching visible pixels, largest first."""
    seen, width = image.alpha.translate(pngs.SEEN), image.width
    parent: list[int] = []
    size: list[int] = []
    first: list[tuple[int, int]] = []

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    above: list[tuple[int, int, int]] = []
    for y in range(image.height):
        line, row, start = seen[y * width:(y + 1) * width], [], 0
        while (start := line.find(1, start)) >= 0:
            end = line.find(0, start)
            end = width if end < 0 else end
            label = len(parent)
            parent.append(label)
            size.append(end - start)
            first.append((start, y))
            for a, b, other in above:
                if a <= end and b >= start:  # diagonal neighbours touch
                    one, two = root(other), root(label)
                    if one != two:
                        parent[two] = one
                        size[one] += size[two]
            row.append((start, end, label))
            start = end
        above = row
    return sorted(((size[i], first[i]) for i in range(len(parent)) if parent[i] == i), reverse=True)


def fringe(image: pngs.Image) -> tuple[int, int, str]:
    """(edge pixels off color, edge pixels compared, 'lighter' or 'darker')."""
    alpha, rgba, width, height = image.alpha, image.rgba, image.width, image.height
    off = compared = brighter = 0
    for i, value in enumerate(alpha):
        if not pngs.VISIBLE < value < SOLID:
            continue
        x, y = i % width, i // width
        near = [j for ny in range(max(0, y - 2), min(height, y + 3)) for nx in range(max(0, x - 2), min(width, x + 3))
                if alpha[j := ny * width + nx] >= SOLID]
        if not near:
            continue
        compared += 1
        # Outlines and shading differ inside the piece, so the closest solid color counts.
        gap = min(([rgba[i * 4 + c] - rgba[j * 4 + c] for c in range(3)] for j in near), key=lambda d: max(map(abs, d)))
        if max(map(abs, gap)) > FRINGE_STEP:
            off += 1
            brighter += sum(gap) > 0
    return off, compared, "lighter" if brighter * 2 > off else "darker"


def inspect(image: pngs.Image) -> list[dict]:
    if not image.has_alpha or min(image.alpha) == 255:
        return [finding("no-transparency", "a full rectangle: the background is still in the picture")]
    groups = islands(image)
    if not groups:
        return [finding("empty", "no visible pixel")]
    out = []
    cuts = straight_cuts(image)
    if cuts:
        out.append(finding("straight-cut", f"ends in a hard line on the {', '.join(cuts)}; is the drawing cut off there?"))
    specks = [(size, at) for size, at in groups[1:] if size < max(4, SPECK * groups[0][0])]
    if specks:
        where = ", ".join(f"({x}, {y})" for _, (x, y) in specks[:3])
        out.append(finding("specks", f"{len(specks)} loose bit(s) away from the piece, first at {where}"))
    off, compared, side = fringe(image)
    if compared and off > FRINGE * compared:
        out.append(finding("fringe", f"{100 * off / compared:.0f}% of the soft edge is {side} than the color beside it: old background?"))
    return out


PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><title>Cutout review</title>
<style>body{font:14px system-ui;margin:24px;background:#777;color:#fff}section{margin-bottom:32px}
.row{display:flex;gap:8px;overflow:auto}.row div{padding:16px;border-radius:6px}img{image-rendering:pixelated;display:block}
.a{background:#16181d}.b{background:#f4f4f2}.c{background:#3fae5a}li{margin:2px 0}</style>
<h1>Cutout review</h1><p>Look for: background color left on the edge, stepped edges, bits of a neighbour, outlines that stop.</p>
"""


def page(rows, zoom: int) -> str:
    out = [PAGE]
    for path, image, findings in rows:
        source = "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()
        notes = "".join(f"<li>{escape(item['kind'])}: {escape(item['message'])}</li>" for item in findings)
        cells = "".join(f'<div class="{name}"><img src="{source}" width="{image.width * zoom}" alt=""></div>' for name in "abc")
        out.append(f"<section><h2>{escape(path.name)} ({image.width}x{image.height}, shown {zoom}x)</h2><ul>{notes}</ul>"
                   f'<div class="row">{cells}</div></section>')
    return "\n".join(out) + "</html>\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="+", type=Path, help="PNG files or folders of PNG files")
    parser.add_argument("--page", type=Path, help="write a page that shows the pieces on three backgrounds")
    parser.add_argument("--zoom", type=int, default=3, help="enlargement on that page (default 3)")
    parser.add_argument("--json", type=Path, help="also write the findings to this file")
    args = parser.parse_args(argv)
    if args.zoom < 1:
        parser.error("--zoom must be 1 or more")
    try:
        if args.page and args.page.exists():
            raise pngs.PngError(f"{args.page} already exists; choose a new file")
        files = [file for path in args.paths for file in (
            sorted(item for item in path.iterdir() if item.suffix.lower() == ".png") if path.is_dir() else [path])]
        if not files:
            raise pngs.PngError("no PNG files there")
        rows = []
        for path in files:
            image = pngs.read(path)
            rows.append((path, image, inspect(image)))
        if args.page:
            args.page.write_text(page(rows, args.zoom), encoding="utf-8")
        if args.json:
            args.json.write_text(json.dumps([{"file": path.name, "size": [image.width, image.height], "findings": found}
                                             for path, image, found in rows], indent=1) + "\n", encoding="utf-8")
    except (pngs.PngError, OSError) as error:
        print(f"cutout: {error}", file=sys.stderr)
        return 2
    for path, _, found in rows:
        for item in found:
            print(f"WARN  {item['kind']:<15} {path.name}: {item['message']}")
    total = sum(len(found) for *_, found in rows)
    print(f"cutout: {len(rows)} piece(s), {total} warning(s)")
    if args.page:
        print(f"open {args.page} and look at every edge")
    return 1 if total else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
