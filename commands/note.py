"""
Commands for adding and viewing notes on cases.

Notes allow operators to record free‑form observations, hypotheses and
other information that may be relevant to the sweep. They are stored
as an ordered list on the case and are included in the report.
"""

from __future__ import annotations

import typer
from rich import print
from rich.table import Table

from sweepcli.storage import load_case, save_case

app = typer.Typer(help="Add and list notes on a case.")


@app.command("add")
def add_note(
    case_name: str = typer.Argument(..., help="Case identifier."),
    text: str = typer.Argument(..., help="Note text to add."),
) -> None:
    """Append a note to the case."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)
    case.notes.append(text)
    save_case(case)
    print(f"[green]Note added to case {case_name}.[/green]")


@app.command("list")
def list_notes(case_name: str) -> None:
    """List all notes on the case."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)
    if not case.notes:
        print("No notes recorded.")
        return
    table = Table(title=f"Notes for {case_name}")
    table.add_column("#", justify="right")
    table.add_column("Text")
    for idx, note in enumerate(case.notes, start=1):
        table.add_row(str(idx), note)
    print(table)