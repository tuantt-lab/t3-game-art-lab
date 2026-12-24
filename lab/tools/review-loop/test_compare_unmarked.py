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

    def test_a_part_that_moves(self):
        code, out = compare(lambda bones: bones["tag"]["rotate"][0].update(value=20))
        self.assertEqual(code, 1)
        self.assertIn("OUTSIDE  clip wave: tag changed at", out)
        self.assertIn("compare: the clips differ", out)


if __name__ == "__main__":
    unittest.main()
