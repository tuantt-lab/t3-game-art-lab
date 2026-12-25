"""Open Chrome, Edge or Chromium without a window. The only place in this repository that starts a browser.

  sys.path.insert(0, "<repository>/lab/tools")
  import headless_chrome
  with headless_chrome.session("--screenshot=C:/shots/a.png", "--window-size=1280,720", url) as chrome:
      chrome.wait(60)

`chrome` is a subprocess.Popen. The profile is new for each session (chrome.profile); a script that drives the page
passes --remote-debugging-port=0 and reads DevToolsActivePort there. At the end of the block, after an error too,
the browser closes with everything it started and the profile is deleted. If the script is killed, the browser
closes as well and the next run deletes the profile.

Why not start chrome.exe directly: with a new profile, Chrome on Windows tests whether the account has an empty
password by logging on with one. Windows counts that as a wrong password, and enough of them lock the account on a
machine with a lockout threshold.
"""
from __future__ import annotations

from contextlib import contextmanager, suppress
import json
import os
from pathlib import Path
import re
import shutil
import signal
import struct
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_temp  # noqa: E402

STOP = 20  # seconds to wait for the browser to end
BROWSERS = {
    "win32": [f"{{{root}}}/{name}" for root in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")
              for name in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe")],
    "darwin": ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
               "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
               "/Applications/Chromium.app/Contents/MacOS/Chromium"],
}


def find_browser(explicit=None):
    explicit = explicit or os.environ.get("T3LAB_BROWSER")
    if explicit:
        return explicit
    for pattern in BROWSERS.get(sys.platform, ()):
        path = re.sub(r"\{(.+?)\}", lambda m: os.environ.get(m[1], "?"), pattern)
        if Path(path).is_file():
            return path
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge"):
        if shutil.which(name):
            return shutil.which(name)
    raise FileNotFoundError("Chrome, Edge or Chromium not found; set T3LAB_BROWSER to its path")


@contextmanager
def session(*flags, browser=None, **options):
    """Yield a running browser. Other options go to subprocess.Popen, for example stdout."""
    browser = find_browser(browser)
    options = {**dict.fromkeys(("stdin", "stdout", "stderr"), subprocess.DEVNULL), **options}
    with lab_temp.folder("headless-chrome-") as profile:
        if os.name == "nt":
            _prepare(profile)
            scratch = profile / "Temp"  # Chrome leaves files of its own in TEMP when it is stopped
            scratch.mkdir()
            options["env"] = dict(options.get("env") or os.environ, TEMP=str(scratch), TMP=str(scratch))
        command = [str(browser), "--headless=new", f"--user-data-dir={profile}", "--no-first-run", *flags]
        with (_job if os.name == "nt" else _group)(command, options) as process:
            process.profile = profile
            yield process


def _prepare(profile):
    """Give a new profile the answer Chrome would otherwise get by logging on with an empty password.

    Chrome (password_manager_util_win.cc) skips the test when the saved time is not older than the last password
    change. The saved time lies in the far future because Windows reports "changed just now" for an account that has
    no such date. Chrome then saves the real time; only such an account can be tested again, by a tab opened later."""
    state = {"password_manager": {"os_password_blank": False,
                                  "os_password_last_changed": str(2 ** 62)}}  # an int64, kept as a string
    (profile / "Local State").write_text(json.dumps(state), encoding="utf-8")


def _wait(process):
    with suppress(subprocess.TimeoutExpired):  # lab_temp then names what is left; the page's result still counts
        process.wait(STOP)


@contextmanager
def _group(command, options):
    """macOS and Linux: a process group, and a shell that waits on a pipe. The pipe closes however this process ends."""
    process = subprocess.Popen(command, start_new_session=True, **options)
    guard = None
    try:
        guard = subprocess.Popen(["sh", "-c", 'read -r _; kill -s KILL -- "-$1"', "sh", str(process.pid)],
                                 start_new_session=True, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        yield process
    finally:
        with suppress(OSError):  # everything has ended already
            os.killpg(process.pid, signal.SIGKILL)
        _wait(process)
        if guard:
            guard.kill()
            guard.wait()
            guard.stdin.close()


@contextmanager
def _job(command, options):
    """Windows: a job that ends its processes when its last handle closes, and this process holds the only one."""
    import ctypes
    kernel, pointer = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.c_void_p
    kernel.CreateJobObjectW.restype = pointer

    def check(ok):
        if not ok:
            raise ctypes.WinError(ctypes.get_last_error())

    job = kernel.CreateJobObjectW(None, None)
    check(job)
    process = None
    try:
        # JOBOBJECT_EXTENDED_LIMIT_INFORMATION with only JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE set
        limits = struct.pack("@qqIPPIPII6Q4P", 0, 0, 0x2000, *[0] * 16)
        check(kernel.SetInformationJobObject(pointer(job), 9, limits, len(limits)))
        # Suspended until it is in the job, so that no helper can start outside it.
        process = subprocess.Popen(command, creationflags=0x4, **options)
        try:
            handle = pointer(int(process._handle))
            check(kernel.AssignProcessToJobObject(pointer(job), handle))
            if ctypes.WinDLL("ntdll").NtResumeProcess(handle):
                raise OSError("could not resume the browser")
        except BaseException:
            process.kill()
            raise
        yield process
    finally:
        kernel.CloseHandle(pointer(job))
        if process:
            _wait(process)
