"""
File storage utilities for sweepcli.

This module centralises all filesystem interactions related to cases and
artifacts. Cases are stored as JSON files in a directory tree rooted
at ``BASE_DIR`` (by default ``~/.sweepcli``). Each case has its own
subdirectory containing the case metadata (``case.json``) and any
associated artifacts (scans, floorplans, reports, etc.).

Artifacts are saved in the case directory under names derived from
their content; if a name collision occurs a suffix is appended.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import List, Optional


# Default base directory for storing case data. Internal functions
# resolve the current value dynamically so tests or callers can
# override ``SWEEPCLI_HOME`` after import.
BASE_DIR = Path.home() / ".sweepcli"


def get_base_dir() -> Path:
    """Resolve the active storage root from the environment."""
    env_home = os.environ.get("SWEEPCLI_HOME")
    return Path(env_home).expanduser() if env_home else BASE_DIR


def ensure_base_dir() -> Path:
    """Create the root storage directory on demand.

    Importing the CLI for ``--help`` or shell completion should not
    attempt filesystem writes. We create the directory only when a
    command actually needs storage access.
    """
    base_dir = get_base_dir()
    base_dir.mkdir(parents=True, exist_ok=True)
    return base_dir


def get_case_dir(name: str) -> Path:
    """Return the path to the directory for a given case name.

    Parameters
    ----------
    name:
        The slug or identifier of the case. Should be filesystem
        friendly (letters, numbers, hyphens, underscores).

    Returns
    -------
    pathlib.Path
        The directory where the case data is stored.
    """
    return ensure_base_dir() / name


def ensure_case_dir(name: str) -> Path:
    """Create the case directory if it does not already exist.

    Returns the resulting path.
    """
    case_dir = get_case_dir(name)
    case_dir.mkdir(parents=True, exist_ok=True)
    return case_dir


def list_cases() -> List[str]:
    """Return a list of case identifiers currently stored on disk."""
    base_dir = ensure_base_dir()
    cases: List[str] = []
    for item in base_dir.iterdir():
        if item.is_dir() and (item / "case.json").exists():
            cases.append(item.name)
    return sorted(cases)


def save_case(case) -> None:
    """Persist a case object to disk.

    This function serialises the given Pydantic model to JSON and
    writes it to ``case.json`` in the case's directory. It also
    ensures the case directory exists beforehand.

    Parameters
    ----------
    case:
        An instance of ``sweepcli.models.case.Case`` (or a compatible
        model) to serialise.
    """
    from sweepcli.models.case import Case  # import here to avoid circular import

    if not isinstance(case, Case):
        raise TypeError("save_case expects a Case model instance")
    case_dir = ensure_case_dir(case.name)
    case_path = case_dir / "case.json"
    # Generate JSON using Pydantic's model_dump_json to support indent and exclude_none.
    json_str: str = case.model_dump_json(indent=2, exclude_none=True)
    with case_path.open("w", encoding="utf-8") as f:
        f.write(json_str)


def load_case(name: str):
    """Load a case by name from disk.

    Raises ``FileNotFoundError`` if the case does not exist.
    """
    from sweepcli.models.case import Case  # import here to avoid circular import

    case_dir = get_case_dir(name)
    case_path = case_dir / "case.json"
    if not case_path.exists():
        raise FileNotFoundError(f"Case '{name}' does not exist")
    with case_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return Case.model_validate(data)


def save_artifact(case_name: str, file_name: str, content: bytes) -> Path:
    """Save a binary artifact into the case's directory.

    The file will be saved under the case directory. If a file with
    the same name exists, a numeric suffix is appended to avoid
    collisions (e.g. ``scan.csv`` -> ``scan_1.csv``).

    Parameters
    ----------
    case_name:
        Name of the case.
    file_name:
        Desired filename for the artifact.
    content:
        Byte content to write.

    Returns
    -------
    pathlib.Path
        The path to the saved file on disk.
    """
    case_dir = ensure_case_dir(case_name)
    stem, suffix = os.path.splitext(file_name)
    candidate = case_dir / file_name
    counter = 1
    while candidate.exists():
        candidate = case_dir / f"{stem}_{counter}{suffix}"
        counter += 1
    with candidate.open("wb") as f:
        f.write(content)
    return candidate
