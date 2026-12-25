"""Temporary folders that a later run deletes when this one is killed before it can.

  with lab_temp.folder("spine-preview-") as work: ...

TEMP/t3lab-temp holds an entry for each folder: a file with the folder's name, locked while its owner runs. The
system frees the lock however the owner ends, so a free lock means a dead owner. No process number is compared,
because the system gives them out again. A folder is deleted only when it lies in TEMP, has an entry and holds a
MARK with its own name. Other folders in TEMP are not even listed.
"""
from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import time

MARK = ".t3lab-temp"
HELD = 20  # seconds to go on trying to delete a folder that something still holds
SWEEP = 3  # seconds a run spends on folders of dead ones; the next run does the rest


def register():
    return Path(tempfile.gettempdir()) / "t3lab-temp"


@contextmanager
def folder(prefix):
    path = Path(tempfile.mkdtemp(prefix=prefix)).absolute()
    sweep()
    handle = _enter(path)
    try:
        yield path
    finally:
        error = _remove(path)
        if handle:
            handle.close()
        if error:
            print(f"temporary folder left for the next run to delete: {path} ({error})", file=sys.stderr)
        elif handle:
            _forget(register() / path.name)


def sweep():
    """Delete the folders of dead runs. Whatever fails here waits for a later run and never disturbs this one."""
    end = time.monotonic() + SWEEP
    try:
        entries = [Path(item.path) for item in os.scandir(register())]
    except OSError:
        return
    for entry in entries:
        if time.monotonic() > end:
            return
        try:
            _clear(entry)
        except OSError:
            pass


def _enter(path):
    """Return the locked entry of a new folder. Without one the folder works, but nobody cleans up after a kill."""
    handle = None
    try:
        register().mkdir(exist_ok=True)
        handle = open(register() / path.name, "x+b", buffering=0)
        _lock(handle)
        handle.write(os.fsencode(path.name))  # after the lock: an entry with a name and no lock is a dead one
        (path / MARK).write_bytes(os.fsencode(path.name))
        return handle
    except OSError:
        if handle:
            handle.close()
        return None


def _lock(handle):
    """Take the lock or raise OSError at once."""
    if os.name == "nt":
        import msvcrt
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _clear(entry):
    name = os.fsencode(entry.name)
    with open(entry, "r+b", buffering=0) as handle:
        if handle.read(len(name) + 1) != name:  # Windows refuses even this while the owner lives
            return  # not an entry, or its owner has not locked it yet
        _lock(handle)
        path = register().parent / entry.name
        try:
            marked = not _is_link(os.lstat(path)) and (path / MARK).read_bytes() == name
        except (FileNotFoundError, NotADirectoryError):
            marked = False
        if marked:
            _wipe(path)
    _forget(entry)


def _forget(entry):
    try:
        entry.unlink()
    except OSError:
        pass  # another run is reading it and will drop it


def _remove(path):
    """Delete the folder, or return the error after HELD seconds: the result of the run still counts."""
    end = time.monotonic() + HELD
    while True:
        try:
            return _wipe(path)
        except OSError as error:
            if not os.path.lexists(path):
                return None
            if time.monotonic() > end:
                return error
            time.sleep(0.1)  # a process that is ending, or a virus scanner, may still have a file open


def _is_link(meta):
    return stat.S_ISLNK(meta.st_mode) or getattr(meta, "st_reparse_tag", 0) == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", -1)


def _unlock(delete, path, _):
    """For rmtree: Windows does not delete a read-only file."""
    meta = os.lstat(path)
    if os.name != "nt" or _is_link(meta) or meta.st_mode & stat.S_IWRITE:
        raise
    os.chmod(path, stat.S_IWRITE)
    delete(path)


def _wipe(path):
    """Links and junctions are removed, not followed; the folder itself must not be one. The mark goes last: a
    cleaner that stops halfway leaves a folder that the next one still knows."""
    if _is_link(os.lstat(path)):
        raise OSError("a link has taken the folder's place")
    with os.scandir(path) as items:
        items = [item.path for item in items if item.name != MARK]
    for item in items:
        meta = os.lstat(item)
        if stat.S_ISDIR(meta.st_mode) and not _is_link(meta):
            shutil.rmtree(item, **{"onexc" if sys.version_info >= (3, 12) else "onerror": _unlock})
        else:
            try:
                os.unlink(item)
            except PermissionError:
                _unlock(os.unlink, item, None)
    mark = path / MARK
    name = mark.read_bytes() if mark.exists() else b""
    mark.unlink(missing_ok=True)
    try:
        path.rmdir()
    except OSError:  # a process may still stand in it
        if name:
            mark.write_bytes(name)
        raise
