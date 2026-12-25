"""Tests for the one place that starts a browser. A script plays the browser, except in the last test."""
import contextlib
import io
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
sys.path[:0] = [str(TOOLS), str(TOOLS / "spine-preview")]
import headless_chrome  # noqa: E402
import preview  # noqa: E402

GHOST = "no-such-browser"
OWN = {"lab/tools/headless_chrome.py", "lab/tools/test_headless_chrome.py"}
OPENS = re.compile(r"--user-data-dir|--headless|chrome\.exe|msedge|google[- ]chrome|start-process\s+\W?chrome|chrome-launcher"
                   r"|selenium|playwright|p[uy]ppeteer|\b(popen|run|call|check_output|spawn|spawnsync|execfile)\([\s\W]*[\w.]*(browser|chrome)", re.I)

# The browser and a helper that outlives it. Each holds a connection to the test, which breaks when the process ends.
FAKE = """
import pathlib, socket, subprocess, sys, time
flags = sys.argv[1:]
if "--helper" not in flags:
    subprocess.Popen([sys.executable, __file__, "--helper", *flags])
profile = pathlib.Path(next(flag.split("=", 1)[1] for flag in flags if flag.startswith("--user-data-dir=")))
held = open(profile / f"held-{len(flags)}", "w")
line = socket.create_connection(("127.0.0.1", int(pathlib.Path(__file__).with_name("port").read_text())))
line.sendall(b"x")
time.sleep(300)
"""
RUN = """
import pathlib, sys
sys.path.insert(0, sys.argv[1]); import test_headless_chrome as t
base = pathlib.Path(sys.argv[2])
with t.fake_browser(base):
    t.render(base, 300)
"""


def fake_browser(base):
    real = subprocess.Popen

    def start(command, **options):
        return real([sys.executable, str(base / "fake.py"), *command[1:]] if command[0] == GHOST else command, **options)
    return mock.patch.object(subprocess, "Popen", start)


def render(base, timeout):
    """spine-preview up to its browser."""
    with mock.patch.object(preview, "find_ffmpeg"):
        return preview.main([str(ROOT / "examples/lantern/lantern-v2.json"), "--output", str(base / "out"), "--browser", GHOST,
                             "--runtime", str(base / "fake.py"), "--timeout", str(timeout)])


def direct_launches(root):
    """Code files, and code blocks in documents, that start a browser themselves."""
    found = []
    for path in root.rglob("*"):
        name = path.relative_to(root).as_posix()
        if path.suffix not in (".py", ".cjs", ".mjs", ".js", ".ts", ".ps1", ".sh", ".cmd", ".yml", ".html", ".md") \
                or name in OWN or re.search(r"(^|/)(\.git|node_modules|vendor|work|outputs|dist|library)/", name):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if path.suffix == ".md":
            text = "\n".join(re.findall(r"^ *```.*?^ *```", text, re.M | re.S))
        if OPENS.search(text):
            found.append(name)
    return found


