"""
Commands for creating and listing sweep cases.

The ``init`` command group includes subcommands to create new cases
and list existing ones. A case is a persistent container for scans,
findings and other metadata associated with a particular room.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import typer
from rich import print
from rich.table import Table

from sweepcli.models import Case
from sweepcli.storage import ensure_case_dir, save_case, list_cases, save_artifact


app = typer.Typer(help="Initialize and manage sweep cases.")


@app.command("new")
def new_case(
    name: str = typer.Argument(..., help="Unique identifier for the case (slug)."),
    room_name: str = typer.Option(..., "--room", "-r", help="Human‑readable name of the room."),
    operator: str = typer.Option(None, "--operator", "-o", help="Name of the operator performing the sweep."),
    floorplan: Path = typer.Option(
        None,
        "--floorplan",
        "-f",
        exists=True,
        file_okay=True,
        dir_okay=False,
        readable=True,
        help="Path to an optional floorplan image to associate with the case.",
    ),
) -> None:
    """Create a new sweep case.

    This command initialises a new case directory under the sweepcli
    home directory and stores metadata in ``case.json``. If a
    floorplan image is provided, it is copied into the case directory
    as an artifact and its path is stored on the case. Case names
    should be filesystem friendly (letters, numbers, hyphens).
    """
    case_dir = ensure_case_dir(name)
    case = Case(name=name, room_name=room_name, operator=operator)
    if floorplan is not None:
        # Save the floorplan into the case directory
        with floorplan.open("rb") as f:
            content = f.read()
        saved_path = save_artifact(name, floorplan.name, content)
        case.floorplan_path = str(saved_path)
    save_case(case)
    print(f"[green]Created case[/green] [bold]{name}[/bold] in {case_dir}")


@app.command("list")
def list_existing() -> None:
    """List all existing cases."""
    cases = list_cases()
    if not cases:
        print("No cases found.")
        return
    table = Table(title="Existing Cases")
    table.add_column("Case", style="cyan")
    for name in cases:
        table.add_row(name)
    print(table)