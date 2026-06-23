"""Parse and validate timerforge job specifications.

A spec is a single INI file with one ``[job]`` section. The accepted surface
stays small on purpose: every key that is read ends up in a systemd unit, so
values that cannot be rendered are rejected instead of silently ignored.
"""

from __future__ import annotations

import configparser
import re
from dataclasses import dataclass, field
from pathlib import Path

SECTION = "job"
REQUIRED_KEYS = ("name", "command", "schedule")
NAME_RE = re.compile(r"^[a-z][a-z0-9-]{1,38}[a-z0-9]$")
ENV_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
DEFAULT_TIMEOUT = 300
MAX_TIMEOUT = 86400
TRUE_WORDS = {"1", "true", "yes", "on"}
FALSE_WORDS = {"0", "false", "no", "off"}


class SpecError(ValueError):
    """Raised when a spec file is missing data or holds an invalid value."""


@dataclass(frozen=True)
class JobSpec:
    """A validated job definition ready to be rendered into units."""

    name: str
    command: str
    schedule: str
    description: str = ""
    user: str = ""
    working_directory: str = ""
    environment: dict[str, str] = field(default_factory=dict)
    persistent: bool = False
    timeout: int = DEFAULT_TIMEOUT

    @property
    def unit_stem(self) -> str:
        return f"timerforge-{self.name}"


def parse_bool(raw: str, key: str) -> bool:
    value = raw.strip().lower()
    if value in TRUE_WORDS:
        return True
    if value in FALSE_WORDS:
        return False
    raise SpecError(f"{key}: expected a boolean, got {raw!r}")


def parse_timeout(raw: str) -> int:
    try:
        value = int(raw.strip())
    except ValueError as exc:
        raise SpecError(f"timeout: expected an integer, got {raw!r}") from exc
    if not 1 <= value <= MAX_TIMEOUT:
        raise SpecError(f"timeout: must be between 1 and {MAX_TIMEOUT}")
    return value


def parse_environment(raw: str) -> dict[str, str]:
    env: dict[str, str] = {}
    for item in raw.replace("\n", ",").split(","):
        entry = item.strip()
        if not entry:
            continue
        if "=" not in entry:
            raise SpecError(f"environment: {entry!r} is not KEY=VALUE")
        key, _, value = entry.partition("=")
        key = key.strip()
        if not ENV_KEY_RE.match(key):
            raise SpecError(f"environment: invalid variable name {key!r}")
        env[key] = value.strip()
    return env


def build_spec(values: dict[str, str]) -> JobSpec:
    """Turn raw INI key/value pairs into a validated :class:`JobSpec`."""
    missing = [key for key in REQUIRED_KEYS if not values.get(key, "").strip()]
    if missing:
        raise SpecError(f"missing required keys: {', '.join(missing)}")
    name = values["name"].strip()
    if not NAME_RE.match(name):
        raise SpecError(f"name: {name!r} must be a lowercase slug")
    command = " ".join(values["command"].split())
    schedule = values["schedule"].strip()
    timeout = DEFAULT_TIMEOUT
    if values.get("timeout", "").strip():
        timeout = parse_timeout(values["timeout"])
    persistent = False
    if values.get("persistent", "").strip():
        persistent = parse_bool(values["persistent"], "persistent")
    return JobSpec(
        name=name,
        command=command,
        schedule=schedule,
        description=values.get("description", "").strip(),
        user=values.get("user", "").strip(),
        working_directory=values.get("working_directory", "").strip(),
        environment=parse_environment(values.get("environment", "")),
        persistent=persistent,
        timeout=timeout,
    )


def load_spec(path: str | Path) -> JobSpec:
    """Read ``path`` and return the validated job it describes."""
    spec_path = Path(path)
    parser = configparser.ConfigParser(interpolation=None)
    try:
        with spec_path.open("r", encoding="utf-8") as handle:
            parser.read_file(handle)
    except FileNotFoundError as exc:
        raise SpecError(f"spec not found: {spec_path}") from exc
    except configparser.Error as exc:
        raise SpecError(f"cannot parse {spec_path}: {exc}") from exc
    if not parser.has_section(SECTION):
        raise SpecError(f"{spec_path}: missing [{SECTION}] section")
    values = {key: value for key, value in parser.items(SECTION)}
    try:
        return build_spec(values)
    except SpecError as exc:
        raise SpecError(f"{spec_path}: {exc}") from exc
