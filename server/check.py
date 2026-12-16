"""Which copy of the prototype this is, whether its folder changed while it runs, and which copies answer on this
computer.

    python -m server.check                     the copies at 8741 and 8760 to 8779, and the one address to use
    python -m server.check --ports 8885-8886   other ports (for a test)

The check asks each of those ports of this computer for /api/health. A copy of the pages from November 27, 2026 on
says there which copy it is; an older copy has no such address. It prints the copies that answer, the newest, and the
one address to use. It ends with 0 when exactly one copy of the pages answers and it is current, 1 when none answers,
and 2 otherwise (more than one, an older one, or one whose folder was changed while it ran). It stops nothing and
changes nothing: the starter stops the other copies (server/copies.py). Only the standard library is used.

The service uses this file too: for the line every page can show ("This copy: ..."), for /api/health, for the
fingerprint of its folder, and at its start, when python -m server says that another copy answers.
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from hashlib import sha256
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
HOST = "127.0.0.1"
FIRM = "Calder Hollis"
# The ports the starter uses: the earlier dashboard's first one, then the pages' twenty (start.sh).
DASHBOARD_PORT = 8741
PAGE_PORTS = tuple(range(8760, 8780))
PORTS = (DASHBOARD_PORT, *PAGE_PORTS)
# The folders a running copy read its code and settings from. A change to any of them under a running copy makes a
# mix of old and new Python (found November 26, 2026: "Prepare the call" failed with an ImportError).
WATCHED = ("server", "dashboard", "calder_abm", "config")
EVERY = 2.0  # seconds: the folder is looked at again at most this often
WAIT = 2.0  # seconds a port has to answer
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
UPDATED = "This copy was updated while it was running. Close its window and start it again."

try:  # which copy a folder holds: the reader the starters use too (spf3-launch)
    from server.copies import this_copy
except ModuleNotFoundError as missing:
    if missing.name != "server.copies":
        raise

    # STAND-IN until server/copies.py (spf3-launch) is merged. It reads no version: the words, the commit and its
    # date stay empty, so a copy names only its folder and the time it was started.
    def this_copy(folder: Path | str | None = None) -> dict:
        return {"words": "", "commit": "", "committed": "", "folder": os.path.abspath(folder or PROJECT)}


# ----------------------------------------------------------------------------- the words


def plain(text: object, limit: int = 200) -> str:
    """Text another program sent, or a folder's name, safe to show: one line, no control characters, not too long."""
    return re.sub(r"[\x00-\x1f\x7f]+", " ", str(text or "")).strip()[:limit]


def tail(folder: str | Path) -> str:
    """The last two parts of a folder's path, by which a person tells two copies apart: Documents/calder-hollis-abm."""
    parts = [part for part in re.split(r"[\\/]+", str(folder or "")) if part and not part.endswith(":")]
    return plain("/".join(parts[-2:]))


def _local(at: datetime) -> datetime:
    return at.astimezone() if at.tzinfo else at.replace(tzinfo=datetime.now().astimezone().tzinfo)


def started_words(at: datetime, now: datetime | None = None) -> str:
    """When a copy was started: "7:31 PM" today, "November 24 at 9:02 AM" on another day of this year."""
    at, now = _local(at), _local(now or datetime.now())
    clock = f"{at.hour % 12 or 12}:{at:%M} {'AM' if at.hour < 12 else 'PM'}"
    if at.date() == now.date():
        return clock
    day = f"{MONTHS[at.month - 1]} {at.day}" + ("" if at.year == now.year else f", {at.year}")
    return f"{day} at {clock}"


def when(text: object) -> datetime | None:
    try:
        return _local(datetime.fromisoformat(str(text)))
    except (TypeError, ValueError):
        return None


# ----------------------------------------------------------------------------- this copy


def code_stamp(folder: Path, names: Iterable[str] = WATCHED) -> str:
    """A cheap fingerprint of the code and settings a copy runs: each file's path, size and time of change (about a
    hundred files, a millisecond). Names that start with a dot (a computer adds its own, like .DS_Store) and Python's
    own __pycache__ are left out."""
    digest = sha256()
    for name in names:
        for here, folders, files in os.walk(folder / name):
            folders[:] = sorted(item for item in folders if not item.startswith(".") and item != "__pycache__")
            for file in sorted(files):
                if file.startswith(".") or file.endswith((".pyc", ".pyo")):
                    continue
                path = os.path.join(here, file)
                try:
                    info = os.stat(path)
                    seen = f"{info.st_size} {info.st_mtime_ns}"
                except OSError:  # gone between the listing and the look: that is a change too
                    seen = "gone"
                digest.update(f"{os.path.relpath(path, folder)}\0{seen}\n".encode("utf-8", "surrogateescape"))
    return digest.hexdigest()


