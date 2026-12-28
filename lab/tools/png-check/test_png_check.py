import contextlib
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cutout  # noqa: E402
import pngs  # noqa: E402
import sequence  # noqa: E402

EXAMPLES = HERE.parents[2] / "examples"


def write(path, width, height, pixels, color=6, depth=8, extra=(), interlace=0, filters=lambda row: 0):
    """A PNG with the given row filters; `pixels` holds unfiltered samples."""
    step = pngs.CHANNELS[color] * depth // 8
    stride, rows, before = width * step, bytearray(), bytes(width * step)
    for y in range(height):
        line, kind = pixels[y * stride:(y + 1) * stride], filters(y)
        rows.append(kind)
        for i, value in enumerate(line):
            a = line[i - step] if i >= step else 0
            b, c = before[i], before[i - step] if i >= step else 0
            guess = [0, a, b, (a + b) // 2, min((abs(b - c), 0, a), (abs(a - c), 1, b), (abs(a + b - 2 * c), 2, c))[2]][kind]
            rows.append((value - guess) & 255)
        before = line
    chunks = [(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, color, 0, 0, interlace)), *extra,
              (b"IDAT", zlib.compress(bytes(rows))), (b"IEND", b"")]
    path.write_bytes(pngs.SIGNATURE + b"".join(struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
                                               for kind, body in chunks))
    return path


def picture(width, height, at):
    return bytes(value for y in range(height) for x in range(width) for value in at(x, y))


def square(size, left, side, alpha=255, color=(200, 200, 200)):
    return picture(size, size, lambda x, y: (*color, alpha) if left <= x < left + side and 10 <= y < 10 + side else (0, 0, 0, 0))


