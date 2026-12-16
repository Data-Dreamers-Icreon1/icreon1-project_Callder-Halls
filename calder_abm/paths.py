"""Project paths. Tests point CALDER_DATA_DIR at a temporary folder.

A folder of a person's own data (dashboard/folders.py; December 6, 2026) is a second place the data can live: while a
request of the service works in one, FOLDER names it, and everything that is kept "beside the data" (the list, the
added files, the notes, the record, the saved AI answers) is read and written there and nowhere else. With no folder
chosen everything is where it always was."""

from __future__ import annotations

import os
from contextvars import ContextVar
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
CONFIG = PROJECT / "config"
SCHEMA = PROJECT / "sql" / "schema.sql"

# The folder of a person's own data this request works in, or None: the demonstration and what was added to it.
FOLDER: ContextVar[Path | None] = ContextVar("calder_folder", default=None)


def home_root() -> Path:
    """Where the demonstration's data lives, whatever folder a request works in."""
    override = os.environ.get("CALDER_DATA_DIR")
    if override:
        return Path(override)
    return PROJECT / "data"


def data_root() -> Path:
    folder = FOLDER.get()
    if folder is not None:
        return folder
    return home_root()


def elsewhere() -> bool:
    """Whether what is kept beside the data is kept in the data's own folder and not in the project: in a folder of a
    person's own data, and when CALDER_DATA_DIR points elsewhere (the tests)."""
    return FOLDER.get() is not None or bool(os.environ.get("CALDER_DATA_DIR"))


def partner_html_path() -> Path:
    folder = FOLDER.get()
    if folder is not None:
        return folder / "Partner-View.html"
    override = os.environ.get("CALDER_PARTNER_OUT")
    if override:
        return Path(override)
    # in data/, beside the database, and not at the top of the project: a page there, of an older run, was taken for
    # the prototype (December 13, 2026: "so many html files which open old files")
    return PROJECT / "data" / "Calder-Hollis-Partner-View.html"


def failure_doc_path() -> Path:
    if elsewhere():
        return data_root() / "failure-modes.md"
    return PROJECT / "docs" / "failure-modes.md"
