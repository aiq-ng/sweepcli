"""
Commands for annotating objects on the floorplan.

The ``mark`` command attaches a named object at a normalised x/y
position on the floorplan. These annotations appear in the generated
report. Coordinates are floats between 0 and 1 representing the
proportional position relative to the image width and height.
"""

from __future__ import annotations

import typer
from rich import print

from sweepcli.models import FloorPlanObject
from sweepcli.storage import load_case, save_case

app = typer.Typer(help="Add object markers to the floorplan.")


@app.command("add")
def add_marker(
    case_name: str = typer.Argument(..., help="Case identifier."),
    name: str = typer.Argument(..., help="Name of the object."),
    x: float = typer.Argument(..., help="Normalised x coordinate (0–1)."),
    y: float = typer.Argument(..., help="Normalised y coordinate (0–1)."),
    note: str = typer.Option(None, "--note", "-n", help="Optional note about the object."),
) -> None:
    """Add a marker to the case's floorplan."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)
    if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
        print("[red]x and y must be between 0 and 1.[/red]")
        raise typer.Exit(code=1)
    obj = FloorPlanObject(name=name, x=x, y=y, note=note)
    case.add_object(obj)
    save_case(case)
    print(
        f"[green]Added object '{name}' at ({x:.2f}, {y:.2f}) to case {case_name}.[/green]"
    )