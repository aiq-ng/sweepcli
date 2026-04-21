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

from sweepcli.analyzers import run_wideband_campaign
from sweepcli.models import ScanResult
from sweepcli.radios import BladeRF, HackRF, RTLSDR, Radio, get_radio_presets, get_radio_profile
from sweepcli.storage import load_case, save_case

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
    profile = get_radio_profile(radio)
    freq_start, freq_end, resolved_preset = _resolve_range(
        radio, preset, freq_start, freq_end
    )
    r: Radio = radio_cls(case_name)
    print(
        f"Running wideband baseline sweep on {radio} from {freq_start} MHz to {freq_end} MHz..."
    )
    try:
        campaign, _ = run_wideband_campaign(
            case_name=case_name,
            radio=r,
            radio_name=radio,
            scan_type="baseline",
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
        scan_type="baseline",
        radio=radio,
        freq_start=freq_start,
        freq_end=freq_end,
        data_path=campaign.combined_data_path,
    )
    case.add_scan(scan, baseline=True)
    case.add_wideband_campaign(campaign, baseline=True)
    save_case(case)
    print(
        "[green]Baseline sweep complete.[/green] "
        f"Saved {len(campaign.chunks)} chunks, {len(campaign.peaks)} peaks, and combined data to "
        f"{campaign.combined_data_path}.\nUse 'sweep quick run' followed by 'sweep targets generate' "
        "to rank follow-up frequencies."
    )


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
