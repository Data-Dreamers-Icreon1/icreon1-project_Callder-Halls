"""Which copy of the prototype a folder holds, and which copies are running on this computer.

A person can have two copies on one computer: an older folder and a newer one. If both run, the browser may show
the older one and nobody notices (it happened on November 27, 2026). The starters (start.sh, the files to
double-click, the Windows starter) use this file to say which copy a window is, to stop the other copies, and to take
the first free port, so that exactly one copy runs, the newest. The service can call this_copy() to say the same
words on a page.

    python -m server.copies this                        the two lines a starter's window begins with
    python -m server.copies newer [--port-file F]       say whether a newer copy is running; touch nothing
    python -m server.copies stop [--old] [--ports 8760-8779] [--port-file F]   stop the other copies and say so
    python -m server.copies running [--old] [--ports 8760-8779]  say which copies are running; touch nothing
    python -m server.copies port 8760 8779              the first free port from the first number to the second
    python -m server.copies open-when-ready 8760        open the browser once the pages answer there (Windows)

stop and running end with status 3 when an older copy is still running afterwards. newer and stop end with status 4
when a copy that is newer than this one is running: it is left running, this one should not start, and its port is
written to the file F. Otherwise they end with 0.

Only the standard library is used, so this runs before any package is installed. Git is never run (on a Mac
without the developer tools, running git opens a box that asks to install them): the commit of a git clone is read
from its .git folder by hand. A program that is not a copy of the prototype is never touched. A copy is a program
that listens on one of the prototype's ports, whose command line holds "-m server" (the pages) or
"streamlit run app.py" (the earlier dashboard), and whose folder, when it can be read, is a prototype folder.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import signal
import socket
import struct
import subprocess
import sys
import time
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
VERSION = "VERSION"
HOST = "127.0.0.1"
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
STILL_RUNNING = 3  # the status of stop and running when an older copy is running afterwards
NEWER_RUNNING = 4  # the status of newer and stop when a newer copy is running: it is kept, and this one does not start
# The two things a person can have open, and how a running copy of each is recognised.
KINDS = {
    "pages": {
        "ports": (8760, 8779),
        "command": re.compile(r"(^|\s)-m\s+server(\s|$)"),
        "marks": ("server/__main__.py", "calder_abm"),
        "name": "the prototype",
    },
    "old": {
        "ports": (8741, 8759),
        "command": re.compile(r"streamlit(\.exe)?[\"']?\s+run\s+app\.py"),
        "marks": ("app.py", "calder_abm"),
        "name": "the earlier dashboard",
    },
}
TITLE = b"<title>Calder Hollis</title>"  # web/dist/index.html, in every copy of the pages
WINDOWS = os.name == "nt"


# ----------------------------------------------------------------------------- which copy a folder holds


def words_for(commit: str, when: datetime | None) -> str:
    """The words a window or a page shows for a version: "November 27, 2026 (2211d7a)"."""
    short = commit[:7]
    if when is None:
        return f"commit {short}" if short else ""
    return f"{MONTHS[when.month - 1]} {when.day}, {when.year} ({short})"


def version_text(commit: str, when: datetime) -> str:
    """The file VERSION that the teammate zip carries (share/make_zip.py writes it): the words to show as they are,
    then the whole commit, then its date and time, by which two copies are compared."""
    return f"{words_for(commit, when)}\ncommit {commit}\ncommitted {when.isoformat()}\n"


def _plain(text: str, limit: int = 300) -> str:
    """Text from a file or a folder's name, safe to print in a window: one line, no control characters."""
    return "".join(ch for ch in str(text) if ch.isprintable())[:limit]


def _when(text: str) -> datetime | None:
    try:
        when = datetime.fromisoformat(text.strip())
    except (ValueError, AttributeError):
        return None
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


