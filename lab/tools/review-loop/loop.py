"""Review loop for a Spine 4.2 clip: check, mark, change only what was marked, hand off.

  loop.py check   FILE.json --clip CLIP [--loop]          numeric checks before a person looks
  loop.py page    FILE.json --clip CLIP --preview FOLDER  review page: step to a frame, mark it, or approve
  loop.py brief   FILE.json MARKS.json                    what to change, with the bones and keys behind it
  loop.py compare BEFORE.json AFTER.json [MARKS.json]     prove that only the marked motion changed, or nothing at all
  loop.py handoff FILE.json --clip CLIP --approval APPROVAL.json --images DIR --output NEW_FOLDER

Everything here uses the Python standard library. `page` needs the folder that
spine-preview writes. Input files are only read.
"""
from __future__ import annotations

import argparse
from bisect import bisect_right
import hashlib
import json
import operator
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checks  # noqa: E402
import layers  # noqa: E402
import pose  # noqa: E402
import pulls  # noqa: E402

HERE = Path(__file__).resolve().parent
MARKS = "t3.review-marks/1"
MOVED = 0.05      # world units
TINT = 1 / 255
# Read by games but not by the sampler, so compared as plain data.
UNSAMPLED = ("events", "ik", "transform", "path", "physics")
# Attachment fields the sampler turns into points, and two that only the editor uses.
SAMPLED = {"x", "y", "rotation", "scaleX", "scaleY", "width", "height", "vertices", "name", "hull", "edges"}


class LoopError(ValueError):
    pass


