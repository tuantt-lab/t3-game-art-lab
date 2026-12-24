"""Brightness jumps of effects that are already on screen."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checks  # noqa: E402
import pose  # noqa: E402
from sample_rig import skeleton  # noqa: E402


def flashes(keys, slot="glow", blend=None):
    """`keys`: (frame, alpha 0-1) with straight interpolation."""
    data = skeleton()
    data["animations"]["wave"]["slots"] = {slot: {"alpha": [{"time": frame / 30, "value": alpha} for frame, alpha in keys]}}
    if blend:
        next(item for item in data["slots"] if item["name"] == slot)["blend"] = blend
    return [item["frames"] for item in checks.run(pose.Rig(data), "wave") if item["kind"] == "flash"]


class FlashTests(unittest.TestCase):
    def test_a_step_while_visible(self):
        self.assertEqual(flashes([(0, 0.3), (9, 0.35), (10, 1), (30, 0.9)]), [[10, 10]])

    def test_quick_entrance_and_exit(self):
        self.assertEqual(flashes([(0, 0), (5, 0), (8, 1), (20, 1), (23, 0), (30, 0)]), [])

    def test_one_dark_frame(self):
        self.assertEqual(flashes([(0, 1), (9, 1), (10, 0), (11, 1), (30, 1)]), [[10, 11]])

    def test_only_effects_count(self):
        keys = [(0, 0.3), (9, 0.35), (10, 1), (30, 0.9)]
        self.assertEqual(flashes(keys, slot="tag"), [])
        self.assertEqual(flashes(keys, slot="tag", blend="additive"), [[10, 10]])


if __name__ == "__main__":
    unittest.main()