def _from_version_file(folder: Path) -> dict:
    try:
        lines = (folder / VERSION).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return {}
    words = _plain(lines[0].strip(), 80) if lines else ""
    if not words:
        return {}
    found = {"words": words, "commit": "", "committed": ""}
    for line in lines[1:]:
        key, _, value = line.partition(" ")
        value = value.strip()
        if key == "commit" and re.fullmatch(r"[0-9a-f]{7,64}", value):
            found["commit"] = value
        elif key == "committed" and _when(value):
            found["committed"] = value
    return found


def _git_folders(folder: Path) -> tuple[Path, Path] | None:
    """The .git folder of a clone and the folder its objects and branches are in. They differ for a second working
    folder of the same clone (git worktree), where .git is a file that names the first."""
    dot = folder / ".git"
    if dot.is_file():
        text = dot.read_text(encoding="utf-8", errors="replace").strip()
        if not text.startswith("gitdir:"):
            return None
        own = Path(text[len("gitdir:"):].strip())
        own = own if own.is_absolute() else folder / own
    elif dot.is_dir():
        own = dot
    else:
        return None
    shared = own
    pointer = own / "commondir"
    if pointer.is_file():
        named = Path(pointer.read_text(encoding="utf-8", errors="replace").strip())
        shared = named if named.is_absolute() else own / named
    return own, shared


def _head(own: Path, shared: Path) -> str:
    """The commit that is checked out, as 40 characters; empty when it cannot be read."""
    head = (own / "HEAD").read_text(encoding="utf-8", errors="replace").strip()
    if not head.startswith("ref:"):
        return head if re.fullmatch(r"[0-9a-f]{40}", head) else ""
    ref = head[len("ref:"):].strip()
    if ".." in ref or ref.startswith("/"):
        return ""
    for base in (own, shared):
        if (base / ref).is_file():
            name = (base / ref).read_text(encoding="utf-8", errors="replace").strip()
            return name if re.fullmatch(r"[0-9a-f]{40}", name) else ""
    packed = shared / "packed-refs"
    if packed.is_file():
        for line in packed.read_text(encoding="utf-8", errors="replace").splitlines():
            name, _, its_ref = line.partition(" ")
            if its_ref.strip() == ref and re.fullmatch(r"[0-9a-f]{40}", name):
                return name
    return ""


def _number(data: bytes, at: int) -> tuple[int, int]:
    """A size inside a delta: seven bits a byte, the low bits first. Returns the number and where the next byte is."""
    value = shift = 0
    while True:
        byte = data[at]
        at += 1
        value |= (byte & 0x7F) << shift
        shift += 7
        if not byte & 0x80:
            return value, at


def _apply_delta(base: bytes, delta: bytes) -> bytes:
    """Git stores some objects as the changes from another one: copy these bytes of the other, then add these."""
    _base_size, at = _number(delta, 0)
    size, at = _number(delta, at)
    out = bytearray()
    while at < len(delta):
        code = delta[at]
        at += 1
        if code & 0x80:
            start = length = 0
            for bit in range(4):
                if code & (1 << bit):
                    start |= delta[at] << (8 * bit)
                    at += 1
            for bit in range(3):
                if code & (1 << (4 + bit)):
                    length |= delta[at] << (8 * bit)
                    at += 1
            out += base[start:start + (length or 0x10000)]
        elif code:
            out += delta[at:at + code]
            at += code
        else:
            raise ValueError("a delta instruction that git does not use")
    if len(out) != size:
        raise ValueError("a delta that does not give the size it names")
    return bytes(out)


def _inflate(handle, at: int) -> bytes:
    handle.seek(at)
    unpack = zlib.decompressobj()
    parts = []
    while not unpack.eof:
        chunk = handle.read(8192)
        if not chunk:
            break
        parts.append(unpack.decompress(chunk))
    return b"".join(parts)


