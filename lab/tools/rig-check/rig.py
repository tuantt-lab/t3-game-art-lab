"""Check a Spine 4.2 JSON export before handoff: images, names, bones, meshes and keys.

  rig.py FILE.json [--images FOLDER] [--fps 30]

The file is only read. An `error` breaks the import or shows a hole in the game.
A `warn` is a place to look at. This does not play the clips: use
review-loop/loop check for folds, seams and jumps.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "review-loop"))
import checks  # noqa: E402
import pose  # noqa: E402

GRID = 0.02   # of a frame; exports round key times to four decimals
SAME = 1e-4
CONSTRAINTS = ("ik", "transform", "path", "physics")


def finding(level, kind, message):
    return {"level": level, "kind": kind, "message": message}


def some(names, limit=4) -> str:
    names = list(names)
    return ", ".join(names[:limit]) + (f" and {len(names) - limit} more" if len(names) > limit else "")


def attachments(data):
    """(skin, slot, name, attachment) for every skin."""
    for skin in data.get("skins") or []:
        for slot, items in (skin.get("attachments") or {}).items():
            for name, item in items.items():
                yield skin.get("name", "default"), slot, name, item


def image_paths(data) -> dict[str, list[str]]:
    """{image path without extension: [attachments that use it]}, sequences expanded."""
    out: dict[str, list[str]] = {}
    for _, slot, name, item in attachments(data):
        if item.get("type", "region") not in ("region", "mesh", "linkedmesh"):
            continue
        path, frames = item.get("path", item.get("name", name)), item.get("sequence")
        names = [path]
        if frames:
            start, digits = int(frames.get("start", 1)), int(frames.get("digits", 0))
            names = [f"{path}{number:0{digits}d}" for number in range(start, start + int(frames.get("count", 1)))]
        for one in names:
            out.setdefault(one, []).append(f"{slot}/{name}")
    return out


def check_images(data, folder: Path) -> list[dict]:
    used = image_paths(data)
    files = {path.relative_to(folder).with_suffix("").as_posix() for path in folder.rglob("*")
             if path.suffix.lower() in (".png", ".jpg", ".jpeg")}
    out = []
    missing = sorted(set(used) - files)
    if missing:
        out.append(finding("error", "image-missing", some(missing)))
        case = {name.lower(): name for name in files}
        wrong = [f"{name} is {case[name.lower()]}" for name in missing if name.lower() in case]
        if wrong:
            out.append(finding("error", "image-case", f"{some(wrong)}; phones and Linux treat these as different files"))
    spare = sorted(files - set(used))
    if spare:
        out.append(finding("warn", "image-unused", some(spare)))
    return out


def check_names(data) -> list[dict]:
    """Slots and keys that ask for an attachment no skin has."""
    have: dict[str, set] = {}
    for _, slot, name, _ in attachments(data):
        have.setdefault(slot, set()).add(name)
    out = []
    lost = [f"{slot['name']}/{slot['attachment']}" for slot in data.get("slots") or []
            if slot.get("attachment") and slot["attachment"] not in have.get(slot["name"], ())]
    if lost:
        out.append(finding("error", "attachment-missing", f"setup pose: {some(lost)}"))
    for clip, lines in (data.get("animations") or {}).items():
        lost = sorted({f"{slot}/{key['name']}" for slot, item in (lines.get("slots") or {}).items()
                       for key in item.get("attachment") or [] if key.get("name") and key["name"] not in have.get(slot, ())})
        if lost:
            out.append(finding("error", "attachment-missing", f"clip {clip}: {some(lost)}"))
    return out


def idle_bones(data) -> list[str]:
    """Bones that move nothing: no image, weight or constraint on them or below them."""
    bones = data["bones"]
    index = {bone["name"]: i for i, bone in enumerate(bones)}
    slots = {slot["name"]: slot["bone"] for slot in data.get("slots") or []}
    busy = set()
    for _, slot, _, item in attachments(data):
        if slot in slots:
            busy.add(index[slots[slot]])
        if item.get("type") in ("mesh", "path", "clipping", "boundingbox"):
            vertices = pose.influences(item, allow_uv_mismatch=item.get("type") == "mesh")
            busy.update(bone for vertex in vertices for bone, _, _, weight in vertex if bone is not None and weight > 0)
    for kind in CONSTRAINTS:
        for item in data.get(kind) or []:
            busy.update(index[name] for name in [*(item.get("bones") or []), item.get("bone"), item.get("target")] if name in index)
    for i in range(len(bones) - 1, -1, -1):  # children come after their parent
        if i in busy and "parent" in bones[i]:
            busy.add(index[bones[i]["parent"]])
    return [bone["name"] for i, bone in enumerate(bones) if i not in busy and "parent" in bone]


def check_meshes(data) -> list[dict]:
    """The mesh checks of review-loop, for every skin."""
    skins = [skin["name"] for skin in data.get("skins") or [] if skin["name"] != "default"]
    out = {}
    for skin in [None, *skins]:
        rig = pose.Rig(data, skin, allow_uv_mismatch=True)
        for item in checks.mesh_structure(rig, report_invalid=True):
            text = f"{item['parts'][0]}/{item['message']}"
            out.setdefault(text, finding(item["level"], item["kind"], f"skin {skin}, {text}" if skin else text))
    return list(out.values())


def timelines(lines):
    """(label, keys) for every timeline of one clip."""
    def walk(value, label):
        if isinstance(value, dict):
            for name, child in value.items():
                yield from walk(child, f"{label}/{name}" if label else name)
        elif isinstance(value, list) and value and all(isinstance(key, dict) for key in value):
            yield label, value
    yield from walk(lines, "")


def off_grid(lines, fps) -> tuple[int, str]:
    count, first = 0, ""
    for label, keys in timelines(lines):
        for key in keys:
            at = float(key.get("time", 0)) * fps
            if abs(at - round(at)) > GRID:
                count += 1
                first = first or f"{label} at frame {at:.2f}"
    return count, first


def flat_keys(lines) -> tuple[int, str]:
    """Bone keys in the middle of a stretch that holds one value: three equal keys, straight curves."""
    count, first = 0, ""
    for bone, channels in (lines.get("bones") or {}).items():
        for channel, keys in channels.items():
            fields = pose.BONE.get(channel)
            if not fields:
                continue
            rows = [[float(key.get(name, default)) for name, default in fields] for key in keys]
            for i in range(1, len(keys) - 1):
                same = all(abs(a - b) < SAME and abs(b - c) < SAME for a, b, c in zip(*rows[i - 1:i + 2]))
                if same and all(level(keys[j].get("curve"), rows[j], len(fields)) for j in (i - 1, i)):
                    count += 1
                    first = first or f"{bone}/{channel} at {float(keys[i].get('time', 0)):g}s"
    return count, first


def level(curve, row, size) -> bool:
    """A curve between equal keys that never leaves their value."""
    if not isinstance(curve, list):
        return True
    return all(abs(curve[field * 4 + handle] - row[field]) < SAME for field in range(size) for handle in (1, 3))


def check_keys(data, fps) -> list[dict]:
    out = []
    for clip, lines in (data.get("animations") or {}).items():
        count, first = off_grid(lines, fps)
        if count:
            out.append(finding("warn", "key-off-grid", f"clip {clip}: {count} key(s) between frames at {fps:g} fps, first {first}"))
        count, first = flat_keys(lines)
        if count:
            out.append(finding("warn", "key-flat", f"clip {clip}: {count} key(s) inside a hold change nothing, first {first}"))
    return out


def inspect(data, images: Path | None, fps: float) -> list[dict]:
    out = check_names(data)
    if images:
        out += check_images(data, images)
    out += check_meshes(data)
    idle = idle_bones(data)
    if idle:
        out.append(finding("warn", "bone-idle", f"{some(idle)}: no image, weight or constraint; keep only if code uses it"))
    return sorted(out + check_keys(data, fps), key=lambda item: item["level"])


def summary(data, fps) -> list[str]:
    rig = pose.Rig(data, allow_uv_mismatch=True)
    meshes = [item for *_, item in attachments(data) if item.get("type") == "mesh"]
    parsed = [pose.influences(item, allow_uv_mismatch=True) for item in meshes]
    weighted = [vertices for vertices in parsed if any(bone is not None for vertex in vertices for bone, *_ in vertex)]
    most = max((len(vertex) for vertices in weighted for vertex in vertices), default=0)
    lines = [f"{len(data['bones'])} bones, {len(data.get('slots') or [])} slots, {len(data.get('skins') or [])} skin(s), "
             f"{len(meshes)} mesh(es) with {sum(map(len, parsed))} vertices, {len(weighted)} weighted"
             + (f" (up to {most} bones per vertex)" if most else "")]
    for name, clip in rig.clips.items():
        keys = sum(len(keys) for _, keys in timelines(clip))
        lines.append(f"clip {name}: {rig.duration(name) * fps:.0f} frames, {keys} keys")
    return lines


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("--images", type=Path, help="images folder of the skeleton: also look for missing and unused files")
    parser.add_argument("--fps", type=float, default=30, help="frame rate of the timeline the clips were keyed on (default 30)")
    parser.add_argument("--json", type=Path, help="also write the findings to this file")
    args = parser.parse_args(argv)
    if args.fps <= 0:
        parser.error("--fps must be positive")
    try:
        if args.images and not args.images.is_dir():
            raise pose.RigError(f"{args.images} is not a folder")
        data = pose.load(args.source)
        findings, lines = inspect(data, args.images, args.fps), summary(data, args.fps)
        if args.json:
            args.json.write_text(json.dumps({"summary": lines, "findings": findings}, indent=1) + "\n", encoding="utf-8")
    except (pose.RigError, OSError) as error:
        print(f"rig: {error}", file=sys.stderr)
        return 2
    except (KeyError, TypeError, IndexError, AttributeError, ValueError) as error:
        print(f"rig: {args.source} is damaged or was edited by hand: {type(error).__name__} {error}", file=sys.stderr)
        return 2
    print("\n".join(lines))
    for item in findings:
        print(f"{item['level'].upper():5} {item['kind']:<18} {item['message']}")
    if not args.images:
        print("NOT CHECKED: image files (add --images FOLDER)")
    errors = sum(item["level"] == "error" for item in findings)
    print(f"rig: {errors} error(s), {len(findings) - errors} warning(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
