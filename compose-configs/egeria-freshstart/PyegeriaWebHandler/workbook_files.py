"""What a notebook leaves in its folder when Data Initialization runs it.

The Portal's container runs as root and Jupyter does not, so a file the notebook writes would belong to root, and the same
notebook could not write it again in Jupyter. The notebook runner in bootstrap_batches.py runs the notebook inside
usable_by_jupyter(): anybody may change what it wrote, and pyegeria's own debug_log.log, which importing its commands creates
in the current folder, is kept with the notebook's executed copy instead of in the workbook folder."""
import contextlib
import os
import shutil
import stat
import time
from pathlib import Path

_LOGS = "debug_log.*"       # the log, and the older ones it was rolled over into


@contextlib.contextmanager
def usable_by_jupyter(folder, keep_logs_in):
    folder, keep_logs_in = Path(folder), Path(keep_logs_in)
    started = time.time() - 2                       # some file systems keep whole seconds
    there_before = {log for log in folder.glob(_LOGS) if not _left_by_an_earlier_run(log, folder)}
    umask = os.umask(0)                             # the notebook's kernel, and whatever it starts, inherit this
    try:
        yield
    finally:
        os.umask(umask)
        for log in set(folder.glob(_LOGS)) - there_before:
            with contextlib.suppress(OSError):
                shutil.move(log, keep_logs_in / log.name)
        # A file that was already there, or was made with permissions of its own, keeps them in spite of the umask.
        for parent, folders, files in os.walk(folder):
            for name in folders + files:
                with contextlib.suppress(OSError):
                    _open_up(Path(parent, name), started)


def _left_by_an_earlier_run(log, folder):
    """Ours, in a folder that is not: an earlier Portal left the log here. (Where both are ours, it can't be told apart
    from one written in Jupyter, and stays.)"""
    return log.lstat().st_uid == os.geteuid() != folder.stat().st_uid


def _open_up(path, started):
    found = path.lstat()
    if stat.S_ISLNK(found.st_mode) or found.st_uid != os.geteuid() or found.st_mtime < started:
        return
    path.chmod(stat.S_IMODE(found.st_mode) | (0o777 if stat.S_ISDIR(found.st_mode) else 0o666))
