"""
Commands for targeted frequency inspection.

The inspect command allows the operator to perform a high‑resolution
scan around a specific frequency of interest. It is useful for
investigating suspicious signals flagged during quick sweeps. The
span parameter defines how wide the sweep should be around the
centre frequency.
"""

from __future__ import annotations

import typer
from rich import print
from rich.table import Table

from sweepcli.models import ScanResult
from sweepcli.storage import load_case, save_case
from sweepcli.radios import RTLSDR, HackRF, BladeRF, Radio
from sweepcli.analyzers import compare_scans

app = typer.Typer(help="Inspect a specific frequency in detail.")

_RADIO_MAP = {
    "rtlsdr": RTLSDR,
    "hackrf": HackRF,
    "bladerf": BladeRF,
}


@app.command("run")
def run_inspect(
    case_name: str = typer.Argument(..., help="Case identifier."),
    center_freq: float = typer.Argument(
        ..., help="Centre frequency in MHz to inspect."
    ),
    span: float = typer.Option(
        1.0,
        "--span",
        "-w",
        help="Total bandwidth in MHz around the centre to sweep (default 1 MHz).",
    ),
    radio: str = typer.Option(
        "bladerf",
        "--radio",
        "-R",
        help="Radio to use (bladerf, hackrf, rtlsdr).",
        show_choices=True,
    ),
    duration: int = typer.Option(
        5,
        "--duration",
        "-d",
        help="Duration of the sweep in seconds.",
    ),
    compare: bool = typer.Option(
        False,
        "--compare",
        "-c",
        help="Compare against baseline and print findings."
    ),
) -> None:
    """Perform a high‑resolution sweep around a centre frequency."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)
    radio_cls = _RADIO_MAP.get(radio)
    if not radio_cls:
        print(f"[red]Unknown radio: {radio}[/red]")
        raise typer.Exit(code=1)
    r: Radio = radio_cls(case_name)
    start = center_freq - span / 2
    end = center_freq + span / 2
    print(
        f"Inspecting {center_freq} MHz (±{span/2} MHz) using {radio}..."
    )
    try:
        path, df_new = r.scan_range(start, end, duration)
    except Exception as exc:
        print(f"[red]Error during scan: {exc}[/red]")
        raise typer.Exit(code=1)
    scan = ScanResult(
        scan_type="inspect",
        radio=radio,
        freq_start=start,
        freq_end=end,
        data_path=str(path),
    )
    case.add_scan(scan)
    save_case(case)
    print(f"[green]Inspect sweep complete.[/green] Data saved to {path.name}.")
    if compare:
        if not case.baseline_scans:
            print("[yellow]No baseline scans to compare against.[/yellow]")
            return
        baseline_scan = case.baseline_scans[-1]
        import pandas as pd
        try:
            df_base = pd.read_csv(baseline_scan.data_path)
        except Exception as exc:
            print(f"[red]Failed to load baseline data: {exc}[/red]")
            return
        from sweepcli.analyzers import compare_scans
        findings = compare_scans(df_base, df_new)
        if not findings:
            print("[green]No anomalies detected compared to baseline.[/green]")
            return
        print("[bold]Findings compared to baseline:[/bold]")
        table = Table(title="Suspicious Frequencies")
        table.add_column("Freq (MHz)", justify="right")
        table.add_column("Score", justify="right")
        table.add_column("Description")
        for f in findings:
            table.add_row(f"{f.freq:.3f}", f"{f.score:.1f}", f.description)
        print(table)
        for f in findings:
            case.add_finding(f)
        save_case(case)