"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

What one Dr.Egeria run prints, kept apart from every other run's.

sys.stdout belongs to the whole program, so it can't be swapped for one run while others are going. Instead it is
wrapped once, and each write goes to the buffer of the run that made it: the buffer is a context variable, which
threads and tasks don't share. Text printed outside a run goes where it always did.
"""
import contextvars
import sys
import threading
from contextlib import contextmanager
from io import StringIO

_buffer = contextvars.ContextVar("dr_egeria_run_output", default=None)
_wrap_lock = threading.Lock()


class _PerRun:
    """Writes to the current run's buffer, or to the program's own stream outside a run."""

    def __init__(self, stream):
        self._stream = stream

    def _target(self):
        buffer = _buffer.get()
        return self._stream if buffer is None else buffer

    def write(self, text):
        return self._target().write(text)

    def writelines(self, lines):
        return self._target().writelines(lines)

    def flush(self):
        return self._target().flush()

    def isatty(self):
        return self._target().isatty()

    def __getattr__(self, name):
        return getattr(self._stream, name)


@contextmanager
def own_output():
    """Collect what this run prints: yields a StringIO."""
    with _wrap_lock:
        if not isinstance(sys.stdout, _PerRun):
            sys.stdout = _PerRun(sys.stdout)
    printed = StringIO()
    reset = _buffer.set(printed)
    try:
        yield printed
    finally:
        _buffer.reset(reset)
