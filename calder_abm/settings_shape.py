"""The shape of every settings file as it came with the tool, so a key the tool does not read and a value of the
wrong kind are said before a start (found by the launch tester on November 28, 2026: "days_kep: 3" and
"follow_added_files: maybe" in config/today.yaml both passed the check with "Settings: all read.").

The shape is the file calder_abm/settings_shape.json, written from the settings files themselves:

    python -m calder_abm.check_settings --write-shape     (after adding a key to a settings file on purpose)

For each block it holds the keys and, for each value, its kind: true or false, a number, a list, a block. Text is not
held to anything: any words may be changed. Two things are said, one sentence each (calder_abm/check_settings.py):

- a value that is no longer of its kind ("maybe" where true or false stood, words where a number stood);
- a key that is not in a block whose keys the tool reads by name. A block is such a block ("closed") when every key
  in it is written, in quotes, somewhere in the tool's Python code; that is looked up when the shape is written, never
  at a start. A block that is a table of a person's own entries (the headings of an export, the companies' names)
  has keys the code never names, so it stays open and anything may be added to it. At the top of a file such a key
  stops the start; deeper in it is only a note, because the look-up can take a table for a closed block.
"""

from __future__ import annotations

import difflib
import json
import re
from pathlib import Path

from calder_abm.config_loader import put_back, under
from calder_abm.paths import PROJECT

FILE = Path(__file__).with_name("settings_shape.json")
CODE = ("calder_abm", "dashboard", "server")  # where the tool reads its settings
KINDS = {"bool": "true or false", "number": "a number", "list": "a list", "block": "a block of keys and values"}


def kind_of(value) -> str:
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, dict):
        return "block"
    if isinstance(value, list):
        return "list"
    return "text" if isinstance(value, str) else "none"


def _named_in_code() -> set[str]:
    """Every word written in quotes in the tool's Python code."""
    found: set[str] = set()
    for folder in CODE:
        for path in sorted((PROJECT / folder).rglob("*.py")):
            if path.name != Path(__file__).name:
                found.update(re.findall(r"""["']([A-Za-z_][A-Za-z0-9_]*)["']""", path.read_text(encoding="utf-8")))
    return found


def shape_of(node, named: set[str]):
    """A block: {"keys": {key: shape}, "closed": bool}. A list: {"items": the shape its items share, or None}.
    Anything else: its kind."""
    if isinstance(node, dict):
        keys = {str(key): shape_of(value, named) for key, value in node.items()}
        return {"keys": keys, "closed": bool(keys) and all(isinstance(key, str) and key in named for key in node)}
    if isinstance(node, list):
        return {"items": _shared([shape_of(item, named) for item in node])}
    return kind_of(node)


def _shared(shapes: list):
    """What the items of one list have in common: one kind, or one block that holds every item's keys (a key whose
    kind differs from item to item is held to nothing). None when the items are not alike."""
    if not shapes:
        return None
    if all(isinstance(shape, str) for shape in shapes):
        return shapes[0] if len(set(shapes)) == 1 else None
    if not all(isinstance(shape, dict) and "keys" in shape for shape in shapes):
        return None
    keys: dict = {}
    for shape in shapes:
        for key, inner in shape["keys"].items():
            keys.setdefault(key, []).append(inner)
    merged = {}
    for key, inners in keys.items():
        if all(isinstance(inner, str) for inner in inners):
            merged[key] = inners[0] if len(set(inners)) == 1 else "none"
        elif all(isinstance(inner, dict) and "keys" in inner for inner in inners):
            merged[key] = _shared(inners)
        elif all(isinstance(inner, dict) and "items" in inner for inner in inners):
            parts = [inner["items"] for inner in inners if inner["items"] is not None]
            merged[key] = {"items": _shared(parts) if len(parts) == len(inners) else None}
        else:
            merged[key] = "none"
    return {"keys": merged, "closed": all(shape["closed"] for shape in shapes)}


def current() -> dict:
    """The shape of the settings files as they are now on disk."""
    from calder_abm.config_loader import load_all

    named = _named_in_code()
    cfg = load_all()
    return {name: shape_of(cfg[name], named) for name in sorted(cfg) if getattr(cfg[name], "file", "") == name}


def write() -> Path:
    FILE.write_text(json.dumps(current(), indent=1, sort_keys=True, ensure_ascii=True) + "\n", encoding="utf-8")
    return FILE


def kept() -> dict:
    return json.loads(FILE.read_text(encoding="utf-8"))


def _kind_said(shape) -> str | None:
    if isinstance(shape, str):
        return shape if shape in KINDS else None
    return "block" if "keys" in shape else "list"


def _wrong_kind(name: str, at: tuple, value, wanted: str) -> str:
    found = {"block": "a block of keys and values", "list": "a list"}.get(kind_of(value)) or repr(value)
    return f"The settings file config/{name}.yaml has {found} under {under(at)}, which is not {KINDS[wanted]}. {put_back(name)}"


def _unknown(name: str, at: tuple, key, known: list[str]) -> str:
    """A key at the top of a file stops the start (the tool reads those by name, so the setting meant is not the one
    in force). Deeper in, it is a note and the start goes on: a block there may be a table a person adds to."""
    near = difflib.get_close_matches(str(key), known, 1, 0.6)
    if not at:
        nearest = f" The nearest key it reads is {near[0]!r}." if near else ""
        return f"The settings file config/{name}.yaml has the key {str(key)!r}, which the tool does not read.{nearest} {put_back(name)}"
    meant = f" If {near[0]!r} was meant, correct it." if near else ""
    return f"The settings file config/{name}.yaml has the key {str(key)!r} under {under(at)}, which the tool does not read.{meant} The start goes on."


def compare(name: str, node, shape, at: tuple = ()) -> tuple[list[str], list[str]]:
    """(stops, notes): one sentence for each value that is not of its kind and each key the tool does not read, in
    the file's order. A value left empty is not held to a kind: where the tool needs it, it says so itself."""
    from calder_abm.config_loader import item_name

    stops: list[str] = []
    notes: list[str] = []
    wanted = None if shape is None else _kind_said(shape)
    if wanted is None or node is None:
        return stops, notes  # text, or nothing: held to nothing
    if kind_of(node) != wanted:
        return ([_wrong_kind(name, at, node, wanted)] if at else []), notes
    inner: list[tuple] = []
    if wanted == "block":
        for key, value in node.items():
            if str(key) in shape["keys"]:
                inner.append((value, shape["keys"][str(key)], (*at, key)))
            elif shape["closed"]:
                (notes if at else stops).append(_unknown(name, at, key, sorted(shape["keys"])))
    elif wanted == "list":
        inner = [(item, shape["items"], (*at, item_name(item, index))) for index, item in enumerate(node)]
    for value, below, place in inner:
        more_stops, more_notes = compare(name, value, below, place)
        stops += more_stops
        notes += more_notes
    return stops, notes


def problems(cfg: dict | None = None, shapes: dict | None = None) -> tuple[list[str], list[str]]:
    """Every settings file against the shape it came with: (stops, notes)."""
    from calder_abm.config_loader import load_all

    cfg = load_all() if cfg is None else cfg
    shapes = kept() if shapes is None else shapes
    stops: list[str] = []
    notes: list[str] = []
    for name, shape in shapes.items():
        if name in cfg:
            more_stops, more_notes = compare(name, cfg[name], shape)
            stops += more_stops
            notes += more_notes
    return stops, notes
