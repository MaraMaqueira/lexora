"""Per-library process lock; the OS releases it even after a crash."""
import os
from pathlib import Path


class AlreadyRunning(RuntimeError):
    pass


class InstanceLock:
    def __init__(self, directory):
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        self.file = (directory / '.lexora.lock').open('a+b')
        try:
            self.file.seek(0, os.SEEK_END)
            if not self.file.tell():
                self.file.write(b'\0')
                self.file.flush()
            self.file.seek(0)
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self.file.close()
            raise AlreadyRunning('Lexora is already running with this library.') from exc

    def close(self):
        # Closing releases the OS lock. Never unlink: another process could lock a new inode.
        self.file.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
