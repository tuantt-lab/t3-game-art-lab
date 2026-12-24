"""compare without a marks file: the picture must stay the same."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import loop  # noqa: E402
import pose  # noqa: E402
from sample_rig import skeleton  # noqa: E402


def compare(change):
    with tempfile.TemporaryDirectory() as folder:
        before, after = Path(folder) / "a.json", Path(folder) / "b.json"
        before.write_text(json.dumps(skeleton()), encoding="utf-8")
        data = skeleton()
        data["animations"]["wave"]["bones"]["tag"] = {"rotate": [{}, {"time": 1}]}
        change(data["animations"]["wave"]["bones"])
        after.write_text(json.dumps(data), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            return loop.main(["compare", str(before), str(after)]), out.getvalue()


class CompareWithoutMarksTests(unittest.TestCase):
    def test_keys_that_change_nothing(self):
        code, out = compare(lambda bones: None)
        self.assertEqual((code, out), (0, "compare: no visible change\n"))

    def lines(self, change, setup=lambda data: None):
        before, after = skeleton(), skeleton()
        setup(before), setup(after)
        change(after)
        return loop.compare(pose.Rig(before), pose.Rig(after), {"clip": None, "fps": 30, "marks": []})["outside"]

    def test_a_key_between_two_frames(self):
        def jerk(data):
            rotate = data["animations"]["wave"]["bones"].setdefault("tag", {})
            rotate["rotate"] = [{}, {"time": 0.505}, {"time": 0.515, "value": 40}, {"time": 0.525}, {"time": 1}]
        found = self.lines(jerk)
        self.assertEqual(len(found), 1)
        self.assertRegex(found[0], r"^clip wave: \w+ changed between frames 15 and 16$")

    def test_picture_data_the_sampler_does_not_read(self):
        def layout(data):
            return data["skins"][0]["attachments"]["body"]["body"]
        body = "skin default: image, color or mesh layout of body/body changed"
        self.assertEqual(self.lines(lambda data: layout(data).update(path="other")), [body])
        self.assertEqual(self.lines(lambda data: layout(data)["uvs"].__setitem__(2, 0.9)), [body])
        self.assertEqual(self.lines(lambda data: layout(data).update(edges=[0, 2], path="body")), [])
        self.assertEqual(self.lines(lambda data: data["slots"][0].update(blend="additive")), ["glow: blend changed"])
        self.assertEqual(self.lines(lambda data: data["animations"]["wave"]["attachments"]["default"]["body"]["body"].update(
            sequence=[{"mode": "loop"}])), ["clip wave: body/body sequence keys changed"])

    def test_parts_of_another_skin(self):
        def red(data):
            items = data["skins"][0]["attachments"]["body"]
            data["skins"].append({"name": "red", "attachments": {"body": {"body": items.pop("body")}}})

        def move(data):
            data["skins"][1]["attachments"]["body"]["body"]["vertices"][2] = 90
        self.assertEqual(self.lines(lambda data: None, red), [])
        self.assertEqual(self.lines(move, red), ["clip wave, skin red: body changed at frames 0-30"])

    def test_bones_behind_a_constraint(self):
        def reach(data):
            data["bones"].append({"name": "goal", "parent": "root"})
            data["ik"] = [{"name": "reach", "bones": ["arm"], "target": "goal"}]

        def move(data):
            data["animations"]["wave"]["bones"]["goal"] = {"translate": [{"time": 0.5}, {"time": 1, "x": 80}]}
        self.assertEqual(self.lines(lambda data: None, reach), [])
        self.assertEqual(self.lines(move, reach), ["clip wave: bone goal changed at frames 16-30"])

    def test_setup_pose_of_a_file_without_clips(self):
        self.assertEqual(self.lines(lambda data: data["bones"][3].update(x=50), lambda data: data.update(animations={})),
                         ["setup pose: tag changed"])

    def test_a_part_that_moves(self):
        code, out = compare(lambda bones: bones["tag"]["rotate"][0].update(value=20))
        self.assertEqual(code, 1)
        self.assertIn("OUTSIDE  clip wave: tag changed at", out)
        self.assertIn("compare: the clips differ", out)


if __name__ == "__main__":
    unittest.main()
