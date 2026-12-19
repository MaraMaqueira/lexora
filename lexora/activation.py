"""Single-instance, user-initiated search activation (also works on Wayland).

Only a fixed local signal is accepted, never commands or text. The marker
expires; the running process remains responsible for opening its own window.
"""
import os
import stat
import tempfile
import time
from pathlib import Path

MARKER = '.lexora-search'


def request_search(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.lexora-signal-', dir=directory)
    os.close(fd)
    try:
        os.replace(name, directory / MARKER)
    finally:
        Path(name).unlink(missing_ok=True)


def consume_search(directory, now=None):
    path = Path(directory) / MARKER
    try:
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode):
            return False
        path.unlink()
        age = (time.time() if now is None else now) - st.st_mtime
        # Filesystem and wall-clock timestamps can differ slightly on Windows.
        # Keep a bounded tolerance; reject substantially future-dated markers.
        return -1 <= age <= 15
    except OSError:
        return False
