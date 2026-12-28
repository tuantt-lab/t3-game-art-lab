import contextlib
import copy
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import checks  # noqa: E402
import headless_chrome  # noqa: E402
import layers  # noqa: E402
import loop  # noqa: E402
import pose  # noqa: E402
from sample_rig import skeleton  # noqa: E402

LANTERN = HERE.parents[2] / "examples/lantern"
CHROME = os.environ.get("LAB_REVIEW_CHROME")


def kinds(data, **options):
    return {item["kind"] for item in checks.run(pose.Rig(data), "wave", **options)}


class PoseTests(unittest.TestCase):
    def test_world_position_of_a_child_bone(self):
        data = skeleton()
        data["bones"] = [{"name": "root"}, {"name": "arm", "parent": "root", "rotation": 90, "x": 10}, {"name": "hand", "parent": "arm", "x": 100}]
        data.update(slots=[], skins=[], animations={"wave": {}})
        x, y = pose.Rig(data).world({}, 0)[2][4:]
        self.assertAlmostEqual(x, 10)
        self.assertAlmostEqual(y, 100)

    def test_interpolation(self):
        keys = [{"value": 0}, {"time": 1, "value": 10, "curve": "stepped"}, {"time": 2, "value": 20}]
        at = lambda time: pose.track(keys, (("value", 0.0),), time)  # noqa: E731
        self.assertEqual([at(0.5), at(1.5), at(2), at(9)], [[5], [10], [20], [20]])
        self.assertIsNone(pose.track([{"time": 1}], (("value", 0.0),), 0.5))
        self.assertAlmostEqual(pose.bezier(0, 0, [1 / 3, 1 / 3, 2 / 3, 2 / 3], 1, 1, 0.37), 0.37)

    def test_draw_order_keeps_the_other_slots_in_sequence(self):
        index = {"a": 0, "b": 1, "c": 2, "d": 3}
        self.assertEqual(pose.draw_order(4, [{"slot": "a", "offset": 2}], index), [1, 2, 0, 3])
        self.assertEqual(pose.draw_order(4, None, index), [0, 1, 2, 3])
        with self.assertRaises(pose.RigError):
            pose.draw_order(4, [{"slot": "a", "offset": 9}], index)

    def test_other_versions_and_unread_features(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old.json"
            path.write_text(json.dumps({"skeleton": {"spine": "3.8.99"}, "bones": []}), encoding="utf-8")
            with self.assertRaisesRegex(pose.RigError, "3.8.99"):
                pose.load(path)
        data = skeleton()
        data["ik"] = [{"name": "reach"}]
        self.assertIn("ik constraint", pose.Rig(data).limits)


class CheckTests(unittest.TestCase):
    def test_clean_clip_has_no_findings(self):
        self.assertEqual(kinds(skeleton()), set())

    def test_weight_sum_and_unused_vertex(self):
        data = skeleton()
        mesh = data["skins"][0]["attachments"]["body"]["body"]
        mesh["vertices"][4] = 0.7
        mesh["uvs"] += [0.5, 0.5]
        mesh["vertices"] += [1, 1, 50, 0, 1]
        self.assertEqual(kinds(data), {"mesh-weight-sum", "mesh-unused-vertex"})

    def test_fold(self):
        data = skeleton()
        deform = data["animations"]["wave"]["attachments"]["default"]["body"]["body"]["deform"]
        deform[1]["vertices"] = [0, 90, 0, 90]
        self.assertIn("mesh-fold", kinds(data))

    def test_mirroring_a_whole_part_is_not_a_fold(self):
        data = skeleton()
        data["bones"][1]["scaleX"] = 1
        data["animations"]["wave"]["bones"]["arm"] = {"scale": [{"x": -1}]}
        self.assertNotIn("mesh-fold", kinds(data))

    def test_effect_over_body_uses_names_and_can_be_corrected(self):
        data = skeleton()
        data["animations"]["wave"]["drawOrder"] = [{"time": 0.5, "offsets": [{"slot": "glow", "offset": 1}]}]
        found = checks.run(pose.Rig(data), "wave")
        self.assertEqual([(f["kind"], f["parts"], f["frames"]) for f in found], [("order-effect-over-body", ["glow"], [15, 30])])
        self.assertEqual(kinds(data, overrides=[("glow", "surface")]), set())
        self.assertEqual(layers.guess(["rim_glow"]), "surface")

    def test_order_flicker(self):
        data = skeleton()
        data["animations"]["wave"]["drawOrder"] = [{"time": 0.5, "offsets": [{"slot": "tag", "offset": -1}]}, {"time": 0.5333}]
        self.assertEqual(kinds(data), {"order-flicker"})

    def test_pop(self):
        data = skeleton()
        data["animations"]["wave"]["bones"]["hand"]["rotate"] = [{"time": 0.6667}, {"time": 0.7, "value": 60}, {"time": 0.7333}]
        self.assertIn("pop", kinds(data))

    def test_loop_seam_and_speed(self):
        data = skeleton()
        arm = data["animations"]["wave"]["bones"]["arm"]
        data["animations"]["wave"]["slots"] = {}
        arm["rotate"] = [{}, {"time": 1, "value": 30}]
        self.assertIn("loop-seam", kinds(data, loop=True))
        self.assertNotIn("loop-seam", kinds(data))
        arm["rotate"] = [{}, {"time": 0.5, "value": 60}, {"time": 1}]
        self.assertIn("loop-speed", kinds(data, loop=True))


class CompareTests(unittest.TestCase):
    marks = {"clip": "wave", "fps": 30, "marks": [{"frames": [15, 30], "parts": ["tag"], "note": ""}]}

    def compare(self, change, marks=None):
        before, after = skeleton(), skeleton()
        change(after["animations"]["wave"], after)
        return loop.compare(pose.Rig(before), pose.Rig(after), marks or self.marks)

    @staticmethod
    def turn_tag(clip, _):
        clip["bones"]["tag"] = {"rotate": [{"time": 0.5}, {"time": 0.7, "value": 30}, {"time": 1}]}

    def test_marked_change_passes(self):
        result = self.compare(self.turn_tag)
        self.assertEqual((result["outside"], result["untouched"]), ([], []))
        self.assertEqual(result["inside"], {"tag": [(16, 29)]})

    def test_change_before_the_mark_is_reported(self):
        def early(clip, data):
            clip["bones"]["tag"] = {"rotate": [{"time": 0.2}, {"time": 0.7, "value": 30}, {"time": 1}]}
        self.assertEqual(self.compare(early)["outside"], ["clip wave: tag changed at frames 7-14"])

    def test_other_part_and_missing_change_are_reported(self):
        def other(clip, data):
            data["slots"][1]["color"] = "ff0000ff"
        result = self.compare(other)
        self.assertEqual(result["outside"], ["clip wave: body changed at frames 0-30"])
        self.assertEqual(result["untouched"], [1])

    def test_data_the_sampler_does_not_read_is_compared(self):
        def event(clip, data):
            self.turn_tag(clip, data)
            clip["events"] = [{"time": 0.5, "name": "hit"}]
        self.assertEqual(self.compare(event)["outside"], ["clip wave: events keys changed"])

    def test_length_and_other_clips(self):
        def longer(clip, data):
            self.turn_tag(clip, data)
            clip["bones"]["tag"]["rotate"].append({"time": 2})
            data["animations"]["idle"] = {}
        self.assertEqual(self.compare(longer)["outside"], ["clip idle was added", "clip wave: length changed from 30 to 60 frames"])

    def test_moving_a_marked_part_in_the_order_is_allowed(self):
        def order(clip, data):
            clip["drawOrder"] = clip["drawOrder"][:1] + [{"time": 0.6667}, {"time": 0.8, "offsets": [{"slot": "tag", "offset": -2}]}]
        self.assertEqual(self.compare(order)["outside"], [])

    def outside(self, change, setup=lambda clip, data: None, frames=(15, 30), part="tag"):
        """What is reported when the marked part also moves as asked."""
        before, after = skeleton(), skeleton()
        for data in (before, after):
            setup(data["animations"]["wave"], data)
        self.turn_tag(after["animations"]["wave"], after)
        change(after["animations"]["wave"], after)
        marks = {"clip": "wave", "fps": 30, "marks": [{"frames": list(frames), "parts": [part], "note": ""}]}
        return loop.compare(pose.Rig(before), pose.Rig(after), marks)["outside"]

    def test_a_mark_does_not_cover_what_the_part_is_made_of(self):
        def image(data):
            return data["skins"][0]["attachments"]["tag"]["tag"]
        layout, shape = "skin default: image, color or mesh layout of tag/tag changed", "skin default: size, position or vertices of tag/tag changed"
        setup = "tag: setup bone, image or color changed"
        cases = {
            "image": (lambda clip, data: image(data).update(path="other"), layout),
            "image color": (lambda clip, data: image(data).update(color="ff0000ff"), layout),
            "blend mode": (lambda clip, data: data["slots"][2].update(blend="additive"), "tag: blend changed"),
            "dark color": (lambda clip, data: data["slots"][2].update(dark="ff0000"), "tag: dark changed"),
            "size": (lambda clip, data: image(data).update(width=60), shape),
            "slot color": (lambda clip, data: data["slots"][2].update(color="ff0000ff"), setup),
            "slot bone": (lambda clip, data: data["slots"][2].update(bone="hand"), setup),
            "setup image": (lambda clip, data: data["slots"][2].update(attachment=None), setup),
            "bone": (lambda clip, data: data["bones"][3].update(x=25), "bone tag: setup pose changed"),
            "setup order": (lambda clip, data: data["slots"].insert(1, data["slots"].pop()), "setup draw order changed"),
        }
        for name, (change, line) in cases.items():
            with self.subTest(name):
                # The mark covers the whole clip, so nothing else can catch the change.
                self.assertIn(line, self.outside(change, frames=(0, 30)))
        self.assertEqual(self.outside(lambda clip, data: None, frames=(0, 30)), [])

    def test_a_mark_does_not_cover_mesh_weights(self):
        def weights(clip, data):
            vertices = data["skins"][0]["attachments"]["body"]["body"]["vertices"]
            vertices[9], vertices[13] = 0.7, 0.3
        self.assertEqual(self.outside(weights, frames=(0, 30), part="body"),
                         ["skin default: size, position or vertices of body/body changed", "clip wave: tag changed at frames 16-29"])

    def test_an_image_swapped_by_a_key(self):
        def second(clip, data):
            images = data["skins"][0]["attachments"]["tag"]
            images["tag-lit"] = dict(images["tag"])

        def swap(start, end):
            return lambda clip, data: clip["slots"].update(tag={"attachment": [{"time": start, "name": "tag-lit"}, {"time": end, "name": "tag"}]})
        self.assertEqual(self.outside(swap(0.6, 0.8), second), [])
        self.assertEqual(self.outside(swap(0.2, 0.8), second), ["clip wave: tag changed at frames 6-14"])

        def bring(start):
            return lambda clip, data: (second(clip, data), swap(start, 0.8)(clip, data))
        self.assertEqual(self.outside(bring(0.6)), [])
        self.assertEqual(self.outside(bring(0.2)), ["clip wave: tag changed at frames 6-14"])

    def test_a_new_image_in_a_skin_is_not_a_swap(self):
        def skin(clip, data):
            data["skins"].append({"name": "red", "attachments": {"glow": {"glow": {"width": 9, "height": 9}}}})

        def hide(clip, data):
            data["skins"][1]["attachments"]["tag"] = {"tag": dict(data["skins"][0]["attachments"]["tag"]["tag"], path="other")}
        self.assertEqual(self.outside(hide, skin), ["skin red: image, color or mesh layout of tag/tag changed"])

    def test_keys_the_sampler_does_not_read_on_a_marked_part(self):
        def tint(clip, data):
            clip["slots"]["tag"] = {"rgba2": [{"light": "ffffffff", "dark": "000000", "curve": "stepped"},
                                              {"time": 0.6, "light": "ffffffff", "dark": "000000"}, {"time": 1, "light": "ffffffff", "dark": "000000"}]}
            clip["attachments"]["default"]["tag"] = {"tag": {"sequence": [{"mode": "loop"}, {"time": 0.6, "mode": "hold"}]}}
            data["animations"]["idle"] = {"slots": copy.deepcopy(clip["slots"])}

        def dark(index, clip="wave"):
            return lambda _, data: data["animations"][clip]["slots"]["tag"]["rgba2"][index].update(dark="ff0000")

        def mode(index):
            return lambda clip, data: clip["attachments"]["default"]["tag"]["tag"]["sequence"][index].update(mode="once")
        self.assertEqual(self.outside(dark(1), tint), [])
        self.assertEqual(self.outside(dark(0), tint), ["clip wave: tag rgba2 keys changed at frames 0-14"])
        self.assertEqual(self.outside(dark(1, "idle"), tint), ["clip idle: tag rgba2 keys changed"])
        self.assertEqual(self.outside(mode(1), tint), [])
        self.assertEqual(self.outside(mode(0), tint), ["clip wave: tag/tag sequence keys changed at frames 0-14"])


class CommandTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)

    def run_loop(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = loop.main([str(arg) for arg in args])
        return code, out.getvalue(), err.getvalue()

    def saved(self, source, decision, marks=()):
        path = self.home / f"{decision}.json"
        path.write_text(json.dumps({"schema": loop.MARKS, "source": source.name, "sourceSha256": loop.sha256(source), "clip": "gust",
                                    "fps": 30, "decision": decision, "marks": list(marks)}), encoding="utf-8")
        return path

    def test_check_without_clip_lists_the_clips(self):
        source = self.home / "rig.json"
        source.write_text(json.dumps(skeleton()), encoding="utf-8")
        code, out, err = self.run_loop("check", source)
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("available: wave", err)

    def test_lantern_versions(self):
        code, out, _ = self.run_loop("check", LANTERN / "lantern-v1.json", "--clip", "gust", "--loop")
        self.assertEqual(code, 1)
        for kind in ("mesh-fold", "loop-seam", "order-effect-over-body", "pop"):
            self.assertIn(kind, out)
        self.assertIn("2 error(s), 2 warning(s)", out)
        for name in ("lantern-v2.json", "lantern-v3.json"):
            self.assertEqual(self.run_loop("check", LANTERN / name, "--clip", "gust", "--loop")[0], 0, name)

    def test_lantern_brief_and_compare(self):
        v1, v2, v3 = (LANTERN / f"lantern-v{n}.json" for n in (1, 2, 3))
        marks = LANTERN / "lantern-v2-marks.json"
        code, out, _ = self.run_loop("brief", v2, marks)
        self.assertEqual(code, 0)
        self.assertIn("- `tassel-4`: rotate keys at 34, 43, 65, 79, 91, 96\n", out)
        self.assertRegex(out, r"`swing`.*leave it alone")
        self.assertEqual(self.run_loop("compare", v2, v3, marks)[0], 0)
        self.assertEqual(self.run_loop("compare", v2, v1, marks)[0], 1)
        for change in ({"blend": "additive"}, {"color": "ff0000ff"}):
            data = json.loads(v3.read_text(encoding="utf-8"))
            next(slot for slot in data["slots"] if slot["name"] == "tassel").update(change)
            changed = self.home / "changed.json"
            changed.write_text(json.dumps(data), encoding="utf-8")
            code, out, _ = self.run_loop("compare", v2, changed, marks)
            self.assertEqual(code, 1, change)
            self.assertIn("OUTSIDE  tassel: ", out)
        code, _, err = self.run_loop("compare", v3, v2, marks)
        self.assertEqual(code, 2)
        self.assertIn("another version", err)

    def preview(self, source):
        folder = self.home / "preview"
        folder.mkdir()
        (folder / "clip.mp4").write_bytes(b"video")
        (folder / "preview.json").write_text(json.dumps({
            "sourceSha256": loop.sha256(source), "fps": 30, "size": [480, 720], "view": [-330, -910, 660, 990],
            "media": {"gust": {"video": "clip.mp4"}}}), encoding="utf-8")
        return folder

    def test_page_embeds_the_clip(self):
        source = LANTERN / "lantern-v2.json"
        folder = self.preview(source)
        code, _, err = self.run_loop("page", source, "--clip", "gust", "--loop", "--preview", folder, "--lang", "en")
        self.assertEqual(code, 0, err)
        html = (folder / "review.html").read_text(encoding="utf-8")
        self.assertIn(loop.sha256(source), html)
        self.assertNotIn("/*DATA*/", html)

    def test_page_refuses_missing_video_without_writing_page(self):
        source = LANTERN / "lantern-v2.json"
        folder = self.preview(source)
        (folder / "clip.mp4").unlink()
        command = ("page", source, "--clip", "gust", "--loop", "--preview", folder)
        for with_errors in ((), ("--with-errors",)):
            with self.subTest(with_errors=with_errors):
                code, _, err = self.run_loop(*command, *with_errors)
                self.assertEqual(code, 2)
                self.assertIn("clip.mp4", err)
                self.assertFalse((folder / "review.html").exists())

    def test_page_refuses_video_directory_without_overwriting_page(self):
        source = LANTERN / "lantern-v2.json"
        folder = self.preview(source)
        (folder / "clip.mp4").unlink()
        (folder / "clip.mp4").mkdir()
        page = folder / "review.html"
        page.write_text("original page", encoding="utf-8")
        code, _, err = self.run_loop("page", source, "--clip", "gust", "--loop", "--preview", folder)
        self.assertEqual(code, 2)
        self.assertIn("clip.mp4", err)
        self.assertEqual(page.read_text(encoding="utf-8"), "original page")

    @unittest.skipUnless(CHROME, "set LAB_REVIEW_CHROME to a Chromium executable")
    def test_page_keyboard_shortcuts_after_a_button_click(self):
        source = LANTERN / "lantern-v2.json"
        folder = self.preview(source)
        code, _, err = self.run_loop("page", source, "--clip", "gust", "--loop", "--preview", folder, "--lang", "en")
        self.assertEqual(code, 0, err)
        path = folder / "review.html"
        html = path.read_text(encoding="utf-8")
        script = """<script>
const key = (id, key) => document.getElementById(id).dispatchEvent(new KeyboardEvent("keydown", {
  key, bubbles: true, cancelable: true,
}));
const next = document.getElementById("next");
const frameNumber = () => document.getElementById("seek").value;
next.click();
next.focus();
const right = key("next", "ArrowRight"), afterRight = frameNumber();
const left = key("next", "ArrowLeft"), afterLeft = frameNumber();
const space = key("next", " ");
const note = key("note", "ArrowRight"), number = key("first", "ArrowLeft");
document.body.dataset.keys = [right, afterRight, left, afterLeft, space, note, number, frameNumber()].join(",");
</script>"""
        path.write_text(html.replace("</html>", script + "</html>"), encoding="utf-8")
        with headless_chrome.session("--disable-background-networking", "--dump-dom", path.as_uri(), browser=CHROME,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8") as chrome:
            out, err = chrome.communicate(timeout=30)
        self.assertEqual(chrome.returncode, 0, err)
        self.assertIn('data-keys="false,2,false,1,true,true,true,1"', out)

    def test_page_refuses_errors_and_old_previews(self):
        broken = LANTERN / "lantern-v1.json"
        folder = self.preview(broken)
        self.assertEqual(self.run_loop("page", broken, "--clip", "gust", "--loop", "--preview", folder)[0], 2)
        self.assertEqual(self.run_loop("page", broken, "--clip", "gust", "--loop", "--preview", folder, "--with-errors")[0], 0)
        code, _, err = self.run_loop("page", LANTERN / "lantern-v2.json", "--clip", "gust", "--preview", folder)
        self.assertEqual(code, 2)
        self.assertIn("another version", err)

    def test_handoff_needs_an_approval_of_this_file(self):
        source, images, out = LANTERN / "lantern-v3.json", LANTERN / "images", self.home / "out"
        base = ("handoff", source, "--clip", "gust", "--loop", "--images", images, "--output", out, "--approval")
        self.assertEqual(self.run_loop(*base, self.saved(source, "changes"))[0], 2)
        self.assertEqual(self.run_loop(*base, self.saved(LANTERN / "lantern-v2.json", "approved"))[0], 2)
        self.assertFalse(out.exists())
        code, _, err = self.run_loop(*base, self.saved(source, "approved"))
        self.assertEqual(code, 0, err)
        text = (out / "HANDOFF.md").read_text(encoding="utf-8")
        self.assertIn(loop.sha256(source), text)
        self.assertIn("Import and playback in the game engine", text)
        self.assertEqual(len(list((out / "images").iterdir())), 5)
        self.assertEqual(self.run_loop(*base, self.saved(source, "approved"))[0], 2)

    def test_marks_must_fit_the_clip(self):
        source = LANTERN / "lantern-v2.json"
        for mark in ({"frames": [90, 200], "parts": ["tassel"], "note": ""}, {"frames": [1, 2], "parts": ["door"], "note": ""}):
            self.assertEqual(self.run_loop("brief", source, self.saved(source, "changes", [mark]))[0], 2)

    def test_commands_accept_names_with_spaces_and_accents(self):
        # Artists name files like "đèn lồng 2.json" and keep them in folders with spaces.
        work = self.home / "đèn lồng" / "bản xem trước"
        work.mkdir(parents=True)
        source = work / "đèn lồng 2.json"
        data = json.loads((LANTERN / "lantern-v2.json").read_text(encoding="utf-8"))
        source.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        code, out, err = self.run_loop("check", source, "--clip", "gust", "--loop")
        self.assertEqual(code, 0, err)

        (work / "clip.mp4").write_bytes(b"video")
        (work / "preview.json").write_text(json.dumps({
            "sourceSha256": loop.sha256(source), "fps": 30, "size": [480, 720], "view": [-330, -910, 660, 990],
            "media": {"gust": {"video": "clip.mp4"}}}), encoding="utf-8")
        code, _, err = self.run_loop("page", source, "--clip", "gust", "--loop", "--preview", work, "--lang", "en")
        self.assertEqual(code, 0, err)
        html = (work / "review.html").read_text(encoding="utf-8")
        self.assertIn(loop.sha256(source), html)
        self.assertNotIn("/*DATA*/", html)

        out_dir = self.home / "bản giao" / "đèn lồng"
        code, _, err = self.run_loop("handoff", source, "--clip", "gust", "--loop", "--images", LANTERN / "images",
                                     "--output", out_dir, "--approval", self.saved(source, "approved"))
        self.assertEqual(code, 0, err)
        self.assertIn(loop.sha256(source), (out_dir / "HANDOFF.md").read_text(encoding="utf-8"))
        self.assertEqual(len(list((out_dir / "images").iterdir())), 5)

    def test_inputs_are_not_changed(self):
        data = skeleton()
        before = copy.deepcopy(data)
        checks.run(pose.Rig(data), "wave", loop=True)
        self.assertEqual(data, before)


if __name__ == "__main__":
    unittest.main()