class ThisCopy:
    """The copy this process is: its folder and version (read once, at its start), when it was started, and whether
    its folder changed since. watch: look at the folder again; python -m server does, a test client only when asked."""

    def __init__(self, folder: Path | str | None = None, watch: bool = False, every: float | None = None) -> None:
        self.folder = Path(folder or PROJECT)
        try:
            facts = dict(this_copy(self.folder))
        except Exception:  # a version that cannot be read never stops the service from starting
            facts = {}
        self.words, self.commit, self.committed = (plain(facts.get(key)) for key in ("words", "commit", "committed"))
        self.started = datetime.now().astimezone()
        self.watch, self.every = watch, EVERY if every is None else every
        self._stamp = code_stamp(self.folder) if watch else ""
        self._looked = time.monotonic()
        self._updated = False

    def updated(self) -> bool:
        """True once the code or settings in its folder changed after the start. It stays true: the Python already
        read is not read again, so only a start again makes it whole."""
        if self.watch and not self._updated and time.monotonic() - self._looked >= self.every:
            self._looked = time.monotonic()
            self._updated = code_stamp(self.folder) != self._stamp
        return self._updated

    def line(self, now: datetime | None = None) -> str:
        """The line a page shows small: "This copy: Documents/calder-hollis-abm · November 27, 2026 (2211d7a) ·
        started 7:31 PM". Without a version, the folder and the time only."""
        parts = [tail(self.folder), self.words, f"started {started_words(self.started, now)}"]
        return "This copy: " + " · ".join(part for part in parts if part)

    def health(self, port: int, listed: str) -> dict:
        """What /api/health says: nothing private, no sign-in. listed: whether the account list is current."""
        return {
            "name": FIRM,
            "words": self.words,
            "commit": self.commit,
            "committed": self.committed,
            "folder": tail(self.folder),
            "port": port,
            "started": self.started.isoformat(timespec="seconds"),
            "list": listed,
            "updated": self.updated(),
        }


# ----------------------------------------------------------------------------- the copies that answer here

# (status, what it answered: JSON when it was JSON, else its text). Status 0: nothing listens there; -1: something
# holds the port and did not answer in time.
Ask = Callable[[int, str], tuple[int, object]]


def ask(port: int, path: str) -> tuple[int, object]:
    """GET a path from a port of this computer, never through a proxy."""
    line = http.client.HTTPConnection(HOST, port, timeout=WAIT)
    try:
        try:
            line.connect()
        except OSError:
            return 0, None
        try:
            line.request("GET", path, headers={"Accept": "application/json"})
            answer = line.getresponse()
            text = answer.read(64_000).decode("utf-8", errors="replace")
        except (OSError, http.client.HTTPException):
            return -1, None
    finally:
        line.close()
    try:
        return answer.status, json.loads(text)
    except ValueError:
        return answer.status, text


def look(port: int, asking: Ask | None = None) -> dict | None:
    """What answers at a port: a copy of the pages that says which it is, an older copy, the earlier dashboard,
    something that does not answer, or another program. None when nothing listens there."""
    asking = asking or ask
    status, said = asking(port, "/api/health")
    if status == 0:
        return None
    found: dict = {"port": port, "address": f"http://{HOST}:{port}"}
    if status == -1:
        return found | {"kind": "silent"}
    if status == 200 and isinstance(said, dict) and said.get("name") == FIRM:
        facts = {key: plain(said.get(key)) for key in ("words", "commit", "committed", "folder", "started", "list")}
        return found | facts | {"kind": "pages", "updated": said.get("updated") is True}
    status, said = asking(port, "/api/session")
    if status == 200 and isinstance(said, dict) and isinstance(said.get("firm"), dict) and said["firm"].get("name") == FIRM:
        return found | {"kind": "older"}
    status, said = asking(port, "/_stcore/health")
    if status == 200 and isinstance(said, str) and said.strip() == "ok":
        return found | {"kind": "dashboard"}
    return found | {"kind": "other"}


def scan(ports: Iterable[int] = PORTS, asking: Ask | None = None) -> list[dict]:
    """Every port asked at once, so a port that does not answer costs its wait once, not once for each port."""
    ports = list(ports)
    with ThreadPoolExecutor(max_workers=max(1, min(len(ports), 24))) as pool:
        found = list(pool.map(lambda port: look(port, asking), ports))
    return [item for item in found if item]


COPIES = {"pages", "older", "silent"}  # what can be a copy of the pages


def _older_than(copy: dict, here: dict) -> bool:
    mine, theirs = when(here.get("committed")), when(copy.get("committed"))
    return bool(mine and theirs and theirs < mine and copy.get("commit") != here.get("commit"))


def current(copy: dict, here: dict) -> bool:
    """A copy of the pages that says which it is, whose folder was not changed while it ran, and that is not older
    than the copy in the folder the check is run from."""
    return copy["kind"] == "pages" and not copy.get("updated") and not _older_than(copy, here)