def _place_in_pack(index: Path, name: bytes) -> int | None:
    """Where an object starts in a pack, read from the pack's index (version 2, the one git has written since 2008)."""
    with index.open("rb") as handle:
        start = handle.read(8)
        if start[:4] != b"\xfftOc" or struct.unpack(">I", start[4:])[0] != 2:
            return None
        counts = struct.unpack(">256I", handle.read(1024))
        total = counts[255]
        low = counts[name[0] - 1] if name[0] else 0
        high = counts[name[0]]
        names_at = 8 + 1024
        while low < high:
            middle = (low + high) // 2
            handle.seek(names_at + 20 * middle)
            its = handle.read(20)
            if its == name:
                places_at = names_at + 24 * total
                handle.seek(places_at + 4 * middle)
                place = struct.unpack(">I", handle.read(4))[0]
                if place & 0x80000000:  # a pack over 2 GB keeps its far places in a second table
                    handle.seek(places_at + 4 * total + 8 * (place & 0x7FFFFFFF))
                    place = struct.unpack(">Q", handle.read(8))[0]
                return place
            if its < name:
                low = middle + 1
            else:
                high = middle
    return None


def _from_pack(objects: list[Path], pack: Path, at: int, depth: int = 0) -> tuple[int, bytes]:
    """One object of a pack: its kind (1 is a commit) and its bytes."""
    if depth > 60:
        raise ValueError("a chain of deltas with no end")
    with pack.open("rb") as handle:
        handle.seek(at)
        start = handle.read(64)
        byte = start[0]
        kind = (byte >> 4) & 7
        used = 1
        while byte & 0x80:
            byte = start[used]
            used += 1
        if kind in (1, 2, 3, 4):
            return kind, _inflate(handle, at + used)
        if kind == 6:  # the changes from an object earlier in this pack, named by how far back it starts
            byte = start[used]
            used += 1
            back = byte & 0x7F
            while byte & 0x80:
                byte = start[used]
                used += 1
                back = ((back + 1) << 7) | (byte & 0x7F)
            delta = _inflate(handle, at + used)
            base_kind, base = _from_pack(objects, pack, at - back, depth + 1)
            return base_kind, _apply_delta(base, delta)
        if kind == 7:  # the changes from an object named by its 20 bytes
            base_name = start[used:used + 20]
            delta = _inflate(handle, at + used + 20)
            found = _object(objects, base_name, depth + 1)
            if found is None:
                raise ValueError("the object a delta starts from is not here")
            return found[0], _apply_delta(found[1], delta)
    raise ValueError("an object of a kind git does not use")


def _object(objects: list[Path], name: bytes, depth: int = 0) -> tuple[int, bytes] | None:
    """One object of a clone, by its 20 bytes: a file of its own, or a part of a pack."""
    text = name.hex()
    kinds = {b"commit": 1, b"tree": 2, b"blob": 3, b"tag": 4}
    for folder in objects:
        loose = folder / text[:2] / text[2:]
        if loose.is_file():
            raw = zlib.decompress(loose.read_bytes())
            header, _, body = raw.partition(b"\0")
            return kinds.get(header.split(b" ")[0], 0), body
    for folder in objects:
        for index in sorted((folder / "pack").glob("*.idx")):
            at = _place_in_pack(index, name)
            if at is not None:
                return _from_pack(objects, index.with_suffix(".pack"), at, depth)
    return None


def _commit_time(shared: Path, commit: str) -> datetime | None:
    """When a commit was made, read from the commit itself, in the time zone it was made in. None when it cannot be
    read here; the copy is then named by its commit alone."""
    objects = [shared / "objects"]
    more = shared / "objects" / "info" / "alternates"
    try:
        if more.is_file():
            for line in more.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.strip():
                    extra = Path(line.strip())
                    objects.append(extra if extra.is_absolute() else shared / "objects" / extra)
        found = _object(objects, bytes.fromhex(commit))
        if not found or found[0] != 1:
            return None
        for line in found[1].split(b"\n"):
            if not line:
                break
            if line.startswith(b"committer "):
                seconds, zone = line.rsplit(b" ", 2)[1:]
                sign = -1 if zone[:1] == b"-" else 1
                offset = timedelta(hours=int(zone[1:3]), minutes=int(zone[3:5])) * sign
                return datetime.fromtimestamp(int(seconds), timezone(offset))
    except (OSError, ValueError, IndexError, struct.error, zlib.error):
        return None
    return None


