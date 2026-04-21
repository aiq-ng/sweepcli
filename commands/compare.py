"""
Command for comparing scans against baselines.

This command allows operators to run the anomaly detection on a
previously recorded scan. It is useful when the scan was performed
without the ``--compare`` option or when comparing multiple
baselines.
"""

from __future__ import annotations

from typing import Optional

import typer
from rich import print
from rich.table import Table

import pandas as pd

from sweepcli.storage import load_case, save_case
from sweepcli.analyzers import compare_scans

app = typer.Typer(help="Compare a scan against the baseline.")


@app.command("run")
def run_compare(
    case_name: str = typer.Argument(..., help="Case identifier."),
    scan_id: Optional[str] = typer.Option(
        None,
        "--scan-id",
        "-s",
        help="ID of the scan to compare. Defaults to the last non-baseline scan.",
    ),
) -> None:
    """Compare a scan against the most recent baseline and record findings."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)
    if not case.baseline_scans:
        print("[yellow]No baseline scans available to compare against.[/yellow]")
        raise typer.Exit(code=1)
    # Choose baseline: last baseline scan
    baseline_scan = case.baseline_scans[-1]
    # Find the scan to compare
    target_scan = None
    if scan_id:
        for s in case.scans:
            if s.id == scan_id:
                target_scan = s
                break
        if target_scan is None:
            print(f"[red]Scan ID '{scan_id}' not found in case {case_name}.[/red]")
            raise typer.Exit(code=1)
    else:
        if not case.scans:
            print("[yellow]No scans available to compare.[/yellow]")
            raise typer.Exit(code=1)
        target_scan = case.scans[-1]
    # Load CSVs
    try:
        df_base = pd.read_csv(baseline_scan.data_path)
        df_new = pd.read_csv(target_scan.data_path)
    except Exception as exc:
        print(f"[red]Failed to read scan data: {exc}[/red]")
        raise typer.Exit(code=1)
    findings = compare_scans(df_base, df_new)
    if not findings:
        print("[green]No anomalies detected compared to baseline.[/green]")
        return
    print("[bold]Findings compared to baseline:[/bold]")
    table = Table(title="Suspicious Frequencies")
    table.add_column("Freq (MHz)", justify="right")
    table.add_column("Score", justify="right")
    table.add_column("Description")
    table.add_column("Present in Baseline")
    for f in findings:
        table.add_row(
            f"{f.freq:.3f}",
            f"{f.score:.1f}",
            f.description,
            "Yes" if f.present_in_baseline else "No",
        )
        case.add_finding(f)
    print(table)
    save_case(case)