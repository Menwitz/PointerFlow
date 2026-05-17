"""Environment-file helpers for local PointerFlow agent configuration."""

from __future__ import annotations

from pathlib import Path


class EnvFileError(ValueError):
    """Raised when a local environment file cannot be parsed."""


def load_env_file(path: str | Path) -> dict[str, str]:
    """Load a small KEY=value file without shell evaluation."""

    env_path = Path(path).expanduser()
    values: dict[str, str] = {}
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise EnvFileError(f"could not read env file {env_path}: {error}") from error

    for line_number, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if line == "" or line.startswith("#"):
            continue
        if "=" not in line:
            raise EnvFileError(f"invalid env file line {line_number}: expected KEY=value")
        key, value = line.split("=", 1)
        key = key.strip()
        if not _valid_env_key(key):
            raise EnvFileError(f"invalid env file line {line_number}: invalid key {key!r}")
        values[key] = _strip_optional_quotes(value.strip())
    return values


def _valid_env_key(key: str) -> bool:
    return bool(key) and not key[0].isdigit() and key.replace("_", "").isalnum()


def _strip_optional_quotes(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value