def _from_git(folder: Path) -> dict:
    try:
        folders = _git_folders(folder)
        if not folders:
            return {}
        own, shared = folders
        commit = _head(own, shared)
    except OSError:
        return {}
    if not commit:
        return {}
    when = _commit_time(shared, commit)
    return {"words": words_for(commit, when), "commit": commit, "committed": when.isoformat() if when else ""}


def this_copy(folder: Path | str | None = None) -> dict:
    """Which copy a folder holds: {"words", "commit", "committed", "folder"}. The words are the zip's own line
    (the file VERSION), or the commit of a git clone with its date; empty when the folder carries neither."""
    folder = Path(folder) if folder else PROJECT
    found = _from_version_file(folder) or _from_git(folder) or {"words": "", "commit": "", "committed": ""}
    found["folder"] = _plain(os.path.abspath(folder))
    return found


def said_this(copy: dict) -> list[str]:
    """The two lines a starter's window begins with."""
    if copy["words"]:
        first = f"Calder Hollis prototype, the copy of {copy['words']}."
    else:
        first = "Calder Hollis prototype. (This folder carries no version: it has no VERSION file and is not a git clone.)"
    return [first, f"Its folder: {copy['folder']}"]


def compare(mine: dict, other: dict) -> str:
    """How another copy stands to this one: "same", "older", "newer", or "" when that cannot be told."""
    if mine.get("commit") and mine.get("commit") == other.get("commit"):
        return "same"
    a, b = _when(mine.get("committed") or ""), _when(other.get("committed") or "")
    if a is None or b is None or a == b:
        return ""
    return "older" if b < a else "newer"


# ----------------------------------------------------------------------------- which copies are running


def _run(args: list[str], timeout: float = 15.0) -> str | None:
    """What a system command prints; None when the command is not on this computer or did not end."""
    try:
        done = subprocess.run(args, capture_output=True, timeout=timeout, check=False, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.decode("utf-8", errors="replace")


def read_lsof(text: str, first: int, last: int) -> list[tuple[int, int]]:
    """(process, port) for each listener in the output of lsof -F pn."""
    found, pid = [], None
    for line in text.splitlines():
        if line.startswith("p") and line[1:].isdigit():
            pid = int(line[1:])
        elif line.startswith("n") and pid is not None:
            port = line.rsplit(":", 1)[-1]
            if port.isdigit() and first <= int(port) <= last and (pid, int(port)) not in found:
                found.append((pid, int(port)))
    return found


def read_netstat(text: str, first: int, last: int) -> list[tuple[int, int]]:
    """(process, port) for each listener in the output of the Windows command netstat -ano -p TCP. A listener is a
    row whose far end is port 0; the word for "listening" is not read, because Windows writes it in its own language."""
    found = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 4 or parts[0].upper() != "TCP" or not parts[-1].isdigit():
            continue
        port, far = parts[1].rsplit(":", 1)[-1], parts[2].rsplit(":", 1)[-1]
        if port.isdigit() and far == "0" and first <= int(port) <= last and (int(parts[-1]), int(port)) not in found:
            found.append((int(parts[-1]), int(port)))
    return found


def listeners(first: int, last: int) -> list[tuple[int, int]] | None:
    """(process, port) for each program that listens on a port from first to last. None when this computer has no
    command that tells (then nothing is stopped, and the starter says so)."""
    if WINDOWS:
        text = _run(["netstat", "-ano", "-p", "TCP"])
        return None if text is None else read_netstat(text, first, last)
    for lsof in ("lsof", "/usr/sbin/lsof", "/usr/bin/lsof"):
        text = _run([lsof, "-nP", f"-iTCP:{first}-{last}", "-sTCP:LISTEN", "-Fpn"])
        if text is not None:
            return read_lsof(text, first, last)
    return None


def command_line(pid: int) -> str:
    """The command a program was started with; empty when it cannot be read."""
    if WINDOWS:
        ask = f"(Get-CimInstance Win32_Process -Filter 'ProcessId = {int(pid)}').CommandLine"
        text = _run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ask], timeout=30.0)
        if not (text or "").strip():
            text = _run(["wmic", "process", "where", f"ProcessId={int(pid)}", "get", "CommandLine", "/value"])
        return (text or "").replace("CommandLine=", "").strip()
    # -ww: the whole line. Without it a Mac cuts the line at the window's width, and "-m server" can be cut off.
    return (_run(["ps", "-ww", "-o", "command=", "-p", str(int(pid))]) or "").strip()


