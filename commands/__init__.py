"""
Subcommand definitions for sweepcli.

Each file in this package defines a Typer app representing a group of
related commands. They are imported and registered in the root
``app.py`` module. When adding a new command, create a new module and
Typer app here.
"""

from . import baseline, bluetooth, compare, df, findings, init, inspect, mark, note, quick, report, targets, wifi

__all__ = [
    "init",
    "baseline",
    "quick",
    "inspect",
    "wifi",
    "bluetooth",
    "report",
    "mark",
    "note",
    "compare",
    "findings",
    "targets",
    "df",
]
