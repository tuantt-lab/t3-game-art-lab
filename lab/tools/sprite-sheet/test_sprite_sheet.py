from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "png-check"))
import pngs  # noqa: E402
from test_png_check import write  # noqa: E402


class SheetTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.frames = self.home / "frames"
        self.frames.mkdir()
        self.atlas = self.home / "atlas"

    def cli(self, command, *args, code=0):
        done = subprocess.run([sys.executable, str(HERE / "sheet.py"), command, *map(str, args), "--json"],
                              text=True, encoding="utf-8", capture_output=True, timeout=15)
        self.assertEqual(done.returncode, code, done.stderr + done.stdout)
        return json.loads(done.stdout)

    def test_roundtrip_crop_padding_order_and_preview(self):
        width, height = 6, 4
        for name, x, y in (("frame10.png", 3, 2), ("frame2.png", 2, 1)):
            pixels = bytearray(width * height * 4)
            pixels[:4] = b"\x72\x0a\x35\0"  # RGB stored outside the crop under zero alpha
            start = (y * width + x) * 4
            pixels[start:start + 4] = b"\x04\x29\x5f\x01"  # alpha 1 still belongs to the crop
            write(self.frames / name, width, height, pixels, filters=lambda row: row % 4)
        self.cli("pack", self.frames, self.atlas, "--padding", 1, "--fps", 12.5, "--max-size", 5)
        metadata, image = self.atlas / "sheet.json", self.atlas / "sheet.png"
        meta = json.loads(metadata.read_text(encoding="utf-8"))
        self.assertEqual(meta["crop"], [2, 1, 4, 3])
        self.assertEqual(meta["fps"], 12.5)
        self.assertEqual([f["file"] for f in meta["frames"]], ["frame2.png", "frame10.png"])
        rendered = pngs.read(image)
        first, second = [f["rect"] for f in meta["frames"]]
        self.assertEqual(first, [0, 0, 2, 2])
        gap = rendered.rgba[rendered.width * 2 * 4:rendered.width * 3 * 4] if second[1] else rendered.rgba[8:12]
        self.assertEqual(set(gap), {0})
        restored = self.home / "restored"
        self.cli("split", image, metadata, restored)
        for original in self.frames.iterdir():
            self.assertEqual(pngs.read(original, native=True), pngs.read(restored / original.name, native=True))
        page = self.home / "play.html"
        self.cli("preview", image, metadata, page)
        html = page.read_text(encoding="utf-8")
        self.assertIn("data:image/png;base64,", html)
        self.assertIn('"fps": 12.5', html)
        self.assertNotIn("@CONFIG@", html)
        self.cli("preview", image, metadata, page, code=2)

    def test_keeps_low_16_bit_samples_and_key_precision(self):
        source = self.frames / "keyed.png"
        key = b"\x01\x12\x02\x23\x03\x34"
        visible = key[:-1] + b"\x35"
        write(source, 2, 1, key + visible, color=2, depth=16, extra=[(b"tRNS", key)])
        self.cli("pack", self.frames, self.atlas)
        restored = self.home / "restored"
        self.cli("split", self.atlas / "sheet.png", self.atlas / "sheet.json", restored)
        self.assertEqual(pngs.read(restored / source.name, native=True).rgba, key + b"\0\0" + visible + b"\xff\xff")

    def test_impossible_fit_and_incompatible_frames(self):
        write(self.frames / "f1.png", 2, 2, b"\xff" * 16)
        write(self.frames / "f2.png", 2, 2, b"\xff" * 16)
        result = self.cli("pack", self.frames, self.atlas, "--max-size", 3, code=1)
        self.assertEqual(result["findings"][0]["code"], "texture-limit")
        self.assertFalse(self.atlas.exists())
        write(self.frames / "f2.png", 1, 1, b"\0\1\2", color=2)
        self.assertEqual(self.cli("pack", self.frames, self.atlas, code=1)["findings"][0]["code"], "alpha-missing")
        write(self.frames / "f2.png", 1, 1, b"\0\1\2\3")
        self.assertEqual(self.cli("pack", self.frames, self.atlas, code=1)["findings"][0]["code"], "frame-format")

    def test_corrupt_png_and_tampered_metadata(self):
        source = write(self.frames / "f1.png", 2, 1, b"\x78\0\0\0\x01\x02\x03\xff")
        original = source.read_bytes()
        source.write_bytes(original[:-1])
        self.assertIn("cut short", self.cli("pack", self.frames, self.atlas, code=2)["error"])
        damaged = bytearray(original)
        damaged[29] ^= 1  # IHDR checksum
        source.write_bytes(damaged)
        self.assertIn("checksum", self.cli("pack", self.frames, self.atlas, code=2)["error"])
        source.write_bytes(original)
        self.cli("pack", self.frames, self.atlas)
        metadata = self.atlas / "sheet.json"
        meta = json.loads(metadata.read_text(encoding="utf-8"))
        frame = meta["frames"][0]
        frame["file"] = "../escaped.png"
        metadata.write_text(json.dumps(meta), encoding="utf-8")
        restored = self.home / "restored"
        self.cli("split", self.atlas / "sheet.png", metadata, restored, code=2)
        frame["file"], frame["outside_rgba"] = "f1.png", "AAAA"
        metadata.write_text(json.dumps(meta), encoding="utf-8")
        self.cli("split", self.atlas / "sheet.png", metadata, restored, code=2)
        self.assertFalse(restored.exists())

    def test_all_transparent_sequence_is_valid(self):
        source = write(self.frames / "empty.png", 4, 3, b"\x43\x01\x90\0" * 12)
        result = self.cli("pack", self.frames, self.atlas)
        self.assertEqual(result["size"], [1, 1])
        restored = self.home / "restored"
        self.cli("split", self.atlas / "sheet.png", self.atlas / "sheet.json", restored)
        self.assertEqual(pngs.read(source), pngs.read(restored / source.name))
