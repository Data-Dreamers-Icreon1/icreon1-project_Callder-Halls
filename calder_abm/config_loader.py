"""Load the YAML rules once per process.

A settings file is read strictly: a key written twice, a tab, a file that is not there or holds nothing is said in
one sentence that names the file. And every block of a file remembers which file it came from and where in it it
sits (Settings), so a key the tool needs and does not find names the file and the key, with the way to put the file
back, instead of a bare KeyError after a traceback of 50 lines (found November 26, 2026: KeyError:
'insufficient_label'). No caller is written differently for it: a block reads exactly like a dict."""

from __future__ import annotations

import datetime
from functools import lru_cache

import yaml

from calder_abm.paths import CONFIG


class SettingsError(yaml.YAMLError):
    """A settings file that cannot be read, or that lacks what the tool needs. The message names the file, and the
    line or the key, in words, and says how to put the file back."""


class MissingSetting(SettingsError, KeyError):
    """A key the tool needs is not in a settings file. It is still a KeyError, so code that already expects one
    (a model that is not in the list of models, for example) goes on as before."""

    def __str__(self) -> str:  # KeyError would show the sentence in quotes
        return str(self.args[0]) if self.args else ""


def from_git(folder=None) -> bool:
    """Is this folder a clone of the project (it has .git)? The folder a teammate unzipped is not: "git checkout" does
    nothing there, and on a Mac without the developer tools typing git opens a box that offers to install them."""
    from calder_abm.paths import PROJECT

    return ((PROJECT if folder is None else folder) / ".git").exists()


def how_back(path: str, clone: bool | None = None) -> str:
    """How to get a file or folder of the project back as it came: in a clone the command, else from the zip."""
    if from_git() if clone is None else clone:
        return f"git checkout {path}"
    return f"unzip the file you were sent again and copy {path} from it into this folder, or take it from the shared copy"


def put_back(name: str) -> str:
    """How every sentence about a settings file ends: the one thing to do."""
    return f"Put the file back as it was ({how_back(f'config/{name}.yaml')}) and start again."


def item_name(item, index: int) -> str:
    """What an item of a list is called in a sentence: its id when it has one, else its place in the list."""
    found = item.get("id") if isinstance(item, dict) else None
    if isinstance(found, (str, int)) and not isinstance(found, bool) and str(found).strip():
        return str(found)
    return f"item {index + 1}"


def under(at: tuple) -> str:
    """The blocks a setting sits under, in words: "rules > A5". Plain letters only: the window may not show others."""
    return " > ".join(str(part) for part in at)


def missing_text(name: str, at: tuple) -> str:
    """The sentence for a key that is not there. The same for every settings file."""
    where = f" under {under(at[:-1])}" if len(at) > 1 else ""
    return f"The settings file config/{name}.yaml has no key {at[-1]!r}{where}. {put_back(name)}"


def no_match_text(name: str, at: tuple, value, what: str) -> str:
    """The sentence for a value that matches nothing the tool knows ("which is not a page of the tool (...)"). The same
    for every settings file; a value that is not there is said as a missing key."""
    if value is None or value == "":
        return missing_text(name, at)
    return f"The settings file config/{name}.yaml has {value!r} under {under(at)}, which is not {what}. {put_back(name)}"


class Settings(dict):
    """One block of a settings file. It reads exactly like a dict (it is one); only a key that is not there is
    different: the error names the file and the key. A value read with .get() is not touched."""

    file = ""  # the file's name without .yaml
    at: tuple = ()  # the keys this block sits under

    def __missing__(self, key):
        raise MissingSetting(missing_text(self.file, (*self.at, key)))


# Where each text read from a settings file sits: {file: {id(text): (text, place)}}. Only for explain(), after a
# failure: a value the rules could not use is found by what it is, and named with its file and its place.
_PLACES: dict[str, dict[int, tuple[str, tuple]]] = {}


def as_settings(node, name: str, at: tuple = ()):
    """The same values, with every block made a Settings that knows its file and its place. A day written without
    quotes (review_dates: [2026-11-11]) is the same day as text, the way every day in the settings is read."""
    if isinstance(node, dict):
        block = Settings()
        block.file, block.at = name, at
        for key, value in node.items():
            dict.__setitem__(block, key, as_settings(value, name, (*at, key)))
        return block
    if isinstance(node, list):
        return [as_settings(item, name, (*at, item_name(item, index))) for index, item in enumerate(node)]
    if isinstance(node, datetime.date) and not isinstance(node, datetime.datetime):
        node = node.isoformat()
    if isinstance(node, str) and len(node) > 1:  # one letter and "" are shared by all of Python: not findable
        _PLACES.setdefault(name, {})[id(node)] = (node, at)
    return node


def _place_of(value) -> tuple[str, tuple] | None:
    """The file and the place of a text that was read from a settings file, found by identity (never by equality: the
    same words may come from a data file)."""
    for name, places in _PLACES.items():
        found = places.get(id(value))
        if found is not None and found[0] is value:
            return name, found[1]
    return None


# The errors a value written wrongly gives, and only those: a text turned into a day or a number, and a text used as
# a number. Any other error is not blamed on a setting, even when it quotes words that a settings file also holds.
TO_A_DAY = ("Invalid isoformat string",)
TO_A_NUMBER = ("invalid literal for int()", "could not convert string to float")
AS_A_NUMBER = ("bad operand type", "unsupported operand type", "not supported between instances", "cannot be interpreted as an integer", "can only concatenate str", "unsupported type for timedelta")


def _expected(text: str) -> str:
    """What the tool needed there, from what it said when it could not use the value."""
    return "a day written as YYYY-MM-DD, for example 2026-11-11" if any(words in text for words in TO_A_DAY) else "a number"


