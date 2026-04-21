"""
Commands for inventorying nearby Bluetooth devices.

This module uses available command line utilities to scan for
Bluetooth devices. It prefers ``hcitool scan`` but falls back to
``bluetoothctl devices`` which only lists known devices. When no
utilities are available a warning is displayed.
"""

from __future__ import annotations

import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import typer
from rich import print
from rich.table import Table

from sweepcli.storage import load_case, save_case, save_artifact

app = typer.Typer(help="Inventory nearby Bluetooth devices.")


def _scan_hcitool() -> List[dict]:
    """Scan Bluetooth devices using hcitool scan."""
    cmd = ["hcitool", "scan"]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())
    lines = result.stdout.strip().splitlines()
    devices: List[dict] = []
    for line in lines[1:]:  # skip the "Scanning ..." line
        parts = line.strip().split(None, 1)
        if len(parts) == 2:
            addr, name = parts
            devices.append({"address": addr, "name": name})
    return devices


def _scan_bluetoothctl() -> List[dict]:
    """List devices using bluetoothctl devices. This does not scan."""
    cmd = ["bluetoothctl", "devices"]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())
    devices: List[dict] = []
    for line in result.stdout.strip().splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) >= 3:
            _, addr, name = parts
            devices.append({"address": addr, "name": name})
    return devices


@app.command("scan")
def scan_bluetooth(
    case_name: str = typer.Argument(..., help="Case identifier."),
) -> None:
    """Scan for Bluetooth devices and attach the result to the case."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)
    devices: List[dict] = []
    error: Optional[str] = None
    if shutil.which("hcitool"):
        try:
            devices = _scan_hcitool()
        except Exception as exc:
            error = str(exc)
    elif shutil.which("bluetoothctl"):
        try:
            devices = _scan_bluetoothctl()
        except Exception as exc:
            error = str(exc)
    else:
        error = "No Bluetooth scanning utility (hcitool or bluetoothctl) available."
    if error:
        print(f"[yellow]Bluetooth scan failed: {error}[/yellow]")
        return
    if not devices:
        print("[yellow]No Bluetooth devices detected.[/yellow]")
    else:
        table = Table(title="Bluetooth Devices")
        table.add_column("Address")
        table.add_column("Name")
        for d in devices:
            table.add_row(d.get("address", ""), d.get("name", ""))
        print(table)
    # Save results to CSV artifact
    if devices:
        csv_lines = ["address,name\n"]
        for d in devices:
            csv_lines.append(f"{d.get('address','')},{d.get('name','')}\n")
        csv_bytes = "".join(csv_lines).encode("utf-8")
        timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        file_name = f"bluetooth_scan_{timestamp}.csv"
        path = save_artifact(case_name, file_name, csv_bytes)
        case.notes.append(
            f"Bluetooth scan on {timestamp}: {len(devices)} devices detected. Saved to {path.name}."
        )
        save_case(case)
        print(
            f"[green]Bluetooth scan results saved to {path.name} and noted in case.[/green]"
        )