"""Tests for the repository scripts. Standard library only."""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import check_hygiene  # noqa: E402
import lab_env  # noqa: E402
import run_tests  # noqa: E402
import t3lab  # noqa: E402


class Environment(unittest.TestCase):
    def test_utf8_and_full_length_temp(self):
        env = lab_env.environment()
        self.assertEqual(env["PYTHONUTF8"], "1")
        if sys.platform == "win32":
            self.assertEqual(env["TEMP"], str(Path(env["TEMP"]).resolve()))
            self.assertEqual(env["TEMP"], env["TMP"])


class Hygiene(unittest.TestCase):
    def errors(self, name: str, data: bytes = b"ok\n") -> list[str]:
        return check_hygiene.inspect(name, data)[0]

    def test_rejects(self):
        for name in ("art/hero.PSD", "x/sample.spine", "lab/work/a.txt", "lab/library/b.json", "a/.env",
                     "id_rsa", "lab/workflows/rig/hero.png", "docs/contributors/shot.jpg", "examples/chest/another.psd",
                     "examples/chest/unity/unrelated.png"):
            with self.subTest(name):
                self.assertTrue(self.errors(name))

    def test_accepts(self):
        for name in ("lab/tools/a.py", "docs/assets/banner.svg", "lab/docs/work.md", "docs/assets/flow.png",
                     "examples/lantern/images/body.png", "examples/chest/images/body.png",
                     "examples/chest/burst-sheet/sheet.png", "examples/chest/unity/gold-star.png",
                     "examples/chest/chest.psd", "examples/chest/chest-faults.psd"):
            with self.subTest(name):
                self.assertEqual(self.errors(name), [])

    def test_secret_is_found_but_not_printed(self):
        token = "ghp_" + "A" * 36
        self.assertEqual(self.errors("a.md", f"one\nkey {token}\n".encode()),
                         ["line 2: looks like a credential"])

    def test_large_file(self):
        large = b"x" * (check_hygiene.MAX_BYTES + 1)
        self.assertTrue(self.errors("a.json", large))
        self.assertTrue(self.errors("docs/assets/flow.png", large))
        self.assertTrue(self.errors("examples/chest/chest.psd", large))
        self.assertEqual(self.errors("docs/assets/demo.webp", large), [])
        self.assertTrue(self.errors("docs/assets/demo.webp", b"x" * (check_hygiene.MAX_DEMO_BYTES + 1)))

    def test_personal_path_is_a_note(self):
        errors, notes = check_hygiene.inspect("a.md", b"C:/Users/someone/x\nC:/Users/YOUR_USER/x\n")
        self.assertEqual((errors, len(notes)), ([], 1))


class Command(unittest.TestCase):
    def test_discovery(self):
        table = t3lab.commands()
        self.assertIn("lab/doctor", table)
        self.assertIn("t3/validate", table)
        self.assertFalse([key for key in table if "vendor" in key or "/test" in key])

    def test_resolve(self):
        table = t3lab.commands()
        self.assertEqual(t3lab.resolve("motion-study/study", table), "lab/motion-study/study")
        self.assertEqual(t3lab.resolve("doctor.py", table), "lab/doctor")
        with self.assertRaises(SystemExit):
            t3lab.resolve("no-such-command", table)

    def test_list_filter(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(t3lab.cmd_list("doctor"), 0)
        self.assertIn("lab/doctor", out.getvalue())


class Release(unittest.TestCase):
    def test_discovers_release_checks(self):
        t3 = {label for label, _, _ in run_tests.t3_jobs()}
        lab = {label for label, _, _ in run_tests.lab_jobs()}
        self.assertEqual("t3/scripts/test-system.py" in t3, sys.platform == "win32")
        self.assertIn("t3/scripts/test-vfx.py", t3)
        self.assertIn("lab/tools/test_host_setup.py", lab)
        self.assertIn("lab/tools/motion-study/test_study.py", lab)

    def test_version_matches_changelogs_and_lab_manifest(self):
        root = SCRIPTS.parent
        version = (root / "t3/VERSION").read_text(encoding="utf-8").strip()
        for filename in ("CHANGELOG.md", "t3/CHANGELOG.md"):
            text = (root / filename).read_text(encoding="utf-8")
            latest = re.search(r"^## (\d+\.\d+\.\d+)\b", text, re.M)
            self.assertEqual(latest[1] if latest else None, version, filename)
        lab = json.loads((root / "lab/config/lab-capabilities.json").read_text(encoding="utf-8"))
        self.assertEqual(lab["version"], version)


class Plugins(unittest.TestCase):
    ROOT = SCRIPTS.parent

    def test_every_skill_is_in_one_plugin(self):
        market = json.loads((self.ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        manifest = json.loads((self.ROOT / "t3/t3-manifest.json").read_text(encoding="utf-8"))
        listed = [path for plugin in market["plugins"] for path in plugin["skills"]]
        for path in listed:
            self.assertTrue((self.ROOT / path / "SKILL.md").is_file(), path)
        # t3-help explains the installer, so the plugins leave it out.
        self.assertEqual(sorted(path.rsplit("/", 1)[1] for path in listed),
                         sorted(set(manifest["skills"]) - {"t3-help"}))
        for page in ("README.md", "README.vi.md", "docs/ai-start.md", "docs/ai-start.vi.md"):
            text = (self.ROOT / page).read_text(encoding="utf-8")
            for plugin in market["plugins"]:
                self.assertIn(f"`{plugin['name']}`", text, page)

    @unittest.skipUnless(shutil.which("sh"), "needs a POSIX shell")
    def test_plugin_command_runs_from_another_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run([shutil.which("sh"), (self.ROOT / "bin/t3lab").as_posix(), "list", "rig-check"],
                                  cwd=folder, env=dict(lab_env.environment(), T3LAB_PYTHON=sys.executable),
                                  capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("lab/rig-check/rig", done.stdout)


class Translations(unittest.TestCase):
    """The English and Vietnamese pages must offer the same commands and skills."""

    def parts(self, name: str) -> tuple[list[str], list[str]]:
        text = (SCRIPTS.parent / name).read_text(encoding="utf-8")
        commands = re.findall(r"(?:claude|codex) plugin [a-z][^`\n]*|(?:review-loop|rig-check|png-check)/\w+ examples[^`\n]*", text)
        return sorted(set(commands)), sorted(set(re.findall(r"skills/(t3-[a-z0-9-]+)/SKILL\.md", text)))

    def test_pages_match(self):
        english, vietnamese = self.parts("docs/ai-start.md"), self.parts("docs/ai-start.vi.md")
        self.assertEqual(english, vietnamese)
        self.assertEqual(len(english[1]), 17)
        english, vietnamese = self.parts("README.md"), self.parts("README.vi.md")
        self.assertEqual(english, vietnamese)
        install = [[line for line in page[0] if " plugin " in line] for page in (english, vietnamese)]
        self.assertEqual(*install)
        self.assertGreaterEqual(len(install[0]), 4)

    def test_lantern_preview_setup_matches(self):
        npm = [
            re.findall(r"^npm .*", (SCRIPTS.parent / name).read_text(encoding="utf-8"), re.M)
            for name in ("examples/lantern/README.en.md", "examples/lantern/README.md")
        ]
        self.assertEqual(*npm)
        self.assertTrue(npm[0])


if __name__ == "__main__":
    unittest.main()