def sha256(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def frame_text(frames) -> str:
    first, last = frames
    return f"frame {first}" if first == last else f"frames {first}-{last}"


def new_folder(path: Path) -> Path:
    if path.exists():
        raise LoopError(f"{path} already exists; choose a new folder")
    path.mkdir(parents=True)
    return path


def read_marks(path, source: Path, rig: pose.Rig, *, decision=None) -> dict:
    """Marks are only valid for the exact file the person looked at."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise LoopError(f"cannot read {path}: {error}") from None
    if not isinstance(data, dict) or data.get("schema") != MARKS:
        raise LoopError(f"{path} was not saved by the review page")
    if data.get("sourceSha256") != sha256(source):
        raise LoopError(f"{path} was made for another version of {source.name}; review this version again")
    if decision and data.get("decision") != decision:
        raise LoopError(f"{path} says {data.get('decision')!r}, not {decision!r}")
    last = len(rig.frames(data.get("clip"), data.get("fps", 30))) - 1
    for mark in data.get("marks") or []:
        first, end = mark["frames"]
        if not 0 <= first <= end <= last:
            raise LoopError(f"mark {mark['frames']} is outside the clip (0-{last})")
        if not mark.get("parts") or set(mark["parts"]) - set(rig.slot_index):
            raise LoopError(f"mark at {frame_text(mark['frames'])} names no part of this skeleton")
    return data


def report_checks(rig, args) -> list[dict]:
    overrides = []
    for item in args.role:
        pattern, _, role = item.partition("=")
        if role not in layers.ROLES:
            raise LoopError(f"--role needs PART=role, one of {', '.join(layers.ROLES)}: {item}")
        overrides.append((pattern, role))
    return checks.run(rig, args.clip, fps=args.fps, loop=args.loop, body=args.body, overrides=overrides)


def show_checks(findings, rig) -> None:
    for item in findings:
        print(f"{item['level'].upper():5} {item['kind']:<22} {frame_text(item['frames'])}, {', '.join(item['parts'])}: {item['message']}")
    if rig.limits:
        print("NOT CHECKED: " + ", ".join(rig.limits))
    if rig.other_skins:
        print(f"NOT CHECKED: skin {', '.join(rig.other_skins)} (run check again with --skin NAME)")
    errors = sum(item["level"] == "error" for item in findings)
    print(f"check: {errors} error(s), {len(findings) - errors} warning(s)")


def do_check(args) -> int:
    rig = pose.Rig(pose.load(args.source), args.skin)
    findings = report_checks(rig, args)
    if args.json:
        args.json.write_text(json.dumps({"source": args.source.name, "sourceSha256": sha256(args.source), "clip": args.clip,
                                         "findings": findings, "notChecked": rig.limits + [f"skin {name}" for name in rig.other_skins]}, indent=1) + "\n", encoding="utf-8")
    show_checks(findings, rig)
    return 1 if findings else 0


def do_page(args) -> int:
    rig = pose.Rig(pose.load(args.source), args.skin)
    try:
        report = json.loads((args.preview / "preview.json").read_text(encoding="utf-8"))
        video = report["media"][args.clip]["video"]
    except (OSError, ValueError, KeyError) as error:
        raise LoopError(f"{args.preview} has no preview of {args.clip!r}: {error}") from None
    if report["sourceSha256"] != sha256(args.source):
        raise LoopError(f"{args.preview} shows another version of {args.source.name}; make the preview again")
    if not (args.preview / video).is_file():
        raise LoopError(f"preview video is missing or not a file: {args.preview / video}; make the preview again")
    args.fps = report["fps"]
    findings = report_checks(rig, args)
    errors = [item for item in findings if item["level"] == "error"]
    if errors and not args.with_errors:
        show_checks(findings, rig)
        raise LoopError("fix the errors before asking a person to look, or pass --with-errors")
    frames = rig.frames(args.clip, report["fps"])
    parts = [slot["name"] for slot in rig.slots if any(frame[slot["name"]]["points"] for frame in frames)]
    boxes = [[[round(v, 1) for v in pose.bounds(frame[name]["points"])]
              if frame[name]["points"] and frame[name]["alpha"] >= checks.VISIBLE else None for name in parts] for frame in frames]
    data = {"schema": MARKS, "source": args.source.name, "sourceSha256": report["sourceSha256"], "clip": args.clip, "fps": report["fps"],
            "frames": len(frames), "size": report["size"], "view": report["view"], "video": video, "parts": parts, "boxes": boxes,
            "findings": findings, "lang": args.lang}
    # "</" would close the script element early.
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page = (HERE / "review.html").read_text(encoding="utf-8").replace("/*DATA*/null", payload)
    out = args.preview / "review.html"
    out.write_text(page, encoding="utf-8")
    print(out)
    return 0


def keys_in(rig, clip, bone, frames, fps):
    out = {}
    for channel, keys in ((rig.clip(clip).get("bones") or {}).get(bone) or {}).items():
        inside = [round(float(key.get("time", 0)) * fps, 2) for key in keys]
        inside = [int(f) if f == int(f) else f for f in inside if frames[0] <= f <= frames[1]]
        if inside:
            out[channel] = inside
    return out


def do_brief(args) -> int:
    rig = pose.Rig(pose.load(args.source))
    data = read_marks(args.marks, args.source, rig)
    if not data["marks"]:
        print("Nothing is marked: this version was approved." if data["decision"] == "approved" else "Nothing is marked.")
        return 0
    print(f"# Edit brief: {data['source']}, clip {data['clip']}, {data['fps']} fps\n")
    for number, mark in enumerate(data["marks"], 1):
        print(f"## Mark {number}: {', '.join(mark['parts'])}, {frame_text(mark['frames'])}\n\n> {mark['note'] or '(no note)'}\n")
        others = [name for name in rig.slot_index if name not in mark["parts"]]
        for part in mark["parts"]:
            for bone in rig.drivers(part):
                keys = keys_in(rig, data["clip"], bone, mark["frames"], data["fps"])
                shared = [name for name in others if bone in rig.drivers(name)]
                if keys:
                    lines = "; ".join(f"{channel} keys at {', '.join(map(str, at))}" for channel, at in keys.items())
                    print(f"- `{bone}`: {lines}" + (f". Also moves {', '.join(shared)}: leave it alone." if shared else ""))
        print()
    print("Keep everything else exactly as it is, including the same parts outside the marked frames.\n"
          "Save the change as a new file, then run `compare`.")
    return 0


def differs(a, b) -> bool:
    if a["attachment"] != b["attachment"] or len(a["points"]) != len(b["points"]):
        return True
    if max(a["alpha"], b["alpha"]) < checks.VISIBLE:
        return False
    return checks.travel(a["points"], b["points"]) > MOVED or any(abs(x - y) > TINT for x, y in zip(a["color"], b["color"]))


def skin_images(data):
    """(skin, slot, image name, image) for every image in the file."""
    for skin in data.get("skins") or []:
        for slot, items in (skin.get("attachments") or {}).items():
            for name, item in items.items():
                yield skin["name"], slot, name, item


def image_text(skin, slot, name) -> str:
    return f"skin {skin}: image, color or mesh layout of {slot}/{name}"


def unsampled(data) -> dict:
    """{(clip or None, text, part or None): value} for data that changes the picture but that the sampler does not evaluate."""
    out = {}
    for slot in data.get("slots") or []:
        for key in ("blend", "dark"):
            out[None, f"{slot['name']}: {key}", slot["name"]] = slot.get(key)
    for bone in data["bones"]:
        out[None, f"bone {bone['name']}: inherit mode", None] = bone.get("inherit", "normal")
    kinds = {}
    for skin in data.get("skins") or []:
        out[None, f"skin {skin['name']}: list of bones and constraints", None] = {k: v for k, v in skin.items() if k != "attachments"}
    for skin, slot, name, item in skin_images(data):
        kinds[skin, slot, name] = kind = item.get("type", "region")
        look = {k: v for k, v in item.items() if kind not in ("region", "mesh") or k not in SAMPLED}
        look["path"] = item.get("path", item.get("name", name))
        out[None, image_text(skin, slot, name), slot] = look
    for clip, lines in (data.get("animations") or {}).items():
        for bone, channels in (lines.get("bones") or {}).items():
            out.update({(clip, f"bone {bone} {channel} keys", None): keys for channel, keys in channels.items() if channel not in pose.BONE})
        for slot, channels in (lines.get("slots") or {}).items():
            out.update({(clip, f"{slot} {channel} keys", slot): keys for channel, keys in channels.items() if channel not in pose.SLOT})
        for skin, slots in (lines.get("attachments") or {}).items():
            for slot, items in slots.items():
                for name, channels in items.items():
                    owner = "" if skin == "default" else f"skin {skin}: "
                    out.update({(clip, f"{owner}{slot}/{name} {channel} keys", slot): keys for channel, keys in channels.items()
                                if channel != "deform" or kinds.get((skin, slot, name)) != "mesh"})
    return out


def fixed(rig, parts) -> dict:
    """{text: value} for what a marked part is made of. A mark allows other motion, not another rig or image."""
    out, bones = {}, set()
    for current in [rig] + [pose.Rig(rig.data, skin) for skin in rig.other_skins]:
        bones.update(name for part in parts for name in current.drivers(part))
    for name in sorted(bones):
        bone = rig.bones[rig.bone_index[name]]
        out[f"bone {name}: setup pose"] = {"parent": bone.get("parent"), **{key: float(bone.get(key, value)) for key, value in pose.SETUP.items()}}
    for part in sorted(parts):
        slot = rig.slots[rig.slot_index[part]]
        out[f"{part}: setup bone, image or color"] = slot["bone"], slot.get("attachment"), slot.get("color", "ffffffff").lower()
    for skin, slot, name, item in skin_images(rig.data):
        kind = item.get("type", "region")
        if slot not in parts or kind not in ("region", "mesh"):
            continue
        if kind == "region":
            shape = {key: float(item.get(key, 1 if key.startswith("scale") else 0))
                     for key in ("x", "y", "rotation", "scaleX", "scaleY", "width", "height")}
        else:
            shape = [[(index if index is None else rig.bones[index]["name"], *rest) for index, *rest in vertex]
                     for vertex in pose.influences(item)]
        out[f"skin {skin}: size, position or vertices of {slot}/{name}"] = shape
    return out


def key_state(keys, time, held) -> tuple:
    """The keys that decide a value at `time`: the last one, and the next one when the value moves towards it."""
    index = bisect_right([float(key.get("time", 0)) for key in keys], time) - 1
    if index < 0:
        return None, None
    last = held or index + 1 == len(keys) or keys[index].get("curve") == "stepped"
    return keys[index], None if last else keys[index + 1]


def moved_bones(old, new) -> bool:
    return any(abs(a - b) > 1e-3 for a, b in zip(old[:4], new[:4])) or any(abs(a - b) > MOVED for a, b in zip(old[4:], new[4:]))


def key_times(node) -> set:
    if isinstance(node, list):
        return set().union(*(key_times(item) for item in node))
    if not isinstance(node, dict):
        return set()
    return {node["time"]} if isinstance(node.get("time"), (int, float)) else set().union(*(key_times(item) for item in node.values()))


def moments(before, after, clip, fps) -> list[tuple]:
    """(frame number, seconds) for every frame, plus x.5 for keys of either file that sit between two frames."""
    out = [(number, number / fps + 1e-4) for number in range(round(before.duration(clip) * fps) + 1)]
    for time in sorted(key_times(before.clip(clip)) | key_times(after.clip(clip))):
        # Exports round key times to four decimals.
        if abs(time - round(time * fps) / fps) > 2e-4:
            out.append((int(time * fps) + 0.5, time + 1e-4))
    return out


def allowed_at(marks, number) -> set:
    return {part for mark in marks if mark["frames"][0] - 1 < number < mark["frames"][1] + 1 for part in mark["parts"]}


def places(numbers) -> str:
    whole = {n for n in numbers if n == int(n)}
    if whole:
        return "at " + ", ".join(frame_text(run) for run in checks.runs(whole))
    return ", ".join(f"between frames {int(n)} and {int(n) + 1}" for n in sorted(numbers))


def constraint_input(before, after, clip, fps) -> list[str]:
    """Bones that differ, seen or not: a constraint can pass their motion on to the picture."""
    if set(before.bone_index) != set(after.bone_index):
        return ["bones added or removed: " + ", ".join(sorted(set(before.bone_index) ^ set(after.bone_index)))]
    hits: dict[str, set] = {}
    for number, time in moments(before, after, clip, fps):
        old, new = (rig.world(rig.clip(clip), time) for rig in (before, after))
        for name, index in before.bone_index.items():
            if moved_bones(old[index], new[after.bone_index[name]]):
                hits.setdefault(name, set()).add(number)
    return [f"clip {clip}: bone {name} changed {places(numbers)}" for name, numbers in hits.items()]


def constrained(before, after, clip, fps, names, marks) -> tuple:
    """(lines the marks do not allow, lines they allow, {marked part: frames}, whether rounding was left out) for what a constraint can move."""
    chain = pulls.Pulls(before, after, clip)
    loose, tied, touched = {}, {}, {}
    length = min(round(rig.duration(clip) * fps) for rig in (before, after))
    known = key_times(before.clip(clip)) | key_times(after.clip(clip))
    for number, time in sorted(moments(before, after, clip, fps), key=lambda moment: moment[1]):
        if number > length:
            continue
        # `moments` steps just past each key, where a steep value already differs. Go back to the key itself.
        moved = chain.at(max((key for key in known if abs(key - time + 1e-4) <= 2e-4), default=time - 1e-4))
        if not moved:
            continue
        a, b = before.frame(clip, time), after.frame(clip, time)
        allowed = allowed_at(marks, number)
        reached = chain.parts(moved, a, b)
        for name in names:
            # What the sampler sees by itself is already listed as changed.
            for key, reason in reached.get(name, {}).items() if not differs(a[name], b[name]) else ():
                # A mark allows other motion, not another rig.
                (tied if name in allowed and not reason.startswith(pulls.SETUP) else loose).setdefault(key, {}).setdefault(name, {})[number] = reason
                if name in allowed:
                    touched.setdefault(name, set()).add(number)
    return pulled_lines(loose), pulled_lines(tied), touched, chain.rounded


def pulled_lines(hits) -> list[str]:
    """One line per constraint and set of frames. `hits` is {(kind, name): {part: {frame: reason}}}."""
    out = []
    for (kind, name), parts in hits.items():
        groups: dict[tuple, list] = {}
        for part, numbers in parts.items():
            groups.setdefault(tuple(sorted(numbers)), []).append(part)
        for numbers, together in groups.items():
            reasons = dict.fromkeys(reason for part in together for _, reason in sorted(parts[part].items()))
            out.append(f"{', '.join(together)} may have moved {places(numbers)}, pulled by {kind} constraint {name}: {'; '.join(reasons)}")
    return out


def other_skins(before, after, clip, fps, names, marks) -> list[str]:
    """Parts that only another skin shows. `compare` itself looks at the default skin."""
    out = []
    for skin in before.other_skins:
        if skin not in after.other_skins:
            continue
        pair = [pose.Rig(rig.data, skin) for rig in (before, after)]
        own = [name for name in names if any(slot == name for rig in pair for slot, _ in rig.own)]
        wrong: dict[str, set] = {}
        for number, time in moments(before, after, clip, fps):
            a, b = (rig.frame(clip, time) for rig in pair)
            allowed = allowed_at(marks, number)
            for name in own:
                if name not in allowed and differs(a[name], b[name]):
                    wrong.setdefault(name, set()).add(number)
        out += [f"clip {clip}, skin {skin}: {name} changed {places(numbers)}" for name, numbers in wrong.items()]
    return out


def compare(before: pose.Rig, after: pose.Rig, data: dict) -> dict:
    """{'outside': [...], 'inside': {part: [ranges]}, 'pulled': [marked parts a constraint can move], 'untouched': [mark numbers]}"""
    outside, inside, pulled, untouched = [], {}, [], []
    marked = {part for mark in data["marks"] for part in mark["parts"]}
    follow = bool(marked) and any(rig.data.get(kind) for rig in (before, after) for kind in pulls.KINDS)
    for rig in (before, after) if follow else ():
        pulls.check(rig)
    # A path is never drawn. What matters is where a path constraint takes the parts that follow it.
    followed = {entry["target"] for rig in (before, after) for entry in rig.data.get("path") or [] if follow}
    paths = {(slot, name) for _, slot, name, item in skin_images(after.data) if slot in followed and item.get("type") == "path"}
    silent = {f"{'' if skin == 'default' else f'skin {skin}: '}{slot}/{name} deform keys" for skin, slot, name, _ in skin_images(after.data) if (slot, name) in paths}
    same = pulls.alike if follow else operator.eq
    for skin in sorted(set(before.other_skins) ^ set(after.other_skins)):
        outside.append(f"skin {skin} was added or removed")
    old, new = unsampled(before.data), unsampled(after.data)
    # A mark may bring in a new image: the frames below show whether it stays inside the mark.
    known = {(slot, name) for _, slot, name, _ in skin_images(before.data)}
    brought = {image_text(skin, slot, name) for skin, slot, name, _ in skin_images(after.data) if slot in marked and (slot, name) not in known}
    brought |= {image_text(skin, slot, name) for skin, slot, name, _ in skin_images(after.data)
                if (slot, name) in paths and same(*(side.get((None, image_text(skin, slot, name), slot)) for side in (old, new)))}
    # A bone in one version only matters through the parts and constraints on it.
    brought |= {f"bone {name}: inherit mode" for name in set(before.bone_index) ^ set(after.bone_index) if follow}
    marked_keys = []
    for clip, text, part in sorted(old.keys() | new.keys(), key=str):
        key = clip, text, part
        both = clip is None or (clip in before.clips and clip in after.clips)
        if not both or old.get(key) == new.get(key):
            continue
        if clip is not None and clip == data["clip"] and part in marked:
            marked_keys.append((text, part, old.get(key) or [], new.get(key) or []))
        elif text not in brought and not (clip is not None and text in silent):
            outside.append((f"clip {clip}: " if clip else "") + f"{text} changed")
    for key in UNSAMPLED:
        if before.data.get(key) != after.data.get(key) and not (follow and key in pulls.KINDS):
            outside.append(f"{key} data changed")
    gone = set(before.slot_index) ^ set(after.slot_index)
    if gone:
        outside.append(f"parts added or removed: {', '.join(sorted(gone))}")
    for name in sorted(set(after.clips) - set(before.clips)):
        outside.append(f"clip {name} was added")
    names = [name for name in before.slot_index if name not in gone]
    if marked:
        # The sampler leaves constraints out, so with them it cannot see a part being hung on another bone.
        old, new = (fixed(rig, set(names) if follow else marked - gone) for rig in (before, after))
        outside += [f"{text} changed" for text in old if text in new and not same(old[text], new[text])]
        if names != [name for name in after.slot_index if name not in gone]:
            outside.append("setup draw order changed")
    rounded = False
    for clip, source in before.clips.items():
        marks = data["marks"] if clip == data["clip"] else []
        if clip not in after.clips:
            outside.append(f"clip {clip} was removed")
            continue
        for key in UNSAMPLED:
            if source.get(key) != after.clips[clip].get(key) and not (follow and key in pulls.KINDS):
                outside.append(f"clip {clip}: {key} keys changed")
        old, new = (round(rig.duration(clip) * data["fps"]) for rig in (before, after))
        if old != new:
            outside.append(f"clip {clip}: length changed from {old} to {new} frames")
        wrong: dict[str, set] = {}
        right: dict[str, set] = {}
        for number, time in moments(before, after, clip, data["fps"]):
            if number > min(old, new):
                continue
            a, b = before.frame(clip, time), after.frame(clip, time)
            allowed = allowed_at(marks, number)
            for name in names:
                if differs(a[name], b[name]):
                    (right if name in allowed else wrong).setdefault(name, set()).add(number)
            for text, part, was, now in marked_keys if marks else ():
                held = text.endswith(" sequence keys")
                if key_state(was, time, held) != key_state(now, time, held):
                    (right if part in allowed else wrong).setdefault(part if part in allowed else text, set()).add(number)
            order = [[n for n in sorted(names, key=lambda n: frame[n]["rank"]) if n not in allowed] for frame in (a, b)]
            if order[0] != order[1]:
                wrong.setdefault("draw order", set()).add(number)
            elif sorted(names, key=lambda n: a[n]["rank"]) != sorted(names, key=lambda n: b[n]["rank"]):
                for name in allowed:
                    right.setdefault(name, set()).add(number)
        for name, numbers in wrong.items():
            outside.append(f"clip {clip}: {name} changed {places(numbers)}")
        touched: dict[str, set] = {}
        if follow:
            lines, held, touched, small = constrained(before, after, clip, data["fps"], names, marks)
            outside += [f"clip {clip}: {line}" for line in lines]
            pulled += held
            rounded |= small
        outside += other_skins(before, after, clip, data["fps"], names, marks)
        if before.limits and not data["marks"]:
            outside += constraint_input(before, after, clip, data["fps"])
        if marks:
            inside = {name: checks.runs({int(n) for n in numbers}) for name, numbers in right.items()}
            untouched = [i for i, mark in enumerate(marks, 1)
                         if not any(mark["frames"][0] - 1 < n < mark["frames"][1] + 1 for part in mark["parts"] for n in right.get(part, set()) | touched.get(part, set()))]
    if not outside:
        a, b = checks.setup_frame(before), checks.setup_frame(after)
        outside += [f"setup pose: {name} changed" for name in names if name not in marked and differs(a[name], b[name])]
    return {"outside": outside, "inside": inside, "pulled": pulled, "untouched": untouched, "rounded": rounded}


def do_compare(args) -> int:
    before, after = pose.Rig(pose.load(args.before)), pose.Rig(pose.load(args.after))
    data = read_marks(args.marks, args.before, before, decision="changes") if args.marks else {"clip": None, "fps": 30, "marks": []}
    result = compare(before, after, data)
    for name, ranges in result["inside"].items():
        print(f"CHANGED  {name}: " + ", ".join(frame_text(run) for run in ranges) + " (marked)")
    for line in result["pulled"]:
        print(f"MAYBE    {line} (marked)")
    for line in result["outside"]:
        print("OUTSIDE  " + line)
    for number in result["untouched"]:
        print(f"MISSED   mark {number} did not change")
    if result["rounded"]:
        print("ROUNDED  differences no larger than export rounding count as the same; they can still shift a nearly straight IK limb or a long path by up to about a unit")
    limits = sorted(set(before.limits + after.limits))
    good = not result["outside"] and not result["untouched"]
    if limits and good and not args.marks:
        print("NOT PLAYED: " + ", ".join(limits) + "; their data is the same and the bones behind them move the same")
    elif limits:
        followed = [limit for limit in limits if args.marks and limit.endswith(" constraint")]
        if followed:
            print("NOT PLAYED: " + ", ".join(followed) + "; compare lists what they can move, not where it ends up")
        rest = [limit for limit in limits if limit not in followed and not (followed and limit == "path attachment")]
        if rest:
            print("NOT COMPARED: motion from " + ", ".join(rest))
    if args.marks:
        print("compare: only the marked parts and frames changed" if good else "compare: does not match the marks")
    else:
        print("compare: no visible change" if good else "compare: the clips differ")
    return 0 if good else 1


def do_handoff(args) -> int:
    rig = pose.Rig(pose.load(args.source))
    approval = read_marks(args.approval, args.source, rig, decision="approved")
    if approval["clip"] != args.clip:
        raise LoopError(f"the approval is for clip {approval['clip']!r}")
    args.fps = approval["fps"]
    findings = report_checks(rig, args)
    if any(item["level"] == "error" for item in findings):
        show_checks(findings, rig)
        raise LoopError("the file still has errors")
    images = sorted(path for path in args.images.rglob("*") if path.is_file())
    if not images:
        raise LoopError(f"no images in {args.images}")
    out = new_folder(args.output)
    rows = [(args.source, args.source.name)] + [(path, f"images/{path.relative_to(args.images).as_posix()}") for path in images]
    rows.append((args.approval, "approval.json"))
    if args.preview:
        rows += [(path, f"review/{path.name}") for path in sorted(args.preview.iterdir()) if path.suffix in (".mp4", ".gif")]
    for path, name in rows:
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, out / name)
    warnings = [f"- {item['kind']}, {frame_text(item['frames'])}, {', '.join(item['parts'])}: {item['message']}" for item in findings]
    text = [f"# Handoff: {args.source.stem}", "", f"Spine {rig.data['skeleton']['spine']}, clip `{args.clip}`, "
            f"{len(rig.frames(args.clip, args.fps)) - 1} frames at {args.fps} fps{', loops' if args.loop else ''}.", "",
            "## Checked", "", "- The approval file from the review page matches this exact JSON.", "- Mesh, draw order and motion checks: no errors."]
    text += ["", "Warnings still open at approval:", "", *warnings] if warnings else []
    text += ["", "## Not checked", "", "- Import and playback in the game engine", "- Mixing with other clips", "- Performance on a device"]
    text += [f"- {limit}" for limit in rig.limits + [f"skin {name}" for name in rig.other_skins]]
    text += ["", "## Files", "", "| File | SHA-256 |", "| --- | --- |", *(f"| {name} | `{sha256(out / name)}` |" for _, name in rows), ""]
    (out / "HANDOFF.md").write_text("\n".join(text), encoding="utf-8", newline="\n")
    print(out / "HANDOFF.md")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    options = argparse.ArgumentParser(add_help=False)
    options.add_argument("source", type=Path)
    options.add_argument("--clip")
    options.add_argument("--loop", action="store_true", help="the clip repeats: also check the seam")
    options.add_argument("--body", action="append", default=[], metavar="PART", help="part that effects must stay behind; globs allowed")
    options.add_argument("--role", action="append", default=[], metavar="PART=ROLE", help=f"correct a guess: {', '.join(layers.ROLES)}")

    check = sub.add_parser("check", parents=[options])
    check.add_argument("--fps", type=int, default=30)
    check.add_argument("--skin")
    check.add_argument("--json", type=Path, help="also write the findings to this file")
    page = sub.add_parser("page", parents=[options])
    page.add_argument("--preview", type=Path, required=True, help="folder written by spine-preview")
    page.add_argument("--skin")
    page.add_argument("--lang", choices=("vi", "en"), default="vi")
    page.add_argument("--with-errors", action="store_true", help="make the page although a check failed")
    brief = sub.add_parser("brief")
    brief.add_argument("source", type=Path)
    brief.add_argument("marks", type=Path)
    versus = sub.add_parser("compare")
    versus.add_argument("before", type=Path)
    versus.add_argument("after", type=Path)
    versus.add_argument("marks", type=Path, nargs="?", help="leave out to check that nothing changed, for example after a key cleanup")
    handoff = sub.add_parser("handoff", parents=[options])
    handoff.add_argument("--approval", type=Path, required=True, help="saved with the Approve button")
    handoff.add_argument("--images", type=Path, required=True)
    handoff.add_argument("--preview", type=Path, help="also copy its videos")
    handoff.add_argument("--output", type=Path, required=True, help="new folder; never overwritten")
    args = parser.parse_args(argv)
    try:
        if args.command == "check" and getattr(args, "clip", None) is None:
            rig = pose.Rig(pose.load(args.source), args.skin)
            raise LoopError(f"--clip is required; available: {', '.join(rig.clips) or 'none'}")
        if args.command in ("page", "handoff") and args.clip is None:
            parser.error("the following arguments are required: --clip")
        return globals()[f"do_{args.command}"](args)
    except (LoopError, pose.RigError, OSError, KeyError, TypeError) as error:
        print(f"loop: {error}", file=sys.stderr)
        return 2
    except (AttributeError, IndexError, ValueError) as error:
        print(f"loop: the file does not follow the Spine 4.2 JSON format: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
