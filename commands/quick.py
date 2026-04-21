"""
Command to perform a quick sweep and optionally compare to baseline.

Quick sweeps capture the current RF environment and store the result
under the case. They can be compared against one or more baseline
scans to highlight changes. Unlike baseline sweeps, quick sweeps are
not intended to create a reference but to check for differences.
"""

from __future__ import annotations

from typing import Optional

import typer
from rich import print
from rich.table import Table

from sweepcli.analyzers import compare_scans
from sweepcli.analyzers import run_wideband_campaign
from sweepcli.models import ScanResult
from sweepcli.radios import BladeRF, HackRF, RTLSDR, Radio, get_radio_presets, get_radio_profile
from sweepcli.storage import load_case, save_case

app = typer.Typer(help="Run quick sweeps and detect anomalies.")

_RADIO_MAP = {
    "rtlsdr": RTLSDR,
    "hackrf": HackRF,
    "bladerf": BladeRF,
}


@app.command("run")
def run_quick(
    case_name: str = typer.Argument(..., help="Case identifier."),
    radio: str = typer.Option(
        "rtlsdr",
        "--radio",
        "-R",
        help="Radio to use (rtlsdr, hackrf, bladerf).",
        show_choices=True,
    ),
    preset: Optional[str] = typer.Option(
        "full",
        "--preset",
        "-p",
        help="Coverage preset for the selected radio. Ignored when both start and end are provided.",
    ),
    freq_start: Optional[float] = typer.Option(
        None, "--start", "-s", help="Start frequency in MHz for custom coverage."
    ),
    freq_end: Optional[float] = typer.Option(
        None, "--end", "-e", help="End frequency in MHz for custom coverage."
    ),
    duration: int = typer.Option(
        5, "--duration", "-d", help="Duration of the sweep in seconds."
    ),
    compare: bool = typer.Option(
        False,
        "--compare",
        "-c",
        help="Compare against baseline scans and print findings."
    ),
) -> None:
    """Perform a quick sweep and optionally compare to baseline."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)
    radio_cls = _RADIO_MAP.get(radio)
    if not radio_cls:
        print(f"[red]Unknown radio: {radio}[/red]")
        raise typer.Exit(code=1)
    profile = get_radio_profile(radio)
    freq_start, freq_end, resolved_preset = _resolve_range(
        radio, preset, freq_start, freq_end
    )
    r: Radio = radio_cls(case_name)
    print(f"Running quick sweep on {radio} from {freq_start} MHz to {freq_end} MHz...")
    try:
        campaign, df_new = run_wideband_campaign(
            case_name=case_name,
            radio=r,
            radio_name=radio,
            scan_type="quick",
            freq_start=freq_start,
            freq_end=freq_end,
            duration_seconds=duration,
            chunk_span_mhz=profile["chunk_span_mhz"],
            overlap_mhz=profile["chunk_overlap_mhz"],
            preset=resolved_preset,
        )
    except Exception as exc:
        print(f"[red]Error during scan: {exc}[/red]")
        raise typer.Exit(code=1)
    scan = ScanResult(
        scan_type="quick",
        radio=radio,
        freq_start=freq_start,
        freq_end=freq_end,
        data_path=campaign.combined_data_path,
    )
    case.add_scan(scan, baseline=False)
    case.add_wideband_campaign(campaign, baseline=False)
    save_case(case)
    print(
        "[green]Quick sweep complete.[/green] "
        f"Saved {len(campaign.chunks)} chunks, {len(campaign.peaks)} peaks, and combined data to "
        f"{campaign.combined_data_path}."
    )
    # Compare to baseline if requested
    if compare:
        if not case.baseline_scans:
            print("[yellow]No baseline scans to compare against.[/yellow]")
            return
        # Load baseline DataFrame from the most recent baseline scan that
        # overlaps the frequency range.
        # For simplicity, we use the last baseline scan.
        baseline_scan = case.baseline_scans[-1]
        import pandas as pd
        try:
            df_base = pd.read_csv(baseline_scan.data_path)
        except Exception as exc:
            print(f"[red]Failed to load baseline data: {exc}[/red]")
            return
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
        # Append findings to case
        for f in findings:
            case.add_finding(f)
        save_case(case)


def _resolve_range(
    radio: str,
    preset: Optional[str],
    freq_start: Optional[float],
    freq_end: Optional[float],
) -> tuple[float, float, Optional[str]]:
    """Resolve preset/custom range selection for wideband scanning."""
    if freq_start is not None or freq_end is not None:
        if freq_start is None or freq_end is None:
            raise typer.BadParameter("Provide both --start and --end for custom coverage.")
        if freq_end <= freq_start:
            raise typer.BadParameter("--end must be greater than --start.")
        return freq_start, freq_end, None
    presets = get_radio_presets(radio)
    resolved_preset = preset or "full"
    if resolved_preset not in presets:
        allowed = ", ".join(sorted(presets))
        raise typer.BadParameter(
            f"Unknown preset '{resolved_preset}'. Available presets: {allowed}"
        )
    start, end = presets[resolved_preset]
    return start, end, resolved_preset
