"""Inspect PSD and PSB layer structure without loading image pixels."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import re
import struct
import sys


COLORS = {0: "Bitmap", 1: "Grayscale", 2: "Indexed", 3: "RGB", 4: "CMYK", 7: "Multichannel",
          8: "Duotone", 9: "Lab"}
WIDE_PSB = set("LMsk Lr16 Lr32 Layr Mt16 Mt32 Mtrn Alph FMsk lnk2 FEid FXid PxSD".split())
ADJUSTMENTS = set("brit levl curv expA vibA hue2 blnc blwh phfl mixr clrL nvrt post thrs grdm selc".split()) | {"hue "}
TYPES = {
    "text": {"tySh", "TySh", "Txt2"},
    "smart-object": {"plLd", "PlLd", "SoLd", "SoLE"},
    "adjustment": ADJUSTMENTS,
    "fill": {"SoCo", "GdFl", "PtFl"},
}
EFFECTS = {"lrFX", "lfx2"}
ARTBOARDS = {"artb", "artd", "abdd"}
SPINE_BLEND = {"norm", "mul ", "scrn", "lddg", "pass"}
NAMING_TAG = re.compile(r"\[(!?[A-Za-z]+)(?::([^\]]*))?\]")
UNSAFE_NAME = re.compile(r'[<>:"\\|?*\x00-\x1f]')
DEVICES = {"CON", "PRN", "AUX", "NUL"} | {f"{prefix}{n}" for prefix in ("COM", "LPT") for n in "123456789¹²³"}


class PsdError(ValueError):
    """A structural read could not be completed."""


class Region:
    def __init__(self, stream, end, label):
        self.stream, self.end, self.label = stream, end, label

    @property
    def remaining(self):
        return self.end - self.stream.tell()

    def ensure(self, length):
        if length > self.remaining:
            raise PsdError(f"{self.label} at byte {self.stream.tell()}: truncated data or invalid length")

    def read(self, length):
        self.ensure(length)
        data = self.stream.read(length)
        if len(data) != length:
            raise PsdError(f"{self.label}: truncated data")
        return data

    def unpack(self, fields):
        spec = struct.Struct(">" + fields)
        return spec.unpack(self.read(spec.size))

    def number(self, field):
        return self.unpack(field)[0]

    def skip(self, length):
        self.ensure(length)
        self.stream.seek(length, os.SEEK_CUR)

    def subregion(self, length, label):
        self.ensure(length)
        return Region(self.stream, self.stream.tell() + length, label)

    def finish(self):
        self.skip(self.remaining)


def tagged_blocks(region, psb):
    while region.remaining:
        head = region.read(min(region.remaining, 4))
        if head[:1] == b"\0":
            # Some writers align global tags to four bytes. Consume only zero padding.
            padding = len(head) - len(head.lstrip(b"\0"))
            if padding > 3:
                raise PsdError(f"{region.label}: invalid tagged block padding")
            region.stream.seek(len(head) * -1 + padding, os.SEEK_CUR)
            continue
        if head not in (b"8BIM", b"8B64"):
            raise PsdError(f"{region.label}: invalid or truncated tagged block signature at byte {region.stream.tell() - len(head)}")
        key = region.read(4).decode("latin1")
        wide = psb and (head == b"8B64" or key in WIDE_PSB)
        length = region.number("Q" if wide else "I")
        body = region.subregion(length, f"{region.label}/{key}")
        yield key, body
        body.finish()


def layer_record(region, psb, record_number):
    top, left, bottom, right, channel_count = region.unpack("iiiiH")
    if right < left or bottom < top:
        raise PsdError(f"layer record {record_number}: inverted layer bounds")
    channels = [region.unpack("hQ" if psb else "hI") for _ in range(channel_count)]
    if region.read(4) != b"8BIM":
        raise PsdError(f"layer record {record_number}: invalid blend mode signature")
    blend = region.read(4).decode("latin1")
    opacity, clipping, flags, _ = region.unpack("BBBB")
    extra = region.subregion(region.number("I"), f"layer record {record_number} extra data")
    mask_size = extra.number("I")
    extra.skip(mask_size)
    extra.skip(extra.number("I"))  # layer blending ranges
    name_length = extra.number("B")
    name = extra.read(name_length).decode("mac_roman")
    extra.skip(-(1 + name_length) % 4)
    tags, section, group_blend = set(), 0, None
    for key, body in tagged_blocks(extra, psb):
        tags.add(key)
        if key == "luni":
            length = body.number("I")
            if length > 65536:
                raise PsdError(f"layer record {record_number}: Unicode layer name exceeds the metadata read limit")
            name = body.read(length * 2).decode("utf-16-be", errors="replace").rstrip("\0")
        elif key in ("lsct", "lsdk"):
            # Photoshop also writes lsdk with the documented lsct divider layout.
            section = body.number("I")
            if body.remaining >= 8:
                signature, value = body.unpack("4s4s")
                if signature == b"8BIM":
                    group_blend = value.decode("latin1")
    kind = next((label for label, keys in TYPES.items() if tags & keys), "layer")
    if section in (1, 2):
        kind = "artboard" if tags & ARTBOARDS else "group"
    elif section == 3:
        kind = "divider"
    layer = {"record": record_number, "name": name, "kind": kind, "bounds": [left, top, right, bottom],
             "visible": not bool(flags & 2), "opacity": opacity, "blend": group_blend or blend,
             "clipping": {0: "base", 1: "clipped"}.get(clipping, clipping),
             "mask": {"pixel": bool(mask_size or any(cid in (-2, -3) for cid, _ in channels)),
                      "vector": bool(tags & {"vmsk", "vsms"})},
             "effects": sorted(tags & EFFECTS), "adjustments": sorted(tags & (ADJUSTMENTS | TYPES["fill"])),
             "tags": sorted(tags), "pixel_data_relevant": (flags & 24) != 24}
    if section in (1, 2):
        layer["expanded"] = section == 1
    return layer, sum(length for _, length in channels)


def read_records(block, psb):
    if not block.remaining:
        return []
    count = abs(block.number("h"))
    block.ensure(count * 34)
    records = []
    channel_bytes = 0
    for number in range(1, count + 1):
        layer, length = layer_record(block, psb, number)
        records.append(layer)
        channel_bytes += length
    block.skip(channel_bytes)
    if block.remaining > 3 or any(block.read(block.remaining)):
        raise PsdError(f"{block.label}: channel lengths do not match the declared layer info size")
    return records


def layer_info(region, psb, depth):
    length_field = "Q" if psb else "I"
    primary = region.subregion(region.number(length_field), "layer info")
    start = region.stream.tell()
    primary.finish()
    alternative = None
    wanted = {16: "Lr16", 32: "Lr32"}.get(depth, "Layr")
    if region.remaining:
        region.skip(region.number("I"))  # global layer mask
        for key, body in tagged_blocks(region, psb):
            if key == wanted and body.remaining:
                alternative = (region.stream.tell(), body.end, body.label)
    if alternative:
        offset, end, label = alternative
        region.stream.seek(offset)
        try:
            return read_records(Region(region.stream, end, label), psb)
        except PsdError as direct_error:
            # An alternate table may already carry its length in the tagged-block header.
            region.stream.seek(offset)
            candidate = Region(region.stream, end, label)
            if candidate.remaining >= struct.calcsize(length_field):
                length = candidate.number(length_field)
                if length == candidate.remaining:
                    return read_records(candidate, psb)
            raise direct_error
    region.stream.seek(start)
    return read_records(primary, psb)


def read_document(stream, size):
    file = Region(stream, size, "PSD header")
    signature, version, reserved, channels, height, width, depth, color = file.unpack("4sH6sHIIHH")
    if signature != b"8BPS" or version not in (1, 2):
        raise PsdError("expected an Adobe PSD or PSB header (version 1 or 2)")
    psb = version == 2
    maximum = 300000 if psb else 30000
    if (any(reserved) or not 1 <= channels <= 56 or not 1 <= width <= maximum or not 1 <= height <= maximum
            or depth not in (1, 8, 16, 32)):
        raise PsdError("invalid document dimensions, channel count or sample depth")
    file.label = "color mode data"
    file.skip(file.number("I"))
    file.label = "image resources"
    file.skip(file.number("I"))
    file.label = "layer and mask information"
    layers = file.subregion(file.number("Q" if psb else "I"), file.label)
    records = layer_info(layers, psb, depth) if layers.remaining else []
    layers.finish()
    file.label = "merged image header"
    if file.remaining == 1 or (not file.remaining and not records):
        raise PsdError("truncated merged image header")
    if file.remaining >= 2 and file.number("H") not in (0, 1, 2, 3):
        raise PsdError("invalid merged image compression code")
    return {"format": "PSB" if psb else "PSD", "canvas": [width, height], "depth": depth,
            "color_mode": COLORS.get(color, f"Unknown ({color})"), "channels": channels}, records


def read_tree(records):
    first = next((layer for layer in records if layer["kind"] in ("group", "artboard", "divider")), None)
    # Read from the folder record toward its bounding divider, presenting each group before its children.
    ordered = reversed(records) if first and first["kind"] == "divider" else records
    roots, stack = [], []
    for layer in ordered:
        if layer["kind"] == "divider":
            if not stack:
                raise PsdError(f"layer record {layer['record']}: unexpected group divider")
            stack.pop()
            continue
        layer["children"] = []
        (stack[-1]["children"] if stack else roots).append(layer)
        if layer["kind"] in ("group", "artboard"):
            stack.append(layer)
            if len(stack) > 128:
                raise PsdError("layer group nesting exceeds the metadata read limit")
    if stack:
        raise PsdError(f"layer record {stack[-1]['record']}: group has no bounding divider")
    return roots


def walk(tree, prefix=()):
    for layer in tree:
        path = (*prefix, layer["name"])
        yield layer, path
        yield from walk(layer["children"], path)


def export_names(name):
    tags = dict(NAMING_TAG.findall(name))
    raw = NAMING_TAG.sub("", name).strip()
    if "path" in tags or "name" in tags:
        raw = tags.get("path") or tags.get("name") or raw
    return tags, raw


def invalid_filename(path):
    # Spine uses "/" as a subfolder separator, including one leading slash for a root path.
    return any(UNSAFE_NAME.search(part) or part.split(".")[0].rstrip().upper() in DEVICES
               for part in path.removeprefix("/").split("/"))


def inspect(document, tree):
    findings = []

    def warn(code, path, message, records=()):
        findings.append({"severity": "warn", "code": code, "path": path, "records": list(records), "message": message})

    if document["color_mode"] != "RGB" or document["depth"] != 8:
        warn("color-format", [], f"{document['color_mode']} at {document['depth']} bits per channel. "
             "Check the target importer and export an RGB 8-bit copy if required.")
    artboard_document = any(layer["kind"] == "artboard" for layer, _ in walk(tree))
    width, height = document["canvas"]

    def inspect_group(layers, parent=()):
        names = defaultdict(list)
        for layer in layers:
            tags, filename = export_names(layer["name"])
            if not layer["visible"] or "ignore" in tags:
                continue
            path = (*parent, layer["name"])
            record = (layer["record"],)
            names[layer["name"]].extend(record)
            group = layer["kind"] in ("group", "artboard")
            if not group and layer["kind"] != "adjustment" and invalid_filename(filename):
                warn("unsafe-filename", path, f"{filename!r} has characters or a name reserved on Windows. "
                     "Rename it or set a portable output path before export.", record)
            left, top, right, bottom = layer["bounds"]
            if layer["kind"] == "layer" and layer["pixel_data_relevant"] and not tags.keys() & {"overlay", "placeholder", "origin"}:
                if right == left or bottom == top:
                    warn("empty-layer", path, "The stored pixel bounds have zero area. Check that this layer "
                         "contains the intended image before exporting it.", record)
                elif not artboard_document and (right <= 0 or bottom <= 0 or left >= width or top >= height):
                    warn("outside-canvas", path, "The stored bounds lie wholly outside the canvas. Check its "
                         "placement if this layer should appear in a canvas-sized export.", record)
            if (layer["blend"] not in SPINE_BLEND and layer["kind"] != "adjustment"
                    and layer["clipping"] == "base" and not tags.keys() & {"merge", "overlay"}):
                warn("spine-blend", path, f"Spine has no slot blend mode for Photoshop key {layer['blend']!r}. "
                     "Compare a test import and bake the blend if the result differs.", record)
            if group and "merge" not in tags:
                inspect_group(layer["children"], path)
        for name, records in names.items():
            if len(records) > 1:
                warn("duplicate-name", (*parent, name), "Visible siblings share this layer name. Check their "
                     "output names and use distinct names or paths if they export separately.", records)

    inspect_group(tree)
    return findings


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", type=Path)
    parser.add_argument("--json", action="store_true", help="print a JSON report to stdout")
    args = parser.parse_args(argv)
    try:
        with args.document.open("rb") as stream:
            document, records = read_document(stream, os.fstat(stream.fileno()).st_size)
        tree = read_tree(records)
        findings = inspect(document, tree)
    except (OSError, PsdError) as error:
        if args.json:
            print(json.dumps({"file": str(args.document), "error": str(error)}, ensure_ascii=False))
        else:
            print(f"{args.document}: {error}", file=sys.stderr)
        return 2
    limits = "Layer metadata only; pixel, mask, effect, and text payloads were not decoded."
    if args.json:
        print(json.dumps({"file": str(args.document), "document": document, "layers": tree,
                          "findings": findings, "scope": limits}, ensure_ascii=False))
    else:
        print(f"{document['format']} {document['canvas'][0]}x{document['canvas'][1]}, "
              f"{document['color_mode']}, {document['depth']} bits/channel")
        for layer, path in walk(tree):
            masks = ", ".join(key for key, present in layer["mask"].items() if present) or "none"
            print(f"{'  ' * (len(path) - 1)}{layer['name']!r} [{layer['kind']}, record {layer['record']}] "
                  f"bounds {layer['bounds']}, {'visible' if layer['visible'] else 'hidden'}, "
                  f"opacity {layer['opacity']}/255, blend {layer['blend']!r}, clipping {layer['clipping']}, "
                  f"mask {masks}, effects {layer['effects']}, adjustments {layer['adjustments']}")
        for finding in findings:
            where = " / ".join(repr(part) for part in finding["path"]) or args.document.name
            print(f"warn [{finding['code']}] {where} {finding['records']}: {finding['message']}")
        print(limits)
        print(f"psd: {len(findings)} warning(s)")
    return int(bool(findings))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