class HeadlessChrome(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True))).resolve()
        self.temp = self.base / "temp"
        self.temp.mkdir()
        self.enterContext(mock.patch.object(tempfile, "tempdir", str(self.temp)))
        self.server = self.enterContext(socket.create_server(("127.0.0.1", 0)))
        self.server.settimeout(60)
        (self.base / "port").write_text(str(self.server.getsockname()[1]), encoding="ascii")
        (self.base / "fake.py").write_text(FAKE, encoding="utf-8")

    def left(self):
        return [path.name for path in self.temp.rglob("*") if path.name != "t3lab-temp"]

    def running(self):
        """Connections of the browser and its helper, once both are up."""
        lines = []
        for _ in range(2):
            line = self.enterContext(self.server.accept()[0])
            line.settimeout(60)
            self.assertEqual(line.recv(1), b"x")
            lines.append(line)
        return lines

    def assert_ended(self, lines):
        for line in lines:
            with contextlib.suppress(ConnectionError):
                self.assertEqual(line.recv(1), b"")

    def test_new_profile_on_windows_says_the_password_was_checked(self):
        with fake_browser(self.base), headless_chrome.session(browser=GHOST) as chrome:
            self.running()
            state = chrome.profile / "Local State"
            self.assertEqual(state.exists(), os.name == "nt")  # other systems get the empty profile they always had
            if os.name == "nt":
                keys = json.loads(state.read_text(encoding="utf-8"))["password_manager"]
                self.assertIs(keys["os_password_blank"], False)
                self.assertIsInstance(keys["os_password_last_changed"], str)  # Chrome ignores a plain number here
                # Later than Chrome's own clock: an account without a date counts as changed when Chrome looks.
                next_year = (time.time() + 11_644_473_600 + 366 * 86400) * 1e6  # microseconds since 1601
                self.assertTrue(next_year < int(keys["os_password_last_changed"]) < 2 ** 63)

    def test_everything_is_closed_and_deleted_after_an_error(self):
        with self.assertRaises(KeyError), fake_browser(self.base), headless_chrome.session(browser=GHOST):
            lines = self.running()
            raise KeyError
        self.assert_ended(lines)
        self.assertEqual(self.left(), [])

    def test_spine_preview_closes_the_browser_when_time_is_up(self):
        lines, errors = [], io.StringIO()
        event = mock.Mock()
        event.wait.side_effect = lambda seconds: lines.extend(self.running())  # the time is up as soon as both run
        with fake_browser(self.base), contextlib.redirect_stderr(errors), \
                mock.patch.object(preview, "threading", mock.Mock(Thread=threading.Thread, Event=lambda: event)):
            self.assertEqual(render(self.base, 5), 1)
        self.assertIn("no result after 5s", errors.getvalue())
        self.assert_ended(lines)
        self.assertEqual(self.left(), [])

    def test_a_killed_run_leaves_no_process_and_the_next_one_deletes_its_folders(self):
        env = dict(os.environ, **dict.fromkeys(("TEMP", "TMP", "TMPDIR"), str(self.temp)))
        owner = subprocess.Popen([sys.executable, "-c", RUN, str(TOOLS), str(self.base)], env=env)
        try:
            lines = self.running()
        finally:
            owner.kill()  # no `finally` runs in the owner
            owner.wait()
        self.assert_ended(lines)
        self.assertEqual(sorted(path.name[:8] for path in self.temp.iterdir()), ["headless", "spine-pr", "t3lab-te"])
        end = time.monotonic() + 60
        while self.left() and time.monotonic() < end:  # a process that just ended may hold a file for a moment
            with headless_chrome.lab_temp.folder("next-"):
                pass
        self.assertEqual(self.left(), [])

    def test_nothing_else_in_the_repository_starts_a_browser(self):
        self.assertEqual(direct_launches(ROOT), [], "open the browser through lab/tools/headless_chrome.py")

    def test_a_new_direct_launch_is_found(self):
        shot = self.temp / "shot.py"
        for code in ("run([exe, '--headless', url])", "subprocess.Popen([find_browser(), url])", "subprocess.run(\n    [CHROME, url])",
                     "spawn(chromePath, [url])", "Start-Process chrome $url", "require('chrome-launcher').launch()",
                     "spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')", "from selenium import webdriver"):
            with self.subTest(code=code):
                shot.write_text(code, encoding="utf-8")
                self.assertEqual(direct_launches(self.temp), ["shot.py"])
        shot.write_text("with headless_chrome.session(url, browser=browser) as chrome: pass", encoding="utf-8")
        self.assertEqual(direct_launches(self.temp), [])
        (self.temp / "a.md").write_text("Google Chrome\n```sh\nchromium --headless\n```\n", encoding="utf-8")
        self.assertEqual(direct_launches(self.temp), ["a.md"])

    def test_real_browser(self):
        try:
            headless_chrome.find_browser()
        except OSError as error:
            self.skipTest(str(error))
        with headless_chrome.session("--dump-dom", "data:text/html,<body><script>document.body.append(6*7)</script>",
                                     stdout=subprocess.PIPE, encoding="utf-8") as chrome:
            page = chrome.communicate(timeout=180)[0]
        self.assertIn("</script>42</body>", page)
        self.assertEqual(self.left(), [])


if __name__ == "__main__":
    unittest.main()
