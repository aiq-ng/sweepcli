"""
Utilities for managing file storage for sweep cases.

The storage package centralises all filesystem interactions so that
commands and business logic do not need to know about directory
structures or file naming conventions. In the future we could swap
this layer for a database without touching higher layers.
"""

from .files import (
    BASE_DIR,
    get_case_dir,
    list_cases,
    save_case,
    load_case,
    ensure_case_dir,
    save_artifact,
)

__all__ = [
    "BASE_DIR",
    "get_case_dir",
    "list_cases",
    "save_case",
    "load_case",
    "ensure_case_dir",
    "save_artifact",
]