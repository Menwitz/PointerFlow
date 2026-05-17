from __future__ import annotations

import importlib
import sys
import tomllib
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PYPROJECT_PATH = PROJECT_ROOT / "pyproject.toml"

# The release gate executes this file from scripts/, so add the repository root
# before importing the local package entry point.
sys.path.insert(0, str(PROJECT_ROOT))


def main() -> int:
    metadata = load_pyproject()
    errors = validate_metadata(metadata)

    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1

    print("package metadata ok")
    return 0


def load_pyproject() -> dict[str, Any]:
    with PYPROJECT_PATH.open("rb") as pyproject:
        return tomllib.load(pyproject)


def validate_metadata(metadata: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    project = metadata.get("project", {})
    scripts = project.get("scripts", {})
    setuptools = metadata.get("tool", {}).get("setuptools", {})

    if project.get("name") != "pointerflow":
        errors.append("project.name must be pointerflow")

    if scripts.get("pointerflow") != "pointerflow.cli:run_cli":
        errors.append("project.scripts.pointerflow must point to pointerflow.cli:run_cli")

    packages = setuptools.get("packages", [])
    if "pointerflow" not in packages:
        errors.append("tool.setuptools.packages must include pointerflow")

    # Import the entry point target directly so metadata changes cannot drift
    # away from an actually callable CLI implementation.
    try:
        module = importlib.import_module("pointerflow.cli")
        entry_point = getattr(module, "run_cli")
    except (ImportError, AttributeError) as exc:
        errors.append(f"pointerflow.cli:run_cli is not importable: {exc}")
    else:
        if not callable(entry_point):
            errors.append("pointerflow.cli:run_cli must be callable")

    return errors


if __name__ == "__main__":
    raise SystemExit(main())
