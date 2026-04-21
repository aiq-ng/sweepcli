"""
Commands for viewing and managing findings.

Findings are suspicious frequencies flagged by the analyser. The
``findings`` command group allows you to list, clear or annotate these
findings.
"""

from __future__ import annotations

import typer
from rich import print
from rich.table import Table

from sweepcli.storage import load_case, save_case

app = typer.Typer(help="Manage suspicious findings.")


@app.command("list")
def list_findings(case_name: str) -> None:
    """List all findings for a case."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)
    if not case.findings:
        print("No findings recorded.")
        return
    table = Table(title=f"Findings for {case_name}")
    table.add_column("Freq (MHz)", justify="right")
    table.add_column("Score", justify="right")
    table.add_column("Desc")
    table.add_column("Near Object")
    table.add_column("In Base")
    for f in case.findings:
        table.add_row(
            f"{f.freq:.3f}",
            f"{f.score:.1f}",
            f.description,
            f.near_object or "",
            "Yes" if f.present_in_baseline else "No",
        )
    print(table)


@app.command("clear")
def clear_findings(case_name: str) -> None:
    """Remove all findings from a case."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)
    count = len(case.findings)
    case.findings = []
    save_case(case)
    print(f"[green]Cleared {count} findings from case {case_name}.[/green]")