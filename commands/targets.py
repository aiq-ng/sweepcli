"""
Commands for generating and reviewing ranked follow-up frequencies.
"""

from __future__ import annotations

import typer
from rich import print
from rich.table import Table

from sweepcli.analyzers import DEFAULT_TARGET_LIMIT, build_target_set
from sweepcli.storage import load_case, save_case

app = typer.Typer(help="Generate and review ranked follow-up targets.")


@app.command("generate")
def generate_targets(
    case_name: str = typer.Argument(..., help="Case identifier."),
    baseline_campaign_id: str = typer.Option(
        None,
        "--baseline-id",
        help="Wideband baseline campaign id to compare against. Defaults to latest.",
    ),
    source_campaign_id: str = typer.Option(
        None,
        "--campaign-id",
        help="Wideband comparison campaign id to rank. Defaults to latest non-baseline campaign.",
    ),
    top: int = typer.Option(
        DEFAULT_TARGET_LIMIT,
        "--top",
        min=1,
        help="Maximum number of targets to persist and display.",
    ),
    min_score: float = typer.Option(
        0.0,
        "--min-score",
        help="Only keep targets at or above this score.",
    ),
) -> None:
    """Generate ranked follow-up targets from wideband campaigns."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)

    if not case.wideband_baselines:
        print("[yellow]No wideband baseline campaigns available.[/yellow]")
        raise typer.Exit(code=1)
    if not case.wideband_scans:
        print("[yellow]No wideband comparison campaigns available.[/yellow]")
        raise typer.Exit(code=1)

    baseline_campaign = _find_item(case.wideband_baselines, baseline_campaign_id)
    source_campaign = _find_item(case.wideband_scans, source_campaign_id)
    if baseline_campaign is None:
        print(f"[red]Baseline campaign '{baseline_campaign_id}' not found.[/red]")
        raise typer.Exit(code=1)
    if source_campaign is None:
        print(f"[red]Comparison campaign '{source_campaign_id}' not found.[/red]")
        raise typer.Exit(code=1)

    target_set = build_target_set(
        case_name,
        baseline_campaign=baseline_campaign,
        source_campaign=source_campaign,
        min_score=min_score,
        max_targets=top,
    )
    case.add_target_set(target_set)
    save_case(case)

    print(
        f"[green]Generated {len(target_set.targets)} follow-up targets.[/green] "
        f"Saved summary to {target_set.target_summary_path}."
    )
    _print_target_table(target_set.targets, top=top, min_score=min_score)


@app.command("list")
def list_targets(
    case_name: str = typer.Argument(..., help="Case identifier."),
    target_set_id: str = typer.Option(
        None,
        "--target-set-id",
        help="Target set id to display. Defaults to latest.",
    ),
    top: int = typer.Option(
        DEFAULT_TARGET_LIMIT,
        "--top",
        min=1,
        help="Maximum number of targets to display.",
    ),
    min_score: float = typer.Option(
        0.0,
        "--min-score",
        help="Only show targets at or above this score.",
    ),
) -> None:
    """List persisted follow-up targets without recomputing them."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)

    if not case.target_sets:
        print("[yellow]No target sets available for this case.[/yellow]")
        raise typer.Exit(code=1)

    target_set = _find_item(case.target_sets, target_set_id)
    if target_set is None:
        print(f"[red]Target set '{target_set_id}' not found.[/red]")
        raise typer.Exit(code=1)

    _print_target_table(target_set.targets, top=top, min_score=min_score)


def _find_item(items, item_id):
    """Return the selected item or the latest one when no id is supplied."""
    if item_id is None:
        return items[-1]
    for item in items:
        if item.id == item_id:
            return item
    return None


def _print_target_table(targets, top: int, min_score: float) -> None:
    """Render follow-up targets in a terminal table."""
    filtered = [target for target in targets if target.score >= min_score][:top]
    if not filtered:
        print("[yellow]No targets matched the requested filters.[/yellow]")
        return
    table = Table(title="Priority Follow-Up Targets")
    table.add_column("Freq (MHz)", justify="right")
    table.add_column("Score", justify="right")
    table.add_column("Delta", justify="right")
    table.add_column("Baseline")
    table.add_column("Inspect Span", justify="right")
    table.add_column("Reason")
    for target in filtered:
        delta_text = "n/a" if target.delta_power_db is None else f"{target.delta_power_db:.1f} dB"
        table.add_row(
            f"{target.frequency_mhz:.3f}",
            f"{target.score:.1f}",
            delta_text,
            "Yes" if target.present_in_baseline else "No",
            f"{target.recommended_inspect_span_mhz:.2f} MHz",
            target.reason,
        )
    print(table)
