"""
Commands for inventorying Wi‑Fi networks using system tools.

This module attempts to discover nearby Wi‑Fi access points using
available command line utilities. It prefers NetworkManager's
``nmcli`` but will fall back to ``iwlist`` if necessary. When no
scanning utilities are found the command issues a warning and
produces no results.
"""

from __future__ import annotations

import csv
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import typer
from rich import print
from rich.table import Table

from sweepcli.storage import load_case, save_case, save_artifact

app = typer.Typer(help="Inventory nearby Wi‑Fi networks.")


def _scan_nmcli() -> List[dict]:
    """Scan Wi‑Fi networks using nmcli.

    Returns a list of dicts with keys: ssid, signal, bssid, security.
    """
    cmd = [
        "nmcli",
        "-t",
        "-f",
        "SSID,SIGNAL,BSSID,SECURITY",
        "device",
        "wifi",
        "list",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())
    networks: List[dict] = []
    for line in result.stdout.strip().splitlines():
        # Fields separated by ':' in the order of the -f specification
        parts = line.split(":")
        if len(parts) < 4:
            continue
        ssid, signal, bssid, security = parts[:4]
        networks.append(
            {
                "ssid": ssid or "<hidden>",
                "signal": int(signal) if signal.isdigit() else None,
                "bssid": bssid,
                "security": security or "",
            }
        )
    return networks


def _scan_iwlist(interface: str = "wlan0") -> List[dict]:
    """Scan Wi‑Fi networks using iwlist."""
    cmd = ["iwlist", interface, "scan"]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())
    networks: List[dict] = []
    cell = {}
    for line in result.stdout.splitlines():
        line = line.strip()
        if line.startswith("Cell"):
            if cell:
                networks.append(cell)
            cell = {}
            parts = line.split()
            if len(parts) >= 5:
                cell["bssid"] = parts[4]
        elif "ESSID:" in line:
            ssid = line.split(":")[1].strip().strip('"')
            cell["ssid"] = ssid
        elif "Quality=" in line and "Signal level=" in line:
            parts = line.split()
            for p in parts:
                if p.startswith("Signal"):  # e.g. Signal level=-45 dBm
                    try:
                        level = int(p.split("=")[1].split()[0])
                        cell["signal"] = level
                    except ValueError:
                        pass
        elif "Encryption key:" in line:
            value = line.split(":")[1].strip()
            cell["security"] = "on" if value == "on" else "off"
    if cell:
        networks.append(cell)
    return networks


@app.command("scan")
def scan_wifi(
    case_name: str = typer.Argument(..., help="Case identifier."),
) -> None:
    """Scan for nearby Wi‑Fi networks and attach the result to the case."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)
    networks: List[dict] = []
    error: Optional[str] = None
    if shutil.which("nmcli"):
        try:
            networks = _scan_nmcli()
        except Exception as exc:
            error = str(exc)
    elif shutil.which("iwlist"):
        try:
            networks = _scan_iwlist()
        except Exception as exc:
            error = str(exc)
    else:
        error = "No Wi‑Fi scanning utility (nmcli or iwlist) available."
    if error:
        print(f"[yellow]Wi‑Fi scan failed: {error}[/yellow]")
        return
    # Print results
    if not networks:
        print("[yellow]No Wi‑Fi networks detected.[/yellow]")
    else:
        table = Table(title="Wi‑Fi Networks")
        table.add_column("SSID")
        table.add_column("Signal (dBm)", justify="right")
        table.add_column("BSSID")
        table.add_column("Security")
        for n in sorted(networks, key=lambda x: x.get("signal", 0), reverse=True):
            table.add_row(
                n.get("ssid", ""),
                str(n.get("signal", "")),
                n.get("bssid", ""),
                n.get("security", ""),
            )
        print(table)
    # Save results as CSV artifact
    if networks:
        csv_lines = ["ssid,signal,bssid,security\n"]
        for n in networks:
            csv_lines.append(
                f"{n.get('ssid','')},{n.get('signal','')},{n.get('bssid','')},{n.get('security','')}\n"
            )
        csv_bytes = "".join(csv_lines).encode("utf-8")
        timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        file_name = f"wifi_scan_{timestamp}.csv"
        path = save_artifact(case_name, file_name, csv_bytes)
        # Append note to case with summary
        case.notes.append(
            f"Wi‑Fi scan on {timestamp}: {len(networks)} networks detected. Saved to {path.name}."
        )
        save_case(case)
        print(f"[green]Wi‑Fi scan results saved to {path.name} and noted in case.[/green]")