def folder_of(pid: int) -> str:
    """The folder a program runs in; empty when it cannot be told (always on Windows)."""
    if WINDOWS:
        return ""
    try:
        return os.readlink(f"/proc/{int(pid)}/cwd")
    except OSError:
        pass
    for lsof in ("lsof", "/usr/sbin/lsof", "/usr/bin/lsof"):
        text = _run([lsof, "-a", "-p", str(int(pid)), "-d", "cwd", "-Fn"])
        if text is not None:
            return next((line[1:] for line in text.splitlines() if line.startswith("n/")), "")
    return ""


def _is_prototype(folder: str, marks: tuple[str, ...]) -> bool | None:
    """Whether a folder is a prototype folder. None when the folder cannot be read (a Mac may not let this window
    look into it); the command line then decides alone."""
    try:
        path = Path(folder)
        if not os.access(path, os.R_OK | os.X_OK):
            return None
        return all((path / mark).exists() for mark in marks)
    except OSError:
        return None


def is_open(port: int) -> bool:
    """Whether something accepts a connection on this port of this computer."""
    with socket.socket() as knock:
        knock.settimeout(0.5)
        try:
            return knock.connect_ex((HOST, port)) == 0
        except OSError:
            return False


def _get(port: int, path: str, limit: int = 20000) -> bytes:
    """What this computer answers at a port (never through a proxy); empty when nothing useful comes back."""
    try:
        line = http.client.HTTPConnection(HOST, port, timeout=2.0)
        try:
            line.request("GET", path, headers={"Accept": "*/*"})
            answer = line.getresponse()
            return answer.read(limit) if answer.status == 200 else b""
        finally:
            line.close()
    except (OSError, http.client.HTTPException):
        return b""


def health(port: int) -> dict:
    """What a newer copy says about itself at /api/health: its version words, and the end of its folder's path.
    An older copy has no such address, and the answer is then empty."""
    try:
        said = json.loads(_get(port, "/api/health").decode("utf-8"))
    except (ValueError, UnicodeError):
        return {}
    if not isinstance(said, dict):
        return {}
    found = {}
    for ours, theirs in (("words", ("words", "copy", "version")), ("folder", ("folder",)), ("committed", ("committed",)), ("commit", ("commit",))):
        value = next((said[name] for name in theirs if isinstance(said.get(name), str) and said[name].strip()), "")
        if value:
            found[ours] = _plain(value.strip(), 200)
    return found


def shows_the_pages(port: int) -> bool:
    return TITLE in _get(port, "/")