class Folder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)

    def command(self, module, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = module.main([str(arg) for arg in args])
        return code, out.getvalue(), err.getvalue()


class ReaderTests(Folder):
    def test_every_row_filter(self):
        pixels = picture(7, 10, lambda x, y: (x * 37 % 256, y * 91 % 256, (x * y * 13) % 256, (x * 50 + y * 9) % 256))
        path = write(self.home / "a.png", 7, 10, pixels, filters=lambda row: row % 5)
        self.assertEqual(pngs.read(path).rgba, pixels)

    def test_other_formats_become_rgba(self):
        rgb = pngs.read(write(self.home / "rgb.png", 1, 1, b"\1\2\3", color=2))
        self.assertEqual((rgb.rgba, rgb.has_alpha), (b"\1\2\3\xff", False))
        self.assertEqual(pngs.read(write(self.home / "gray.png", 1, 1, b"\7\x80", color=4)).rgba, b"\7\7\7\x80")
        deep = write(self.home / "deep.png", 1, 1, bytes([9, 0, 8, 0, 7, 0, 6, 0]), depth=16)
        self.assertEqual(pngs.read(deep).rgba, bytes([9, 8, 7, 6]))
        palette = write(self.home / "p.png", 2, 1, b"\0\1", color=3, extra=[(b"PLTE", b"\1\2\3\4\5\6"), (b"tRNS", b"\0")])
        self.assertEqual(pngs.read(palette).rgba, bytes([1, 2, 3, 0, 4, 5, 6, 255]))
        keyed = write(self.home / "k.png", 2, 1, bytes([1, 2, 3, 4, 5, 6]), color=2, extra=[(b"tRNS", bytes([0, 1, 0, 2, 0, 3]))])
        self.assertEqual(pngs.read(keyed).alpha, b"\0\xff")

    def test_unreadable_files_are_named(self):
        (self.home / "a.png").write_bytes(b"GIF89a")
        with self.assertRaisesRegex(pngs.PngError, "a.png: not a PNG"):
            pngs.read(self.home / "a.png")
        whole = write(self.home / "b.png", 9, 9, bytes(9 * 9 * 4)).read_bytes()
        (self.home / "b.png").write_bytes(whole[:-20])
        with self.assertRaisesRegex(pngs.PngError, "cut short"):
            pngs.read(self.home / "b.png")
        with self.assertRaisesRegex(pngs.PngError, "interlaced"):
            pngs.read(write(self.home / "c.png", 1, 1, bytes(4), interlace=1))
        for name, options in (("empty.png", {"width": 0, "height": 0}), ("colors.png", {"width": 1, "height": 1, "color": 3})):
            with self.assertRaisesRegex(pngs.PngError, f"{name}: damaged header"):
                pngs.read(write(self.home / name, pixels=bytes(1), **options))


class SequenceTests(Folder):
    def kinds(self, frames, loop=False, first=1):
        for old in self.home.glob("*.png"):
            old.unlink()
        for number, pixels in enumerate(frames, first):
            write(self.home / f"fx_{number:03}.png", 40, 40, pixels)
        _, findings = sequence.run(self.home, loop)
        return {item["kind"]: item for item in findings}

    def test_samples(self):
        code, out, _ = self.command(sequence, EXAMPLES / "glow-sequence/clean", "--loop")
        self.assertEqual(code, 0, out)
        code, out, _ = self.command(sequence, EXAMPLES / "glow-sequence/faults", "--fps", "24", "--loop")
        self.assertEqual(code, 1)
        self.assertIn("no file for frame 5", out)
        self.assertIn("glow_0011.png: brightness is", out)
        self.assertIn("glow_0013.png, glow_0014.png: the effect touches the right edge", out)
        self.assertIn("1 error(s), 2 warning(s)", out)

    def test_a_quick_entrance_and_exit_are_not_jumps(self):
        levels = [0, 80, 170, 255, 255, 250, 245, 240, 160, 80, 0]
        self.assertEqual(set(self.kinds([square(40, 10, 12, level) for level in levels])), {"empty-ends"})

    def test_brightness_step_that_stays(self):
        found = self.kinds([square(40, 10, 12, level) for level in [90, 92, 94, 96, 220, 222, 224, 226]])
        self.assertEqual(found["light-jump"]["files"], ["fx_005.png"])
        self.assertIn("goes up", found["light-jump"]["message"])

    def test_one_nearly_empty_frame(self):
        found = self.kinds([square(40, 10, 12, level) for level in [250] * 5 + [10] + [250] * 5])
        self.assertEqual(found["light-jump"]["files"], ["fx_006.png"])

    def test_size_jump(self):
        found = self.kinds([square(40, 5, side) for side in [10, 10, 11, 11, 25, 25, 26, 26]])
        self.assertEqual(found["size-jump"]["files"], ["fx_005.png"])

    def test_empty_frame_inside(self):
        blank = bytes(40 * 40 * 4)
        full = square(40, 10, 12)
        self.assertEqual(self.kinds([full, full, blank, full, full])["empty-frame"]["files"], ["fx_003.png"])
        self.assertEqual(set(self.kinds([blank, blank])), {"all-empty"})

    def test_loop_seam_and_double_frame(self):
        slide = [square(40, 4 + i, 12) for i in range(12)]
        self.assertIn("loop-seam", self.kinds(slide, loop=True))
        self.assertNotIn("loop-seam", self.kinds(slide))
        there_and_back = slide[:6] + slide[4:0:-1]
        self.assertEqual(self.kinds(there_and_back, loop=True), {})
        self.assertIn("loop-double", self.kinds(there_and_back + slide[:1], loop=True))

    def test_canvas_and_transparency(self):
        write(self.home / "a_1.png", 40, 40, square(40, 10, 12))
        write(self.home / "a_2.png", 20, 20, square(20, 5, 6))
        self.assertIn("canvas-differs", {item["kind"] for item in sequence.run(self.home)[1]})
        for name in ("a_1.png", "a_2.png"):
            write(self.home / name, 2, 2, bytes(12), color=2)
        self.assertEqual([item["kind"] for item in sequence.run(self.home)[1]], ["no-transparency"])

    def test_folder_must_hold_one_numbered_sequence(self):
        self.assertEqual(self.command(sequence, self.home)[0], 2)
        for name in ("a_1.png", "b_1.png"):
            write(self.home / name, 1, 1, bytes(4))
        code, _, err = self.command(sequence, self.home)
        self.assertEqual(code, 2)
        self.assertIn("more than one sequence", err)
        write(self.home / "note.png", 1, 1, bytes(4))
        self.assertIn("unlike note.png", self.command(sequence, self.home)[2])

    def test_png_directories_do_not_count_as_frames(self):
        (self.home / "shot_0002.png").mkdir()
        code, _, err = self.command(sequence, self.home)
        self.assertEqual(code, 2)
        self.assertIn("no PNG files", err)

        for number in (1, 3):
            write(self.home / f"shot_{number:04}.png", 40, 40, square(40, 10, 12))
        code, out, _ = self.command(sequence, self.home)
        self.assertEqual(code, 1)
        self.assertIn("no file for frame 2", out)

    def test_names_from_a_windows_rename(self):
        for number in (1, 2, 4):
            write(self.home / f"nổ lửa ({number}).png", 40, 40, square(40, 10, 12))
        code, out, _ = self.command(sequence, self.home)
        self.assertEqual(code, 1)
        self.assertIn("no file for frame 3", out)


class CutoutTests(Folder):
    def kinds(self, pixels, size=40, **options):
        image = pngs.read(write(self.home / "piece.png", size, size, pixels, **options))
        return {item["kind"]: item["message"] for item in cutout.inspect(image)}

    def test_lantern_pieces(self):
        code, out, _ = self.command(cutout, EXAMPLES / "lantern/images")
        self.assertEqual(code, 1)
        self.assertIn("cord.png: 1 loose bit(s)", out)
        self.assertIn("5 piece(s), 1 warning(s)", out)

    def test_clean_piece(self):
        self.assertEqual(self.kinds(square(40, 10, 20)), {})

    def test_straight_cut_and_specks(self):
        def at(x, y):
            return (200, 200, 200, 255) if (x >= 15 and 5 <= y < 30) or (x, y) == (3, 35) else (0, 0, 0, 0)
        found = self.kinds(picture(40, 40, at))
        self.assertIn("right (25 px)", found["straight-cut"])
        self.assertIn("(3, 35)", found["specks"])

    def test_fringe_names_the_side(self):
        def ringed(edge):
            def at(x, y):
                inside, ring = 10 <= x < 30 and 10 <= y < 30, 9 <= x < 31 and 9 <= y < 31
                return (120, 60, 40, 255) if inside else (*edge, 120) if ring else (0, 0, 0, 0)
            return picture(40, 40, at)
        self.assertIn("lighter", self.kinds(ringed((255, 255, 255)))["fringe"])
        self.assertIn("darker", self.kinds(ringed((0, 0, 0)))["fringe"])
        self.assertEqual(self.kinds(ringed((125, 62, 44))), {})

    def test_opaque_and_empty(self):
        self.assertEqual(set(self.kinds(bytes([9, 9, 9, 255]) * 1600)), {"no-transparency"})
        self.assertEqual(set(self.kinds(bytes(6400))), {"empty"})

    def test_page_shows_each_piece_and_is_never_overwritten(self):
        write(self.home / "a<b.png" if sys.platform != "win32" else self.home / "a&b.png", 40, 40, square(40, 10, 20))
        page = self.home / "review.html"
        self.assertEqual(self.command(cutout, self.home, "--page", page)[0], 0)
        html = page.read_text(encoding="utf-8")
        self.assertEqual(html.count("data:image/png;base64,"), 3)
        self.assertNotIn("a&b.png", html)
        self.assertEqual(self.command(cutout, self.home, "--page", page)[0], 2)

    def test_json_report(self):
        write(self.home / "a.png", 40, 40, square(40, 10, 20))
        self.command(cutout, self.home / "a.png", "--json", self.home / "out.json")
        self.assertEqual(json.loads((self.home / "out.json").read_text(encoding="utf-8")), [{"file": "a.png", "size": [40, 40], "findings": []}])


if __name__ == "__main__":
    unittest.main()
