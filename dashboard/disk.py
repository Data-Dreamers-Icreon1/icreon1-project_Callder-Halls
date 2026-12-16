"""When the disk says no: the cause, in one sentence a person can act on.

Two things stop a write on a presenter's computer and can be put right by the person: the disk is full, and the
project folder cannot be written (it was started from a memory stick, a disk image or a folder that only reads).
Each used to reach the page as the system's own words ("[Errno 28] No space left on device", "OperationalError:
database or disk is full") or as "Something went wrong". cause() reads which of the two it is, from the error and
the errors behind it; said() is the sentence. Nothing here decides anything about a company.

A build that fails also leaves its half-built database open, and a deleted file that is still open keeps its room
on the disk until Python's garbage collector happens to free it (measured on a 40 MB disk, November 27, 2026: 1.7 MB
of the 3 MB left stayed taken after a failed add, until the collector ran). close_left_open() closes it at once.
"""

from __future__ import annotations

import errno
import sqlite3
from pathlib import Path

FULL = "full"
NO_WRITE = "no_write"
_FULL = {errno.ENOSPC, errno.EDQUOT}
_NO_WRITE = {errno.EACCES, errno.EPERM, errno.EROFS}
# SQLite's own numbers for the same two causes (sqlite.org/rescode.html); the low byte is the primary code.
_SQLITE_READONLY = 8
_SQLITE_FULL = 13

FREE_SPACE = "Free some space (empty the Trash)"
# The starter's own words for the same cause (start.sh), so the window and the page send a person to one place.
COPY_IT = "Copy the whole folder into your Documents folder, then start the copy."


def _behind(exc: BaseException | None):
    """The error and every error behind it (what it was raised from), nearest first."""
    seen: set[int] = set()
    while exc is not None and id(exc) not in seen:
        seen.add(id(exc))
        yield exc
        exc = exc.__cause__ or (None if exc.__suppress_context__ else exc.__context__)


def cause(exc: BaseException | None) -> str:
    """FULL when the disk is full, NO_WRITE when the folder cannot be written, "" for anything else."""
    for item in _behind(exc):
        if isinstance(item, OSError):
            if item.errno in _FULL:
                return FULL
            if item.errno in _NO_WRITE:
                return NO_WRITE
        if isinstance(item, sqlite3.Error):
            code = (getattr(item, "sqlite_errorcode", None) or 0) & 0xFF
            text = str(item).lower()
            if code == _SQLITE_FULL or "disk is full" in text:
                return FULL
            if code == _SQLITE_READONLY or "readonly database" in text:
                return NO_WRITE
    return ""


def folder() -> Path:
    """The folder a person would free or copy: the project folder (or where the list is kept, when that is elsewhere)."""
    from dashboard.open_data import runs_root

    return runs_root().parent


def said(exc: BaseException | None, so: str, then: str) -> str:
    """One sentence for a write that failed for one of the two causes, and what to do; "" for any other error.
    so: what did not happen ("the file could not be added"). then: what to do once there is room ("add it again")."""
    kind = cause(exc)
    if kind == FULL:
        return f"The disk is full, so {so}. {FREE_SPACE}, then {then}."
    if kind == NO_WRITE:
        return f"The folder {folder()} cannot be written, so {so}. {COPY_IT}"
    return ""


def _databases(frame) -> list[sqlite3.Connection]:
    return [value for value in list(frame.f_locals.values()) if isinstance(value, sqlite3.Connection)]


def close_left_open(exc: BaseException | None) -> None:
    """Close every database that the failed call opened and left open (calder_abm.pipeline._build closes its own only
    when it finishes). A database that code still running holds (a page's own connection to the list, in the caller
    or above it) is never touched: only what the failed call itself left behind is closed."""
    import sys

    held: set[int] = set()
    frame = sys._getframe(1)
    while frame is not None:
        held.update(id(conn) for conn in _databases(frame))
        frame = frame.f_back
    for item in _behind(exc):
        trace = item.__traceback__
        while trace is not None:
            for conn in _databases(trace.tb_frame):
                if id(conn) not in held:
                    try:
                        conn.close()
                    except sqlite3.Error:
                        pass
            trace = trace.tb_next