def running(kind: str = "pages", ports: tuple[int, int] | None = None) -> tuple[list[dict], bool]:
    """The copies of the prototype that are running on this computer, and whether this computer could be asked
    (False: no command here tells which program listens where). Each copy: process (None when the program cannot
    be seen), port, folder, words, commit, committed."""
    rule = KINDS[kind]
    first, last = ports or rule["ports"]
    seen = listeners(first, last)
    copies, taken = [], set()
    for pid, port in seen or []:
        taken.add(port)
        if pid == os.getpid() or not rule["command"].search(command_line(pid)):
            continue
        folder = folder_of(pid)
        if folder and _is_prototype(folder, rule["marks"]) is False:
            continue  # a program of the same name in a folder that is not the prototype: not ours to touch
        copy = this_copy(folder) if folder else {"words": "", "commit": "", "committed": "", "folder": ""}
        if kind == "pages" and not copy["words"]:
            said = health(port)
            copy.update({key: value for key, value in said.items() if key != "folder"})
            if not copy["folder"] and said.get("folder"):
                copy["folder"] = said["folder"]
        copy.update(process=pid, port=port)
        copies.append(copy)
    if kind == "pages":
        # A copy this window cannot see: another user's, or a computer with no command that names the listeners.
        for port in range(first, last + 1):
            if port not in taken and is_open(port) and shows_the_pages(port):
                copy = {"words": "", "commit": "", "committed": "", "folder": ""}
                copy.update(health(port))
                copy.update(process=None, port=port)
                copies.append(copy)
    return sorted(copies, key=lambda copy: copy["port"]), seen is not None


def _gone(pid: int) -> bool:
    if WINDOWS:  # os.kill would end the program there; the port tells instead
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except OSError:
        return False
    return False


def stop(copy: dict, wait: float = 8.0) -> bool:
    """Ask one copy to stop, and wait until it no longer listens. A copy that does not stop when asked is ended
    without asking (it may be hung, or paused). True when it no longer listens."""
    pid, port = copy.get("process"), copy["port"]
    if pid is None:
        return False

    def closed(seconds: float) -> bool:
        until = time.monotonic() + seconds
        while True:
            if _gone(pid) or not is_open(port):
                return True
            if time.monotonic() >= until:
                return False
            time.sleep(0.2)

    if WINDOWS:
        _run(["taskkill", "/PID", str(int(pid)), "/F"])
        return closed(wait)
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        return True
    except OSError:
        return False
    if not closed(wait):
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            return True
        except OSError:
            return False
        if not closed(3.0):
            return False
    # It no longer listens. Give it a moment to end, so that the next line in the window is true of the program too.
    until = time.monotonic() + 2.0
    while not _gone(pid) and time.monotonic() < until:
        time.sleep(0.1)
    return True


# ----------------------------------------------------------------------------- what the window says


def address(port: int) -> str:
    return f"http://{HOST}:{port}"


def _same_folder(mine: dict, copy: dict) -> bool:
    try:
        return bool(copy["folder"]) and os.path.samefile(mine["folder"], copy["folder"])
    except OSError:
        return False


def said_found(copy: dict, kind: str = "pages") -> list[str]:
    """The lines that name a running copy, the way the first two lines of the window name this one."""
    what = "Another copy" if kind == "pages" else "Another copy of the earlier dashboard"
    first = f"{what} is running at {address(copy['port'])}"
    lines = [first + (f": the copy of {copy['words']}." if copy["words"] else ".")]
    if copy["folder"]:
        lines.append(f"Its folder: {copy['folder']}")
    return lines


def said_how(mine: dict, copy: dict) -> str:
    """How a running copy stands to this one, in one sentence."""
    how = compare(mine, copy)
    if how:
        return {"older": "It is older than this one.", "newer": "It is NEWER than this one.", "same": "It is the same version as this one, in another folder."}[how]
    if not copy["folder"]:  # its folder cannot be read here (always on Windows)
        return "This window cannot tell which version it is."
    return "Its version is not on file: it was made before copies said their version."


