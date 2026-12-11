"""Settings: column names, statuses, rules and thresholds.

Everything that differs between customers lives in config.json, not in the code.
A custom config file only needs the keys it changes; the rest come from the default.
"""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_CONFIG = Path(__file__).resolve().parent.parent / "config.json"


class ConfigError(Exception):
    """A settings file that cannot be used. The message is meant for the user."""


def normalize(text):
    """Lower-case and drop everything but letters and digits: ' Hiring_Manager ' -> 'hiringmanager'."""
    return re.sub(r"[^0-9a-z]", "", text.casefold())


@dataclass
class Status:
    name: str
    closed: bool
    why: str
    action: str
    threshold_days: int
    rank: int
    aliases: list = field(default_factory=list)


@dataclass
class Column:
    key: str
    required: bool
    aliases: list


@dataclass
class Config:
    threshold_days: int
    date_formats: list
    columns: list
    statuses: list
    source_path: Path

    def __post_init__(self):
        self._by_name = {}
        for status in self.statuses:
            for label in [status.name, *status.aliases]:
                self._by_name.setdefault(normalize(label), status)

    def status(self, text):
        """The Status matching this text (case, spaces and aliases ignored), or None."""
        return self._by_name.get(normalize(text))


def load_config(path=None):
    defaults = _read_json(DEFAULT_CONFIG)
    data = dict(defaults)
    source = DEFAULT_CONFIG
    if path is not None:
        source = Path(path)
        custom = _read_json(source)
        if not isinstance(custom, dict):
            raise ConfigError(f"Settings file {source} must contain a JSON object.")
        data.update(custom)
    return _build(data, source)


def _read_json(path):
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"Settings file not found: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Settings file {path} is not valid JSON (line {exc.lineno}): {exc.msg}") from None


def _build(data, source):
    try:
        threshold = int(data["threshold_days"])
        formats = list(data["date_formats"])
        columns = [
            Column(key=key, required=bool(spec.get("required", False)), aliases=list(spec["aliases"]))
            for key, spec in data["columns"].items()
        ]
        statuses = []
        for rank, spec in enumerate(data["statuses"]):
            closed = bool(spec.get("closed", False))
            if not closed:
                for needed in ("why", "action"):
                    if not spec.get(needed):
                        raise ConfigError(
                            f"Settings: open status '{spec.get('name')}' needs a '{needed}' text.")
            statuses.append(Status(
                name=spec["name"],
                closed=closed,
                why=spec.get("why", ""),
                action=spec.get("action", ""),
                threshold_days=int(spec.get("threshold_days", threshold)),
                rank=rank,
                aliases=list(spec.get("aliases", [])),
            ))
    except ConfigError:
        raise
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise ConfigError(f"Settings file {source} is missing or has a wrong value for {exc}.") from None
    return Config(threshold_days=threshold, date_formats=formats, columns=columns,
                  statuses=statuses, source_path=source)
