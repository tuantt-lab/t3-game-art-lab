"""Tests for temporary folders whose owner was killed. Everything happens in a TEMP of its own."""
import contextlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import lab_temp  # noqa: E402

OWNER = """import sys; sys.path.insert(0, sys.argv[1]); import lab_temp
with lab_temp.folder("spine-preview-") as path:
    (path / "a/b").mkdir(parents=True); (path / "a/b/f").write_text("x"); print(path, flush=True); input()"""


def link(target, path):
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(target), str(path))
    else:
        os.symlink(target, path)


class LabTemp(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(mock.patch.object(tempfile, "tempdir", str(self.base)))
        self.enterContext(mock.patch.object(lab_temp, "SWEEP", 60))

    def dead(self):
        """What a killed run leaves: the folder and its entry, with the lock gone."""
        path = Path(tempfile.mkdtemp(prefix="spine-preview-"))
        lab_temp._enter(path).close()
        (path / "Default").mkdir()
        (path / "Default/Cache").write_text("x", encoding="utf-8")
        return path

    def left(self):
        return sorted(path.relative_to(self.base).as_posix() for path in self.base.rglob("*") if path != lab_temp.register())

    def test_the_next_run_deletes_what_a_killed_one_left(self):
        env = dict(os.environ, **dict.fromkeys(("TEMP", "TMP", "TMPDIR"), str(self.base)))
        with subprocess.Popen([sys.executable, "-c", OWNER, str(TOOLS)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              env=env, encoding="utf-8") as owner:
            try:
                path = Path(owner.stdout.readline().strip())
                lab_temp.sweep()
                self.assertTrue((path / "a/b/f").is_file(), "its owner is alive")
            finally:
                owner.kill()
        self.assertTrue(path.exists())
        with lab_temp.folder("other-"):
            self.assertFalse(path.exists())
        self.assertEqual(self.left(), [])

    def test_a_folder_is_deleted_after_an_error(self):
        with self.assertRaises(KeyError), lab_temp.folder("spine-preview-") as path:
            (path / "file").touch()
            raise KeyError
        self.assertEqual(self.left(), [])

    def test_folders_of_others_are_kept(self):
        stranger = self.base / "spine-preview-abcd1234"
        stranger.mkdir()
        reused, copied = self.dead(), self.dead()
        shutil.rmtree(reused)
        reused.mkdir()  # the same path, but somebody else's folder now
        (copied / lab_temp.MARK).write_text(reused.name, encoding="ascii")
        for path in (stranger, reused, copied):
            (path / "mine.txt").touch()
        lab_temp.sweep()
        self.assertTrue(all((path / "mine.txt").is_file() for path in (stranger, reused, copied)))
        self.assertEqual(list(lab_temp.register().iterdir()), [], "an entry that fits no folder is dropped")

    def test_files_of_others_in_the_register_are_kept(self):
        """Such as an entry whose owner has not locked it yet, which is empty."""
        lab_temp.register().mkdir()
        for name, data in (("new", b""), ("notes.txt", b"mine"), ("away", str(self.base).encode())):
            (lab_temp.register() / name).write_bytes(data)
        lab_temp.sweep()
        self.assertEqual(self.left(), ["t3lab-temp/away", "t3lab-temp/new", "t3lab-temp/notes.txt"])

    def test_links_and_junctions_are_not_followed(self):
        outside = self.base / "outside"
        (outside / "deep").mkdir(parents=True)
        (outside / "deep/keep.txt").touch()
        inside, replaced = self.dead(), self.dead()
        link(outside, inside / "top")
        link(outside, inside / "Default/nested")
        shutil.copy(replaced / lab_temp.MARK, outside)
        shutil.rmtree(replaced)
        link(outside, replaced)
        lab_temp.sweep()
        self.assertFalse(inside.exists())
        self.assertTrue((outside / "deep/keep.txt").is_file())
        self.assertTrue((outside / lab_temp.MARK).is_file())
        os.unlink(replaced)

    def test_a_link_in_place_of_the_folder_is_not_followed(self):
        """Swapped while its owner runs."""
        outside, note = self.base / "outside", io.StringIO()
        outside.mkdir()
        (outside / "keep.txt").touch()
        with mock.patch.object(lab_temp, "HELD", 0), contextlib.redirect_stderr(note):
            with lab_temp.folder("spine-preview-") as path:
                shutil.rmtree(path)
                link(outside, path)
        self.assertIn(str(path), note.getvalue())
        self.assertTrue((outside / "keep.txt").is_file())
        os.unlink(path)

    def test_read_only_files_are_deleted(self):
        path = self.dead()
        for name in ("top.png", "Default/deep.png"):
            (path / name).touch()
            (path / name).chmod(0o444)
        lab_temp.sweep()
        self.assertEqual(self.left(), [])

    def test_a_cleaner_that_fails_halfway_leaves_it_to_the_next(self):
        path = self.dead()
        for blocked in (mock.patch.object(shutil, "rmtree", side_effect=PermissionError("in use")),
                        mock.patch.object(Path, "rmdir", side_effect=PermissionError("in use"))):
            with blocked:
                lab_temp.sweep()
            self.assertTrue((path / lab_temp.MARK).is_file())
        lab_temp.sweep()
        self.assertEqual(self.left(), [])

    def test_many_cleaners_at_once(self):
        with lab_temp.folder("mine-") as mine:
            for _ in range(40):
                self.dead()
            threads = [threading.Thread(target=lab_temp.sweep) for _ in range(6)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            lab_temp.sweep()  # an entry that two of them opened at the same moment stays for the next
            self.assertEqual(self.left(), sorted([mine.name, f"{mine.name}/{lab_temp.MARK}", f"t3lab-temp/{mine.name}"]))

    def test_a_run_works_without_a_register(self):
        lab_temp.register().write_text("a file is in the way", encoding="utf-8")
        with lab_temp.folder("spine-preview-") as path:
            (path / "frames").mkdir()
        self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