def said_newer(mine: dict, copy: dict, kind: str = "pages") -> list[str]:
    """A newer copy is running: it is left running and this older one does not start."""
    return [
        *said_found(copy, kind),
        "It is NEWER than this one. It is left running, and this older copy is not started, so that only the newest runs.",
        f"Use the newer one: {address(copy['port'])} . (To use this older copy instead, close the newer one's window,"
        " then double-click this starter again.)",
    ]


def said_left(mine: dict, copy: dict, kind: str = "pages", touched: bool = True) -> list[str]:
    """The lines for an older copy that is still running: one this window could not stop, or (touched=False) one that
    was only looked at."""
    at = address(copy["port"])
    if not touched and _same_folder(mine, copy):  # this window's own folder: not "another copy ... in another folder"
        return [f"This copy is still running at {at}, as it was started.", "It was not touched."]
    lines = said_found(copy, kind)
    unseen = copy.get("process") is None and not copy["committed"]
    unknown = not copy["committed"] and not copy["folder"]  # nothing about it can be read here
    if not touched:
        how = "This window cannot see which copy it is (it may belong to another user of this computer)." if unseen else said_how(mine, copy)
        return [*lines, how, "It was not touched."]
    if copy.get("process") is None:
        lines.append("This window cannot see which program it is (it may belong to another user of this computer), so it was left running.")
    else:
        lines.append(f"It could not be stopped from this window, so it is still running at {at}.")
    how = compare(mine, copy)
    if how == "same":
        lines.append("It is the same version as this one, in another folder. Use the address this window names below.")
    elif how == "older" or (mine.get("committed") and not unknown):  # a copy with no version was made before copies had one
        lines.append(f"It is the OLDER copy: do not use {at} . Use the address this window names below.")
    else:
        lines.append(f"Do not use {at} : use the address this window names below.")
    if copy.get("process") is not None:
        lines.append("To stop it yourself: close the window it was started from, or restart the computer.")
    return lines


def _newest(copies: list[dict], mine: dict) -> dict | None:
    newer = [copy for copy in copies if compare(mine, copy) == "newer"]
    return max(newer, key=lambda copy: _when(copy["committed"])) if newer else None


def _write_port(port_file: str | None, port: int) -> None:
    if port_file:
        try:
            Path(port_file).write_text(f"{port}\n", encoding="utf-8")
        except OSError:
            pass


def say_newer(kind: str = "pages", ports: tuple[int, int] | None = None, folder: Path | str | None = None, say=print, port_file: str | None = None) -> int:
    """Say whether a copy newer than this one is running, and touch nothing. NEWER_RUNNING when one is."""
    mine = this_copy(folder or Path.cwd())
    copies, _could_ask = running(kind, ports)
    newest = _newest(copies, mine)
    if newest is None:
        return 0
    say("")
    for line in said_newer(mine, newest, kind):
        say(line)
    _write_port(port_file, newest["port"])
    return NEWER_RUNNING


def stop_others(kind: str = "pages", ports: tuple[int, int] | None = None, folder: Path | str | None = None, say=print, port_file: str | None = None) -> int:
    """Stop every other copy that is running, saying each line through say, so that this one can start and be the
    only one. A copy that is newer than this one is never stopped: then nothing is touched, and the status is
    NEWER_RUNNING. STILL_RUNNING when an older copy could not be stopped; 0 when none is left."""
    mine = this_copy(folder or Path.cwd())
    copies, could_ask = running(kind, ports)
    newest = _newest(copies, mine)
    if newest is not None:
        say("")
        for line in said_newer(mine, newest, kind):
            say(line)
        _write_port(port_file, newest["port"])
        return NEWER_RUNNING
    if copies or not could_ask:
        say("")  # each block of the window starts with an empty line
    if not could_ask:
        say("This computer has no command that names the programs listening on a port (lsof), so another copy cannot be stopped from here.")
    left = stopped = 0
    for copy in copies:
        if copy.get("process") is None:
            for line in said_left(mine, copy, kind):
                say(line)
            left += 1
            continue
        if _same_folder(mine, copy):
            say(f"This copy was already running at {address(copy['port'])}. Stopping it, to start it again.")
        else:
            for line in said_found(copy, kind):
                say(line)
            say(f"{said_how(mine, copy)} Stopping it, so that only one copy runs.")
        if stop(copy):
            say("It is stopped." if _same_folder(mine, copy) else "It is stopped. Nothing in its folder was changed.")
            stopped += 1
        else:
            for line in said_left(mine, copy, kind)[len(said_found(copy, kind)):]:
                say(line)
            left += 1
    if stopped and kind == "pages":
        say("If a browser tab still shows the copy that was stopped, close that tab.")
    return STILL_RUNNING if left else 0


