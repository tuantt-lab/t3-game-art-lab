"""compare with a marks file: what a constraint can move outside the marks has to be listed."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import loop  # noqa: E402
import pose  # noqa: E402
from sample_rig import limb, skeleton  # noqa: E402

RUNTIME = os.environ.get("LAB_SPINE_RUNTIME", "")
LEG = ["thigh", "shin", "foot"]


def pulse(**value):
    """Out at frame 15, back at frame 20."""
    rest = {name: 1 if name.startswith("mix") else 0 for name in value}
    return [{"time": 0.5, **rest}, {"time": 0.6, **value}, {"time": 0.6667, **rest}]


def move(bone, **value):
    def change(data):
        channel = "rotate" if "value" in value else "translate"
        data["animations"]["move"]["bones"].setdefault(bone, {})[channel] = pulse(**value)
    return change


def keys(kind, name, value):
    def change(data):
        data["animations"]["move"].setdefault(kind, {})[name] = value
    return change


def bend_path(data):
    data["animations"]["move"]["attachments"] = {"default": {"rail": {"rail": {"deform": [
        {"time": 0.5}, {"time": 0.6, "offset": 4, "vertices": [0, 40, 0, 40]}, {"time": 0.6667}]}}}}


def bone(data, name):
    return next(item for item in data["bones"] if item["name"] == name)


MIXES = {"mixRotate": 0, "mixScaleX": 0, "mixShearY": 0}
STAY = [{"time": 0.5, "mix": 1, "bendPositive": False}, {"time": 0.6, "mix": 0.4, "bendPositive": False}, {"time": 0.6667, "bendPositive": False}]
CARRY = [{"time": 0.5, **MIXES, "mixX": 0.5}, {"time": 0.6, **MIXES, "mixX": 0.9}, {"time": 0.6667, **MIXES, "mixX": 0.5}]
EDITS = {
    "ik target": (move("goal", x=-30), "ik constraint reach: ", LEG),
    "ik mix": (keys("ik", "reach", STAY), "ik constraint reach: its keys changed", LEG),
    "ik bend": (keys("ik", "reach", [{"time": 0.5, "bendPositive": True}, {"time": 0.6667, "bendPositive": False}]),
                "ik constraint reach: its keys changed", LEG),
    "transform target, then ik": (move("lead", x=50), "ik constraint reach: bone lead changed, through transform constraint carry", LEG),
    "transform mix, then ik": (keys("transform", "carry", CARRY), "ik constraint reach: its keys changed, through transform constraint carry", LEG),
    "path bone": (move("rail", y=40), "path constraint ride: bone rail changed", ["car", "van"]),
    "path position": (keys("path", "ride", {"position": [{"time": 0.5, "value": 0.2}, {"time": 0.6, "value": 0.3}, {"time": 0.6667, "value": 0.2}]}),
                      "path constraint ride: its keys changed", ["car", "van"]),
    "path shape": (bend_path, "path constraint ride: path rail changed", ["car", "van"]),
    "physics gravity": (keys("physics", "sway", {"gravity": pulse(value=80)}), "physics constraint sway: its keys changed", ["tail"]),
}


def compare(change, parts=("hat",), frames=(0, 30), setup=lambda data: None, touch=True):
    """The marked hat turns as asked, and `change` comes on top."""
    before = limb()
    setup(before)
    after = copy.deepcopy(before)
    if touch:
        after["animations"]["move"]["bones"]["hat"]["rotate"][1]["value"] = 40
    change(after)
    marks = {"clip": "move", "fps": 30, "marks": [{"frames": list(frames), "parts": list(parts), "note": ""}]}
    return loop.compare(pose.Rig(before), pose.Rig(after), marks)


def listed(lines) -> dict:
    """{part: frames} from the lines that say a part moved or may have."""
    out = {}
    for line in lines:
        found = re.match(r"(?:clip move: )?([\w, ]+?) (?:may have moved|changed) (at .*?)(?:, pulled by .*)?$", line)
        for part in found[1].split(", ") if found else ():
            for first, last in re.findall(r"frames? (\d+)(?:-(\d+))?", found[2]):
                out.setdefault(part, set()).update(range(int(first), int(last or first) + 1))
    return out


class ConstraintTests(unittest.TestCase):
    def test_each_kind_reaches_unmarked_parts(self):
        for name, (change, reason, parts) in EDITS.items():
            with self.subTest(name):
                lines = compare(change)["outside"]
                self.assertTrue(any(reason in line for line in lines), lines)
                self.assertEqual(sorted(listed(lines)), sorted(parts))
                frames = listed(lines)[parts[0]]
                self.assertTrue(set(range(16, 20)) <= frames, frames)
                self.assertGreaterEqual(min(frames), 15)

    def test_the_line_names_parts_frames_constraint_and_cause(self):
        self.assertEqual(compare(move("goal", y=9))["outside"],
                         ["clip move: thigh, shin, foot may have moved at frames 16-19, pulled by ik constraint reach: bone goal changed"])

    def test_a_parent_of_the_target(self):
        def under(data):
            bone(data, "goal")["parent"] = "lead"
            data["transform"] = []
        lines = compare(move("lead", x=20), setup=under)["outside"]
        self.assertEqual(lines, ["clip move: thigh, shin, foot may have moved at frames 16-19, pulled by ik constraint reach: bone lead changed"])

    def test_the_same_edits_inside_the_marks(self):
        for name, (change, reason, parts) in EDITS.items():
            last = 30 if name == "physics gravity" else 20
            with self.subTest(name):
                result = compare(change, parts, (15, last), touch=False)
                self.assertEqual((result["outside"], result["untouched"]), ([], []))
                self.assertTrue(any(reason in line for line in result["pulled"]), result["pulled"])
                self.assertIn(parts[0], listed(compare(change, ["hat", *parts[1:]], (0, last))["outside"]))
                early = compare(change, parts, (0, 17), touch=False)["outside"]
                self.assertEqual(min(listed(early)[parts[0]]), 18)

    def test_nothing_behind_a_constraint_changed(self):
        self.assertEqual(compare(lambda data: None)["outside"], [])
        self.assertEqual(compare(lambda data: None)["pulled"], [])

        def redundant(data):
            # One more key on the way, equal to what was there.
            data["animations"]["move"]["ik"]["reach"].insert(1, {"time": 0.5, "mix": 0.5, "bendPositive": False})
        ramp = keys("ik", "reach", [{"mix": 1, "bendPositive": False}, {"time": 1, "mix": 0, "bendPositive": False}])
        self.assertEqual(compare(redundant, setup=ramp)["outside"], [])

        def reaches_nothing(data):
            data["bones"].append({"name": "spare", "parent": "root", "x": 9})
            data["ik"].append({"name": "idle", "order": 4, "bones": ["spare"], "target": "goal"})
        swing = keys("ik", "idle", [{}, {"time": 0.5, "mix": 0.2}])
        self.assertEqual(compare(swing, setup=reaches_nothing)["outside"], [])

        def keyed_over(data):
            data["ik"][0]["mix"] = 0.3
        always = keys("ik", "reach", [{"mix": 1, "bendPositive": False}])

        def both(data):
            always(data)
            data["animations"]["rest"]["ik"] = {"reach": [{"mix": 1, "bendPositive": False}]}
        self.assertEqual(compare(keyed_over, setup=both)["outside"], [])
        self.assertEqual(sorted(listed(line.replace("rest", "move") for line in compare(keyed_over, setup=always)["outside"])), sorted(LEG))

    def test_export_rounding(self):
        def nudge(data):
            bone(data, "goal")["x"] += 0.01
            data["path"][0]["position"] += 0.0004
        result = compare(nudge)
        self.assertEqual((result["outside"], result["rounded"]), ([], True))
        self.assertFalse(compare(lambda data: None)["rounded"])
        self.assertEqual(sorted(listed(compare(lambda data: bone(data, "goal").update(x=40.03))["outside"])), sorted(LEG))
        self.assertEqual(sorted(listed(compare(lambda data: data["path"][0].update(position=0.202))["outside"])), ["car", "van"])

    def test_order(self):
        def swap(first, second):
            def change(data):
                a, b = (next(entry for kind in ("ik", "transform", "path", "physics") for entry in data[kind] if entry["name"] == name)
                        for name in (first, second))
                a["order"], b["order"] = b["order"], a["order"]
            return change
        self.assertEqual(compare(swap("ride", "sway"))["outside"], [])
        self.assertEqual(sorted(listed(compare(swap("carry", "reach"))["outside"])), sorted(LEG))

        def insert(data):
            for kind in ("ik", "transform", "path", "physics"):
                for entry in data[kind]:
                    entry["order"] += 1
            data["bones"].append({"name": "spare", "parent": "root", "x": 9})
            data["ik"].append({"name": "idle", "order": 0, "bones": ["spare"], "target": "lead"})
        self.assertEqual(compare(insert)["outside"], [])

    def test_a_mark_does_not_allow_another_rig(self):
        def stretch(data):
            data["ik"][0]["stretch"] = True
        result = compare(stretch, LEG, touch=False)
        self.assertIn("clip move: thigh, shin, foot may have moved at frames 0-30, pulled by ik constraint reach: its setup changed", result["outside"])

    def test_inherit_of_the_second_ik_bone(self):
        def inherit(data):
            data["animations"]["move"]["bones"]["shin"] = {"inherit": [{"time": 0.5, "inherit": "noScale"}, {"time": 0.6667, "inherit": "normal"}]}
        self.assertEqual(sorted(listed(compare(inherit)["outside"])), sorted(LEG))

    def test_changes_a_constraint_does_not_read(self):
        # IK reads the position of its target, and this transform constraint copies only the position.
        self.assertEqual(compare(move("goal", value=30))["outside"], [])
        self.assertEqual(compare(move("lead", value=30))["outside"], [])

        def off(data):
            data["ik"][0]["mix"] = 0
        self.assertEqual(compare(move("goal", y=9), setup=off)["outside"], [])

        def world(data):
            data["bones"].insert(1, {"name": "base", "parent": "root"})
            bone(data, "lead")["parent"] = "base"

        def local(data):
            world(data)
            data["transform"][0]["local"] = True
        self.assertEqual(sorted(listed(compare(move("base", x=9), setup=world)["outside"])), sorted(LEG))
        self.assertEqual(compare(move("base", x=9), setup=local)["outside"], [])

    def test_a_key_just_outside_the_mark_that_holds_the_old_value(self):
        def edit(data):
            data["animations"]["move"]["bones"]["goal"] = {"translate": [{"time": 0.4667}, {"time": 0.6, "y": 40}, {"time": 0.7}]}
        self.assertEqual(compare(edit, LEG, (15, 20), touch=False)["outside"], [])

    def test_a_later_constraint_does_not_feed_an_earlier_one(self):
        def swap(data):
            data["transform"][0]["order"], data["ik"][0]["order"] = 1, 0
        self.assertEqual(compare(move("lead", x=50), setup=swap)["outside"], [])

    def test_two_constraints_on_one_bone(self):
        def both(data):
            # sway only turns the goal, after carry has shifted it.
            data["physics"][0].update(bone="goal", order=1)
            data["ik"][0]["order"] = 3
        found = listed(compare(move("lead", x=50), setup=both)["outside"])
        self.assertEqual(sorted(found), sorted(LEG))

    def test_physics_carries_on_until_a_reset(self):
        frames = listed(compare(move("tail", x=9))["outside"])["tail"]
        self.assertEqual((min(frames), max(frames)), (16, 30))
        reset = keys("physics", "", {"reset": [{"time": 0.8}]})
        frames = listed(compare(move("tail", x=9), setup=reset)["outside"])["tail"]
        self.assertEqual(max(frames), 23)
        lines = compare(keys("physics", "", {"reset": [{"time": 0.8}]}))["outside"]
        self.assertEqual(lines, ["clip move: tail may have moved at frames 24-30, pulled by physics constraint sway: its keys changed"])

    def test_setup_pose_reaches_every_clip(self):
        lines = compare(lambda data: bone(data, "goal").update(y=-80))["outside"]
        for clip, last in (("move", 30), ("rest", 15)):
            self.assertIn(f"clip {clip}: thigh, shin, foot may have moved at frames 0-{last}, pulled by ik constraint reach: bone goal changed", lines)
        lines = compare(lambda data: data["ik"][0].update(stretch=True))["outside"]
        self.assertIn("clip rest: thigh, shin, foot may have moved at frames 0-15, pulled by ik constraint reach: its setup changed", lines)
        lines = compare(lambda data: bone(data, "shin").update(length=50))["outside"]
        self.assertIn("clip rest: thigh, shin, foot may have moved at frames 0-15, pulled by ik constraint reach: bone shin changed", lines)

    def test_a_part_hung_on_a_constrained_bone(self):
        def hang(data):
            bone(data, "extra")["parent"] = "shin"
            # The same place in the setup pose, so nothing moves without the constraint.
            bone(data, "extra").update(zip(("rotation", "x", "y"), (100, -30, 51.9615)))

        def setup(data):
            data["bones"].append({"name": "extra", "parent": "hip"})
            data["slots"].append({"name": "badge", "bone": "extra"})
        self.assertIn("bone extra: setup pose changed", compare(hang, setup=setup)["outside"])

    def test_weighted_and_linked_meshes(self):
        def mesh(data):
            items = data["skins"][0]["attachments"]
            index = [item["name"] for item in data["bones"]].index("shin")
            items["hat"]["hat"] = {"type": "mesh", "uvs": [0, 0, 1, 0, 1, 1], "triangles": [0, 1, 2], "width": 9, "height": 9, "hull": 3,
                                   "vertices": [1, 0, 0, 0, 1, 1, 0, 9, 0, 1, 1, index, 9, 9, 1]}
            items["hat"]["copy"] = {"type": "linkedmesh", "parent": "hat", "width": 9, "height": 9}
        turn = move("goal", y=9)
        self.assertIn("hat", listed(compare(turn, ["car"], setup=mesh, touch=False)["outside"]))

        def link(data):
            mesh(data)
            next(slot for slot in data["slots"] if slot["name"] == "hat")["attachment"] = "copy"
        self.assertIn("hat", listed(compare(turn, ["car"], setup=link, touch=False)["outside"]))

    def test_hidden_parts_are_left_out(self):
        def hide(data):
            data["slots"][0]["color"] = "ffffff00"
            del data["slots"][1]["attachment"]
        self.assertEqual(sorted(listed(compare(move("goal", y=9), setup=hide)["outside"])), ["foot"])

    def test_a_part_that_only_another_skin_shows(self):
        def skin(data):
            items = data["skins"][0]["attachments"]
            data["skins"].append({"name": "boots", "attachments": {"foot": items.pop("foot")}})
        self.assertIn("foot", listed(compare(move("goal", y=9), setup=skin)["outside"]))

    def run_compare(self, before, after, marks):
        with tempfile.TemporaryDirectory() as folder:
            paths = [Path(folder) / name for name in ("a.json", "b.json", "marks.json")]
            for path, data in zip(paths, (before, after)):
                path.write_text(json.dumps(data), encoding="utf-8")
            paths[2].write_text(json.dumps({"schema": loop.MARKS, "sourceSha256": loop.sha256(paths[0]), "fps": 30,
                                            "decision": "changes", **marks}), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                return loop.main(["compare", *map(str, paths)]), out.getvalue()

    def test_command(self):
        after = limb()
        move("goal", y=9)(after)
        marks = {"clip": "move", "marks": [{"frames": [15, 20], "parts": ["thigh", "shin"], "note": ""}]}
        code, out = self.run_compare(limb(), after, marks)
        self.assertEqual(code, 1)
        self.assertIn("MAYBE    thigh, shin may have moved at frames 16-19, pulled by ik constraint reach: bone goal changed (marked)\n", out)
        self.assertIn("OUTSIDE  clip move: foot may have moved at frames 16-19, pulled by ik constraint reach: bone goal changed\n", out)
        self.assertNotIn("MISSED", out)
        marks["marks"][0]["parts"].append("foot")
        code, out = self.run_compare(limb(), after, marks)
        self.assertEqual(code, 0, out)
        self.assertIn("NOT PLAYED: ik constraint, path constraint, physics constraint, transform constraint;", out)

    def test_a_broken_file_is_named_without_a_traceback(self):
        def weight(data):
            data["skins"][0]["attachments"]["hat"]["hat"] = {"type": "mesh", "uvs": [0, 0, 1, 0, 1, 1], "triangles": [0, 1, 2],
                                                             "vertices": [1, 99, 0, 0, 1, 1, 99, 9, 0, 1, 1, 99, 9, 9, 1]}
        breaks = {
            "no target": (lambda data: data["ik"][0].pop("target"), "ik constraint reach: no target"),
            "two of one name": (lambda data: data["ik"].append(dict(data["ik"][0])), "two are named reach"),
            "mix as text": (lambda data: data["ik"][0].update(mix="full"), "no valid mix"),
            "keys for nothing": (keys("ik", "gone", [{}]), "keys for ik constraint gone, which does not exist"),
            "lost bone": (lambda data: data["path"][0].update(bones=["gone"]), "gone"),
            "constraints as an object": (lambda data: data.update(ik={"reach": {}}), "Spine 4.2 JSON format"),
            "weight": (weight, ""),
        }
        marks = {"clip": "move", "marks": [{"frames": [0, 30], "parts": ["hat"], "note": ""}]}
        for name, (change, text) in breaks.items():
            with self.subTest(name):
                after, err = limb(), io.StringIO()
                change(after)
                with contextlib.redirect_stderr(err):
                    code, _ = self.run_compare(limb(), after, marks)
                self.assertEqual(code, 2)
                self.assertIn(text, err.getvalue())

    def test_output_without_constraints(self):
        after = skeleton()
        after["animations"]["wave"]["bones"]["tag"] = {"rotate": [{"time": 0.5}, {"time": 0.7, "value": 30}, {"time": 1}]}
        marks = {"clip": "wave", "marks": [{"frames": [15, 30], "parts": ["tag"], "note": ""}]}
        self.assertEqual(self.run_compare(skeleton(), after, marks),
                         (0, "CHANGED  tag: frames 16-29 (marked)\ncompare: only the marked parts and frames changed\n"))
        # A path that no constraint follows is not compared, as before.
        plain = limb()
        for kind in ("ik", "transform", "path", "physics"):
            del plain[kind]
        after = copy.deepcopy(plain)
        after["animations"]["move"]["bones"]["hat"]["rotate"][1]["value"] = 40
        marks = {"clip": "move", "marks": [{"frames": [0, 30], "parts": ["hat"], "note": ""}]}
        code, out = self.run_compare(plain, after, marks)
        self.assertEqual(code, 0)
        self.assertIn("NOT COMPARED: motion from path attachment\n", out)


@unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
@unittest.skipUnless(Path(RUNTIME).is_file() if RUNTIME else False, "LAB_SPINE_RUNTIME does not point to spine-webgl.js")
class RuntimeTests(unittest.TestCase):
    """What the official runtime moves has to be in the list."""

    def play(self, data):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rig.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            done = subprocess.run(["node", str(HERE / "runtime_pose.cjs"), RUNTIME, str(path), "move", "30"],
                                  capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def moved(self, before, after):
        out = {}
        for number, frames in enumerate(zip(self.play(before), self.play(after))):
            for part in frames[0]:
                a, b = (list(zip(frame[part]["points"][::2], frame[part]["points"][1::2])) for frame in frames)
                if loop.checks.travel(a, b) > loop.MOVED:
                    out.setdefault(part, set()).add(number)
        return out

    def test_every_part_the_runtime_moves_is_listed(self):
        def lift_hip(data):
            data["animations"]["move"]["bones"]["hip"]["translate"][1]["y"] = -40
        more = {"ik parent": lift_hip, "setup pose": lambda data: bone(data, "goal").update(y=-80),
                "bone length": lambda data: bone(data, "shin").update(length=50),
                "reset": keys("physics", "sway", {"reset": [{"time": 0.7}]}),
                "inherit": lambda data: data["animations"]["move"]["bones"].update(shin={"inherit": [{"time": 0.5, "inherit": "noScale"}]})}
        for name, change in {**{name: edit[0] for name, edit in EDITS.items()}, **more}.items():
            with self.subTest(name):
                after = limb()
                change(after)
                moved, found = self.moved(limb(), after), listed(compare(change, touch=False)["outside"])
                self.assertTrue(moved)
                self.assertEqual({part: sorted(frames - found.get(part, set())) for part, frames in moved.items()}, dict.fromkeys(moved, []))

    def test_edits_that_are_not_listed_do_not_move_anything(self):
        def swap(data):
            data["path"][0]["order"], data["physics"][0]["order"] = 3, 2
        for name, change in {"goal turns": move("goal", value=30), "lead turns": move("lead", value=30), "order": swap,
                             "rounding": lambda data: bone(data, "goal").update(x=40.01)}.items():
            with self.subTest(name):
                after = limb()
                change(after)
                self.assertEqual(self.moved(limb(), after), {})


if __name__ == "__main__":
    unittest.main()
