import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import psd  # noqa: E402


def pack(fields, *values):
    return struct.pack(">" + fields, *values)


def tagged(key, data, psb=False):
    wide = psb and key.decode("ascii") in psd.WIDE_PSB
    return b"8BIM" + key + pack("Q" if wide else "I", len(data)) + data + b"\0" * (len(data) % 2)


def layer(name, *, bounds=(2, 1, 5, 6), tags=(), section=None, section_key=b"lsct", blend=b"norm", flags=0, clipping=0,
          opacity=255, mask=False, psb=False, channel_bytes=0):
    # Input bounds use the on-disk order: top, left, bottom, right.
    pascal = b"\x05Layer\0\0"
    unicode_name = (name + "\0").encode("utf-16-be")
    info = tagged(b"luni", pack("I", len(unicode_name) // 2) + unicode_name)
    if section is not None:
        # Section dividers use a four-byte length in 8BIM blocks, including in PSB.
        info += tagged(section_key, pack("I", section))
    info += b"".join(tagged(key, data, psb) for key, data in tags)
    mask_data = bytes(20) if mask else b""
    extra = pack("I", len(mask_data)) + mask_data + pack("I", 0) + pascal + info
    channel = pack("hQ" if psb else "hI", 0, channel_bytes) if channel_bytes else b""
    return (pack("iiiiH", *bounds, bool(channel_bytes)) + channel + b"8BIM" + blend
            + pack("BBBBI", opacity, clipping, flags, 0, len(extra)) + extra)


def header(psb=False, depth=8, color=3):
    return pack("4sH6sHIIHHII", b"8BPS", 2 if psb else 1, b"", 3, 16, 16, depth, color, 0, 0)


def document(records, psb=False, depth=8, color=3, alternate=False):
    # Negative count is legal and still names the number of layer records.
    info = pack("h", -len(records)) + b"".join(records)
    info += b"\0" * (len(info) % 2)
    length = "Q" if psb else "I"
    if alternate:
        area = pack(length, 0) + pack("I", 0) + tagged(b"Lr16" if depth == 16 else b"Lr32", info, psb)
    else:
        area = pack(length, len(info)) + info + pack("I", 0)
    return header(psb, depth, color) + pack(length, len(area)) + area + pack("H", 0) + bytes(16 * 16 * 3)


class PsdTests(unittest.TestCase):
    def cli(self, data, code=0, suffix=".psd"):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ("test" + suffix)
            path.write_bytes(data)
            done = subprocess.run([sys.executable, str(HERE / "psd.py"), str(path), "--json"],
                                  text=True, encoding="utf-8", capture_output=True, timeout=15)
        self.assertEqual(done.returncode, code, done.stderr + done.stdout)
        return json.loads(done.stdout)

    def test_group_unicode_and_layer_metadata(self):
        data = document([
            layer("divider", section=3),
            layer("curves", bounds=(0, 0, 0, 0), tags=[(b"curv", bytes(8))]),
            layer("source", tags=[(b"SoLE", b"soLD" + pack("I", 4))]),
            layer("Chữ ✨", mask=True, opacity=127, clipping=1,
                  tags=[(b"TySh", bytes(8)), (b"lfx2", bytes(8)), (b"vmsk", bytes(8))]),
            layer("Nhãn", section=2, blend=b"pass", bounds=(0, 0, 0, 0)),
        ])
        result = self.cli(data)
        group, = result["layers"]
        text, smart, adjustment = group["children"]
        self.assertEqual((group["kind"], group["name"], group["expanded"]), ("group", "Nhãn", False))
        self.assertEqual((text["kind"], text["name"], text["opacity"], text["clipping"]), ("text", "Chữ ✨", 127, "clipped"))
        self.assertEqual(text["mask"], {"pixel": True, "vector": True})
        self.assertEqual(text["effects"], ["lfx2"])
        self.assertEqual((smart["kind"], adjustment["kind"]), ("smart-object", "adjustment"))

    def test_targets_real_handoff_risks_and_skips_common_choices(self):
        result = self.cli(document([
            layer("piece", bounds=(-5, -5, 3, 3), blend=b"mul "),
            layer("piece", blend=b"over"),
            layer("off", bounds=(20, 20, 21, 21)),
            layer("A<B", bounds=(0, 0, 0, 0)),
            layer("guide<", flags=2, bounds=(0, 0, 0, 0)),
            layer("line/part [path:/gear/wheel]", blend=b"lddg"),
            layer("hidden", section=3),
            layer("hidden<child", bounds=(0, 0, 0, 0)),
            layer("hidden group", section=1, flags=2),
        ], color=4), 1)
        found = {item["code"]: item for item in result["findings"]}
        self.assertEqual(set(found), {"color-format", "spine-blend", "duplicate-name", "unsafe-filename",
                                      "empty-layer", "outside-canvas"})
        self.assertEqual(found["spine-blend"]["path"], ["piece"])
        self.assertEqual(len(result["findings"]), len(found))
        self.assertEqual(len(found["duplicate-name"]["records"]), 2)
        self.assertTrue(all(item["severity"] == "warn" for item in found.values()))

    def test_nested_section_dividers_with_lsct_and_lsdk(self):
        names = [f"Group {index}" for index in range(63)]
        for psb in (False, True):
            with self.subTest(psb=psb):
                divider = layer("end", section=3, section_key=b"lsdk", psb=psb)
                records = [layer("end", section=3, psb=psb)] + [divider] * 62
                records.append(layer("sprite", psb=psb))
                records.append(layer(names[-1], section=2, section_key=b"lsdk", psb=psb))
                records.extend(layer(name, section=1, psb=psb) for name in reversed(names[:-1]))
                result = self.cli(document(records, psb=psb), suffix=".psb" if psb else ".psd")
                self.assertEqual(result["findings"], [])
                children = result["layers"]
                for name in names:
                    group, = children
                    self.assertEqual((group["name"], group["kind"], group["expanded"]),
                                     (name, "group", name != names[-1]))
                    children = group["children"]
                sprite, = children
                self.assertEqual((sprite["name"], sprite["children"]), ("sprite", []))

    def test_psb_alternate_16bit_table_and_unknown_tag(self):
        result = self.cli(document([layer("深い", psb=True, tags=[(b"ZZzz", b"data")])],
                                   psb=True, depth=16, alternate=True), 1, ".psb")
        self.assertEqual(result["document"]["format"], "PSB")
        self.assertEqual(result["layers"][0]["name"], "深い")
        self.assertEqual([item["code"] for item in result["findings"]], ["color-format"])

    def test_truncation_and_invalid_lengths(self):
        data = document([layer("one")])
        for bad in (b"not a photoshop file", data[:80], data[:34] + b"\xff" * 4 + data[38:],
                    document([layer("bad channel size", channel_bytes=999)])):
            with self.subTest(prefix=bad[:16]):
                self.assertIn("error", self.cli(bad, code=2))

    def test_psb_seeks_past_more_than_four_gibibytes_of_channel_data(self):
        channel_bytes = 1 << 32
        records = pack("h", 1) + layer("large channel", psb=True, channel_bytes=channel_bytes)
        layer_bytes = len(records) + channel_bytes
        first = header(psb=True) + pack("QQ", 8 + layer_bytes + 4, layer_bytes) + records
        last = pack("IH", 0, 0)
        end = len(first) + channel_bytes + len(last)

        class Sparse(io.RawIOBase):
            offset = 0

            def tell(self):
                return self.offset

            def seek(self, position, whence=os.SEEK_SET):
                self.offset = self.offset + position if whence == os.SEEK_CUR else position

            def read(self, length):
                if self.offset < len(first):
                    data = first[self.offset:self.offset + length]
                elif self.offset >= end - len(last):
                    start = self.offset - (end - len(last))
                    data = last[start:start + length]
                else:
                    raise AssertionError("channel data must be skipped by seeking")
                self.offset += len(data)
                return data

        meta, layers = psd.read_document(Sparse(), end)
        self.assertEqual(meta["format"], "PSB")
        self.assertEqual(layers[0]["name"], "large channel")
