"""The built React pages (web/dist), and the fingerprint of the sources they were built from.

The built pages are in the repository, so the prototype runs with Python only. When a source in web/ changes, the
pages must be built again (npm run build) and committed with it. The build writes a fingerprint of its sources into
web/dist/source.sha256 (web/vite.config.ts); source_hash() works it out the same way, so a test and the service
can tell when the built pages are older than their sources.
"""

from __future__ import annotations

import re
from hashlib import sha256

from calder_abm.config_loader import from_git, how_back
from calder_abm.paths import PROJECT

WEB = PROJECT / "web"
DIST = WEB / "dist"
INDEX = DIST / "index.html"
ASSETS = DIST / "assets"
FINGERPRINT = DIST / "source.sha256"
# What the build reads, besides the packages in node_modules. web/vite.config.ts lists the same, in the same way.
SOURCES = ("src", "index.html", "package.json", "package-lock.json", "tsconfig.json", "tsconfig.node.json", "vite.config.ts")
def not_built(clone: bool | None = None) -> str:
    """The pages are not in web/dist. In a clone the command; in the folder a teammate unzipped, where they come from."""
    if from_git() if clone is None else clone:
        return ("The pages are missing from the folder web/dist. In the project folder run: git checkout web/dist "
                "(they come with the project; with Node installed, npm install and then npm run build in the folder web also make them)")
    return f"The pages are missing from the folder web/dist. They come with the project: {how_back('the folder web/dist', False)}. Then start again."


def not_whole(clone: bool | None = None) -> str:
    if from_git() if clone is None else clone:
        return ("The built pages name a file that is not in web/dist/assets, so the page would be blank. In the project folder "
                "run: git checkout web/dist (or, with Node installed, npm run build in the folder web)")
    return f"The built pages name a file that is not in web/dist/assets, so the page would be blank. To put the pages back, {how_back('the folder web/dist', False)}. Then start again."


NOT_BUILT = not_built()
OLDER = "The pages were built from older sources. In the folder web, run: npm run build"
NOT_WHOLE = not_whole()


def source_files() -> list[str]:
    """The sources, as paths inside web/ with forward slashes, sorted. Files and folders whose name starts with a
    dot are left out (a computer can add its own, like .DS_Store)."""
    names = []
    for entry in SOURCES:
        path = WEB / entry
        if path.is_dir():
            for item in path.rglob("*"):
                parts = item.relative_to(WEB).parts
                if item.is_file() and not any(part.startswith(".") for part in parts):
                    names.append("/".join(parts))
        elif path.is_file():
            names.append(entry)
    return sorted(names)


def source_hash() -> str:
    """One SHA-256 over every source: its path, then its bytes with Windows line ends read as plain ones."""
    digest = sha256()
    for name in source_files():
        digest.update(name.encode("utf-8") + b"\0" + (WEB / name).read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return digest.hexdigest()


def built_from() -> str:
    """The fingerprint the built pages carry; empty when they carry none."""
    return FINGERPRINT.read_text(encoding="utf-8").strip() if FINGERPRINT.exists() else ""


def missing() -> list[str]:
    """The files that web/dist/index.html names in web/dist/assets and that are not there. It happens when web/dist
    was merged by hand (index.html from one branch, the scripts from another): the browser then shows a blank page."""
    if not INDEX.exists():
        return []
    named = re.findall(r'(?:src|href)="/assets/([^"?#]+)"', INDEX.read_text(encoding="utf-8"))
    return [name for name in named if not (ASSETS / name).is_file()]


def script() -> str:
    """The address of the built page's own script ("/assets/index-….js"; its name carries its content), or "" when
    the pages are not built. The service sends it with every session answer, and a page that runs another script
    (a tab left open from an earlier copy) loads itself again (found December 6, 2026: a tab from three days before
    still drew the old pages against the new service, and looked like a fault in the program)."""
    if not INDEX.exists():
        return ""
    found = re.search(r'<script[^>]*\bsrc="(/assets/[^"?#]+\.js)"', INDEX.read_text(encoding="utf-8"))
    return found.group(1) if found else ""


def themed(theme: str) -> str:
    """The built page with this theme written on its root, in place of the one it was built with (web/index.html:
    data-theme="dark"). A page that carries no theme is sent as it is: the script then follows /api/session."""
    return INDEX.read_text(encoding="utf-8").replace('data-theme="dark"', f'data-theme="{theme}"', 1)


def problem() -> str:
    """Why the built pages should not be served as they are, in words a person can act on; empty when all is well.
    Without the sources (a copy that carries only the built pages) the pages are taken as they are."""
    if not INDEX.exists():
        return NOT_BUILT
    if missing():
        return NOT_WHOLE
    if (WEB / "src").is_dir() and built_from() != source_hash():
        return OLDER
    return ""