def say_running(kind: str = "pages", ports: tuple[int, int] | None = None, folder: Path | str | None = None, say=print) -> int:
    """Say which copies are running and touch nothing. STILL_RUNNING when one is."""
    mine = this_copy(folder or Path.cwd())
    copies, _could_ask = running(kind, ports)
    if copies:
        say("")
    for copy in copies:
        for line in said_left(mine, copy, kind, touched=False):
            say(line)
    return STILL_RUNNING if copies else 0


# ----------------------------------------------------------------------------- the first free port


def first_free(first: int, last: int) -> int | None:
    """The first port from first to last where nothing answers and that can be bound; SO_REUSEADDR, as the pages'
    own server uses, so a copy stopped a moment ago does not hold its port for a minute."""
    for port in range(first, last + 1):
        with socket.socket() as knock:
            knock.settimeout(0.3)
            if knock.connect_ex((HOST, port)) == 0:
                continue
        with socket.socket() as probe:
            if not WINDOWS:  # on Windows this option would let two programs share a port
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind((HOST, port))
            except OSError:
                continue
        return port
    return None


# ----------------------------------------------------------------------------- the browser


def open_browser(port: int) -> None:
    """Open the pages in the person's browser: on Windows and on a Mac. Elsewhere the window names the address."""
    url = address(port) + "/"
    if WINDOWS:
        os.startfile(url)  # noqa: S606 (the address of this computer, made here)
    elif sys.platform == "darwin":
        _run(["open", url])


def open_when_ready(port: int, seconds: float = 90.0, opener=open_browser) -> bool:
    """Wait until the pages answer at the port, then open the browser once. False when they never answered."""
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if is_open(port) and _get(port, "/", limit=1) != b"":
            opener(port)
            return True
        time.sleep(0.5)
    return False


# ----------------------------------------------------------------------------- the command


def _ports(text: str | None, kind: str) -> tuple[int, int]:
    if not text:
        return KINDS[kind]["ports"]
    first, _, last = text.partition("-")
    return int(first), int(last or first)


def _option(args: list[str], name: str) -> str | None:
    return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else None


def _say(line: str) -> None:
    print(line, flush=True)  # each line at once, so the window shows "Stopping it" before the wait


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    what = args.pop(0) if args else ""
    kind = "old" if "--old" in args else "pages"
    ports, port_file = _option(args, "--ports"), _option(args, "--port-file")
    try:
        if what == "this":
            for line in said_this(this_copy(Path.cwd())):
                _say(line)
            return 0
        if what == "newer":
            return say_newer(kind, _ports(ports, kind), say=_say, port_file=port_file)
        if what == "stop":
            return stop_others(kind, _ports(ports, kind), say=_say, port_file=port_file)
        if what == "running":
            return say_running(kind, _ports(ports, kind), say=_say)
        if what == "open-when-ready" and args:
            return 0 if open_when_ready(int(args[0])) else 1
        if what == "port" and len(args) >= 2:
            port = first_free(int(args[0]), int(args[1]))
            if port is not None:
                print(port)
            return 0
    except ValueError:
        pass
    print(__doc__.split("\n\n")[2] if what else __doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