def _maybe_a_number(value) -> bool:
    """A text that may be a number written wrongly ("30 330", "45 days"): it holds a digit and is not a day. Every day
    in the settings is text on purpose, so a day held by the code that failed is not what was written wrongly."""
    if not isinstance(value, str) or not any(ch.isdigit() for ch in value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return True
    return len(value) != 10


def explain(exc: BaseException) -> str | None:
    """One sentence for a TypeError or a ValueError that a value from a settings file caused, naming the file and the
    place of the value: "The settings file config/marketing_measures.yaml has '30 330' under windows > item 1, which is
    not a number." None when no value from a settings file can be found in it: then it is a fault of the code or of a
    data file, and its traceback is kept. Found two ways, and only when one value is found:
    the value is quoted in the error (ValueError: Invalid isoformat string: '11/11/2026'), or the code that failed
    held it (TypeError: bad operand type for unary -: 'str', for windows: [30 330], a comma left out)."""
    if not isinstance(exc, (TypeError, ValueError)) or isinstance(exc, SettingsError):
        return None
    text = str(exc)
    if isinstance(exc, ValueError) and any(words in text for words in TO_A_DAY + TO_A_NUMBER):
        quoted = {id(value): (name, at, value) for name, places in _PLACES.items() for value, at in places.values() if repr(value) in text}
        if len(quoted) != 1:
            return None
        name, at, value = next(iter(quoted.values()))
        return no_match_text(name, at, value, _expected(text))
    if not isinstance(exc, TypeError) or "'str'" not in text or not any(words in text for words in AS_A_NUMBER):
        return None
    frames, tb = [], exc.__traceback__
    while tb is not None:
        frames.append(tb.tb_frame)
        tb = tb.tb_next
    for frame in reversed(frames):  # the code that failed first, then the code that called it
        held = {id(value): value for value in frame.f_locals.values() if _maybe_a_number(value) and _place_of(value)}
        if len(held) == 1:
            value = next(iter(held.values()))
            name, at = _place_of(value)
            return no_match_text(name, at, value, _expected(text))
        if held:
            return None  # two settings values in the code that failed: not sure which, so the traceback stays
    return None


class _Strict(yaml.SafeLoader):
    """yaml.safe_load, except that a key written twice in one block is refused: the second one used to win in silence,
    so a copy-paste slip changed answers with no word (found November 26, 2026)."""


def _no_twice(loader: _Strict, node: yaml.MappingNode, deep: bool = False) -> dict:
    seen: dict = {}
    for key_node, _value in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in seen:
            raise yaml.constructor.ConstructorError(
                None, None, f"the key {key!r} is written twice in one block (first on line {seen[key] + 1})", key_node.start_mark
            )
        seen[key] = key_node.start_mark.line
    return yaml.SafeLoader.construct_mapping(loader, node, deep)


_Strict.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _no_twice)


def read_settings(name: str) -> dict:
    """One file of config/, read strictly. A mistake in it names the file and the line, not only a traceback."""
    path = CONFIG / f"{name}.yaml"
    try:
        found = yaml.load(path.read_text(encoding="utf-8"), Loader=_Strict)  # not the computer's own (Windows: cp1252)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f", line {mark.line + 1}" if mark is not None else ""
        problem = getattr(exc, "problem", None) or str(exc)
        raise SettingsError(f"The settings file config/{name}.yaml could not be read{where}: {problem}. {put_back(name)}") from exc
    except FileNotFoundError:
        raise SettingsError(f"The settings file config/{name}.yaml is not there. {put_back(name)}") from None
    except UnicodeDecodeError:
        raise SettingsError(f"The settings file config/{name}.yaml is not saved as UTF-8 text. {put_back(name)}") from None
    except OSError as exc:
        raise SettingsError(f"The settings file config/{name}.yaml could not be opened ({type(exc).__name__}). {put_back(name)}") from None
    if not isinstance(found, dict):  # an emptied file, or one line of text where keys and values belong
        raise SettingsError(f"The settings file config/{name}.yaml holds no settings: it is empty, or it is not written as keys and values. {put_back(name)}")
    _PLACES[name] = {}
    return as_settings(found, name)


@lru_cache(maxsize=1)
def load_all() -> dict:
    names = [
        "scenario",
        "stages",
        "stage_rules",
        "signal_model",
        "action_playbook",
        "budget_rules",
        "source_mappings",
        "notes_phrases",
        "failure_modes",
        "icp",
        "priority_rules",
        "marketing_measures",
        "ai_reader",
        "ai_adviser",
        "trace",
        "roles",
        "tone",
        "write_back",
        "ask",
        "today",
        "headings",
        "forecast",
        "trained_model",
        "way",
        "emails",
        "voice",
        "my_notes",
        "search",
    ]
    cfg = {}
    for name in names:
        cfg[name] = read_settings(name)
    by_id = Settings({row["id"]: row for row in cfg["stages"]["stages"]})
    by_id.file, by_id.at = "stages", ("stages",)  # a stage that is not in the file is said the same way
    cfg["stage_by_id"] = by_id
    cfg["signal_by_id"] = cfg["signal_model"]["signals"]
    return cfg


def funnel_rank(cfg: dict, stage: str | None) -> int:
    if not stage:
        return -1
    row = cfg["stage_by_id"].get(stage)
    if not row:
        return -1
    return int(row["funnel_rank"])


def display_stage(cfg: dict, stage: str | None) -> str:
    if not stage:
        return ""
    row = cfg["stage_by_id"].get(stage)
    if not row:
        return stage
    return row["display"]
