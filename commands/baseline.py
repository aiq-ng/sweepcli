"""
Command to perform baseline RF sweeps.

Baseline sweeps establish a reference spectrum for a room under known
quiet conditions. Subsequent sweeps can be compared against this
baseline to identify anomalies. A baseline sweep records the
frequency range, the radio used and the timestamp, and stores the
captured data as a CSV file in the case directory.
"""

from __future__ import annotations

from typing import Optional

import typer
from rich import print

from sweepcli.models import ScanResult
from sweepcli.storage import load_case, save_case
from sweepcli.radios import RTLSDR, HackRF, BladeRF, Radio

app = typer.Typer(help="Run baseline RF sweeps.")


_RADIO_MAP = {
    "rtlsdr": RTLSDR,
    "hackrf": HackRF,
    "bladerf": BladeRF,
}


@app.command("run")
def run_baseline(
    case_name: str = typer.Argument(..., help="Case identifier."),
    radio: str = typer.Option(
        "rtlsdr",
        "--radio",
        "-R",
        help="Radio to use (rtlsdr, hackrf, bladerf).",
        show_choices=True,
    ),
    freq_start: float = typer.Option(
        100.0, "--start", "-s", help="Start frequency in MHz."
    ),
    freq_end: float = typer.Option(
        200.0, "--end", "-e", help="End frequency in MHz."
    ),
    duration: int = typer.Option(
        5, "--duration", "-d", help="Duration of the sweep in seconds."
    ),
) -> None:
    """Perform a baseline sweep and store the result on the case."""
    # Load case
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
    print(f"Running baseline sweep on {radio} from {freq_start} MHz to {freq_end} MHz...")
    try:
        path, df = r.scan_range(freq_start, freq_end, duration)
    except Exception as exc:
        print(f"[red]Error during scan: {exc}[/red]")
        raise typer.Exit(code=1)
    scan = ScanResult(
        scan_type="baseline",
        radio=radio,
        freq_start=freq_start,
        freq_end=freq_end,
        data_path=str(path),
    )
    case.add_scan(scan, baseline=True)
    save_case(case)
    print(
        f"[green]Baseline sweep complete.[/green] Data saved to {path.name}.\n"
        f"Use 'sweep compare' to analyse future scans against this baseline."
    )