def newest(copies: list[dict]) -> dict | None:
    """The copy of the pages with the latest version; between copies of one version, the one started last."""
    told = [copy for copy in copies if copy["kind"] == "pages"]
    if not told:
        return None
    oldest = datetime.min.replace(tzinfo=datetime.now().astimezone().tzinfo)
    return max(told, key=lambda copy: (when(copy.get("committed")) or oldest, when(copy.get("started")) or oldest))


def describe(copy: dict, here: dict | None = None, now: datetime | None = None) -> str:
    """One copy, in a sentence after its address."""
    kind = copy["kind"]
    if kind == "older":
        return "an older copy. It does not say which copy it is: it was made before copies said their version."
    if kind == "silent":
        return f"something holds this port and did not answer within {WAIT:g} seconds (a copy that is stopped or busy)."
    if kind == "dashboard":
        return "the earlier dashboard (Streamlit). This check does not look into it."
    if kind == "other":
        return "a program that is not the prototype."
    started = when(copy.get("started"))
    said = [f"the copy of {copy['words']}" if copy.get("words") else "a copy that does not say its version"]
    if copy.get("folder"):
        said.append(f"in {copy['folder']}")
    if started:
        said.append(f"started {started_words(started, now)}")
    text = ", ".join(said) + "."
    if copy.get("updated"):
        text += " Its folder was changed while it ran: close its window and start it again."
    elif here and _older_than(copy, here):
        text += " It is older than the copy in this folder."
    return text


def verdict(found: list[dict], here: dict, ports: Iterable[int] = PORTS, now: datetime | None = None) -> tuple[list[str], int]:
    """What the check prints, and how it ends: 0 one current copy of the pages, 1 none, 2 anything else."""
    copies = [item for item in found if item["kind"] in COPIES]
    lines = [f"This folder: {tail(here.get('folder'))}" + (f", the copy of {plain(here['words'])}." if here.get("words") else ".")]
    if found:
        lines.append("What answers on this computer:")
        lines += [f"  {item['address']}: {describe(item, here, now)}" for item in sorted(found, key=lambda item: item["port"])]
    if not copies:
        lines.append(f"No copy of the prototype answers on this computer (at {_ports_words(ports)}).")
        return lines, 1
    best = newest(copies)
    if len(copies) == 1 and best and current(best, here):
        lines.append(f"Use {best['address']}.")
        return lines, 0
    usable = [copy for copy in copies if current(copy, here)]
    if best and len(copies) > 1:
        version = f" ({best['words']})" if best.get("words") else ""
        lines.append(f"The newest: {best['address']}{version}.")
    if usable:
        chosen = newest(usable)
        lines.append(f"Use only {chosen['address']}, and close the window of every other copy.")
    else:
        lines.append("No copy here is current. Close the window of every copy, then start the prototype once with its starter.")
    return lines, 2


def others(own_port: int, asking: Ask | None = None, ports: Iterable[int] | None = None) -> list[str]:
    """What python -m server says at its start when another copy of the pages answers on another port."""
    ports = PAGE_PORTS if ports is None else ports
    found = [item for item in scan([port for port in ports if port != own_port], asking) if item["kind"] in COPIES]
    return [
        f"Another copy of the prototype answers at {item['address']}: {describe(item)} "
        "The browser may show that one instead of this one: close its window."
        for item in found
    ]


def _ports_words(ports: Iterable[int]) -> str:
    """[8741, 8760, ..., 8779] as "ports 8741 and 8760 to 8779"."""
    runs: list[list[int]] = []
    for port in sorted(set(ports)):
        if runs and port == runs[-1][-1] + 1:
            runs[-1].append(port)
        else:
            runs.append([port])
    said = [str(run[0]) if len(run) == 1 else f"{run[0]} to {run[-1]}" for run in runs]
    joined = said[0] if len(said) == 1 else ", ".join(said[:-1]) + " and " + said[-1]
    return ("port " if len(runs) == 1 and len(runs[0]) == 1 else "ports ") + joined


def read_ports(text: str) -> list[int]:
    """"8741,8760-8779" as the ports it names."""
    ports: list[int] = []
    for part in text.split(","):
        first, _, last = part.strip().partition("-")
        start, end = int(first), int(last or first)
        if not (1 <= start <= end <= 65535):
            raise ValueError(part)
        ports.extend(range(start, end + 1))
    return ports


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m server.check", description="Which copies of the Calder Hollis prototype answer on this computer.")
    parser.add_argument("--ports", default="", help="the ports to ask, for example 8760-8779 (default: 8741 and 8760 to 8779)")
    args = parser.parse_args(argv)
    try:
        ports = read_ports(args.ports) if args.ports else list(PORTS)
    except ValueError:
        parser.error("--ports takes port numbers, for example 8760-8779 or 8741,8760")
    here = this_copy(PROJECT)
    lines, status = verdict(scan(ports), here, ports)
    print("\n".join(lines))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
