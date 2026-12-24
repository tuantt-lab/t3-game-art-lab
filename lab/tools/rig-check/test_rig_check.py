import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "review-loop")]
import rig  # noqa: E402
from sample_rig import skeleton  # noqa: E402

LANTERN = HERE.parents[2] / "examples/lantern"


def kinds(data, images=None):
    return {item["kind"]: item["message"] for item in rig.inspect(data, images, 30)}


class RigCheckTests(unittest.TestCase):
    def command(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = rig.main([str(arg) for arg in args])
        return code, out.getvalue(), err.getvalue()

    def test_lantern_is_clean(self):
        code, out, _ = self.command(LANTERN / "lantern-v3.json", "--images", LANTERN / "images")
        self.assertEqual(code, 0, out)
        self.assertIn("9 bones, 5 slots, 1 skin(s), 1 mesh(es) with 45 vertices, 1 weighted (up to 2 bones per vertex)", out)
        self.assertIn("clip gust: 96 frames", out)

    def test_missing_unused_and_wrong_case_images(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            for name in ("Body.png", "tag.png", "old.png"):
                (home / name).touch()
            found = kinds(skeleton(), home)
        self.assertEqual(found["image-missing"], "body, glow")
        self.assertIn("body is Body", found["image-case"])
        self.assertEqual(found["image-unused"], "Body, old")

    def test_sequences_expand_to_their_files(self):
        data = skeleton()
        data["skins"][0]["attachments"]["glow"]["glow"].update(path="fx/glow_", sequence={"count": 3, "start": 0, "digits": 2})
        self.assertLessEqual({"fx/glow_00", "fx/glow_01", "fx/glow_02"}, set(rig.image_paths(data)))

    def test_attachments_that_do_not_exist(self):
        data = skeleton()
        data["slots"][0]["attachment"] = "halo"
        self.assertIn("setup pose: glow/halo", kinds(data)["attachment-missing"])
        data = skeleton()
        data["animations"]["wave"]["slots"]["tag"] = {"attachment": [{"name": None}, {"time": 0.5, "name": "flag"}]}
        self.assertIn("clip wave: tag/flag", kinds(data)["attachment-missing"])

    def test_idle_bones(self):
        data = skeleton()
        data["bones"] += [{"name": "spare", "parent": "root"}, {"name": "goal", "parent": "root"}, {"name": "tip", "parent": "spare"}]
        data["ik"] = [{"name": "reach", "bones": ["arm"], "target": "goal"}]
        self.assertTrue(kinds(data)["bone-idle"].startswith("spare, tip:"))

    def test_weights_come_from_the_shared_mesh_check(self):
        data = skeleton()
        data["skins"][0]["attachments"]["body"]["body"]["vertices"][4] = 0.7
        self.assertIn("vertices [0]", kinds(data)["mesh-weight-sum"])

    def test_weights_of_every_skin(self):
        data = skeleton()
        items = data["skins"][0]["attachments"]["body"]
        items["body"]["vertices"][4] = 0.7
        data["skins"].append({"name": "red", "attachments": {"body": {"body": items.pop("body")}}})
        self.assertTrue(kinds(data)["mesh-weight-sum"].startswith("skin red, body/body: "))

    def test_names_that_point_nowhere(self):
        def broken(change):
            data = skeleton()
            change(data)
            with self.assertRaises(rig.pose.RigError) as caught:
                rig.inspect(data, None, 30)
            return str(caught.exception)
        self.assertIn("slot tag: no bone 'lost'", broken(lambda data: data["slots"][2].update(bone="lost")))
        self.assertIn("bone hand: its parent 'lost'", broken(lambda data: data["bones"][2].update(parent="lost")))
        self.assertIn("a weight names a bone", broken(lambda data: data["skins"][0]["attachments"]["body"]["body"]["vertices"].__setitem__(1, 99)))
        self.assertIn("ik constraint reach: lost", broken(lambda data: data.update(ik=[{"name": "reach", "bones": ["arm"], "target": "lost"}])))

    def test_keys_off_the_frame_grid(self):
        data = skeleton()
        self.assertNotIn("key-off-grid", kinds(data))
        data["animations"]["wave"]["bones"]["arm"]["rotate"][1]["time"] = 0.51
        self.assertIn("1 key(s) between frames at 30 fps, first bones/arm/rotate at frame 15.30", kinds(data)["key-off-grid"])

    def test_flat_keys_but_not_a_curve_that_moves(self):
        data = skeleton()
        hold = [{"value": 5}, {"time": 0.5, "value": 5}, {"time": 1, "value": 5}]
        data["animations"]["wave"]["bones"]["tag"] = {"rotate": hold}
        self.assertIn("1 key(s) inside a hold", kinds(data)["key-flat"])
        hold[0]["curve"] = [0.1, 5, 0.4, 9]
        self.assertNotIn("key-flat", kinds(data))

    def test_errors_are_short(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.json"
            path.write_text(json.dumps({"skeleton": {"spine": "3.8.99"}, "bones": []}), encoding="utf-8")
            code, _, err = self.command(path)
            self.assertEqual(code, 2)
            self.assertIn("3.8.99", err)
            data = skeleton()
            data["animations"]["wave"]["bones"]["arm"]["rotate"][1]["time"] = "half"
            path.write_text(json.dumps(data), encoding="utf-8")
            code, _, err = self.command(path)
        self.assertEqual(code, 2)
        self.assertIn("damaged", err)


if __name__ == "__main__":
    unittest.main()
