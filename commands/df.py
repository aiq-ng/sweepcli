"""
Commands for manual direction-finding workflow management.
"""

from __future__ import annotations

from typing import Optional

import typer
from rich import print
from rich.table import Table

from sweepcli.models import (
    DirectionFindingAssessment,
    DirectionFindingObservation,
    DirectionFindingSession,
    FollowUpTarget,
)
from sweepcli.storage import load_case, save_case

app = typer.Typer(help="Record manual direction-finding sessions and observations.")

SUPPORTED_DF_RADIOS = {"hackrf", "rtlsdr"}


@app.command("start")
def start_session(
    case_name: str = typer.Argument(..., help="Case identifier."),
    frequency: Optional[float] = typer.Argument(
        None,
        help="Frequency in MHz to hunt. Omit when using --target-id.",
    ),
    target_id: Optional[str] = typer.Option(
        None,
        "--target-id",
        help="Stored ranked target id to use instead of a raw frequency.",
    ),
    radio: str = typer.Option(
        "hackrf",
        "--radio",
        "-R",
        help="Radio to use for DF follow-up (hackrf or rtlsdr). bladeRF remains gated until real targeted capture exists.",
    ),
    span: float = typer.Option(
        0.5,
        "--span",
        "-w",
        help="Inspect span in MHz to use during DF confirmation.",
    ),
    duration: int = typer.Option(
        5,
        "--duration",
        "-d",
        help="Inspect duration in seconds to use during DF confirmation.",
    ),
) -> None:
    """Create a direction-finding session linked to a target or frequency."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)

    if radio not in SUPPORTED_DF_RADIOS:
        print(
            "[red]bladeRF direction finding is not yet supported in sweepcli.[/red]\n"
            "Use HackRF or RTL-SDR for now; bladeRF needs real targeted capture before DF can be enabled."
        )
        raise typer.Exit(code=1)
    if (frequency is None and target_id is None) or (frequency is not None and target_id is not None):
        print("[red]Provide either a frequency argument or --target-id, but not both.[/red]")
        raise typer.Exit(code=1)

    linked_target = None
    target_score = None
    if target_id is not None:
        linked_target = _find_target(case, target_id)
        if linked_target is None:
            print(f"[red]Target '{target_id}' not found in case {case_name}.[/red]")
            raise typer.Exit(code=1)
        frequency = linked_target.frequency_mhz
        target_score = linked_target.score

    session = DirectionFindingSession(
        frequency_mhz=float(frequency),
        radio=radio,
        span_mhz=span,
        duration_seconds=duration,
        target_id=linked_target.id if linked_target else None,
        target_score=target_score,
    )
    case.add_df_session(session)
    save_case(case)
    print(
        f"[green]DF session started.[/green] Session id: {session.id}\n"
        f"Frequency: {session.frequency_mhz:.3f} MHz | Radio: {session.radio} | Span: {session.span_mhz:.2f} MHz | Duration: {session.duration_seconds}s\n"
        f"Next step: run 'python -m sweepcli inspect run {case_name} {session.frequency_mhz:.3f} --span {session.span_mhz:.2f} --radio {session.radio} --duration {session.duration_seconds}' and then log observations with 'df log'."
    )


@app.command("log")
def log_observation(
    case_name: str = typer.Argument(..., help="Case identifier."),
    session_id: str = typer.Argument(..., help="DF session id."),
    location: str = typer.Option(..., "--location", help="Operator-defined observation location label."),
    orientation: str = typer.Option(..., "--orientation", help="Facing direction or null/peak orientation note."),
    signal: str = typer.Option(
        ...,
        "--signal",
        help="Signal indication: stronger, weaker, null, intermittent, unchanged.",
    ),
    confidence: int = typer.Option(
        3,
        "--confidence",
        min=1,
        max=5,
        help="Operator confidence from 1 (low) to 5 (high).",
    ),
    note: Optional[str] = typer.Option(None, "--note", help="Optional supporting note."),
    object_id: Optional[str] = typer.Option(
        None,
        "--object-id",
        help="Optional floorplan object id linked to this observation.",
    ),
) -> None:
    """Log one DF observation for an active session."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)

    session = _find_session(case, session_id)
    if session is None:
        print(f"[red]DF session '{session_id}' not found.[/red]")
        raise typer.Exit(code=1)
    if session.status != "active":
        print("[red]Cannot add observations to a concluded DF session.[/red]")
        raise typer.Exit(code=1)
    if signal not in {"stronger", "weaker", "null", "intermittent", "unchanged"}:
        print("[red]Invalid --signal value. Use stronger, weaker, null, intermittent, or unchanged.[/red]")
        raise typer.Exit(code=1)
    if object_id is not None and _find_floorplan_object(case, object_id) is None:
        print(f"[red]Floorplan object '{object_id}' not found.[/red]")
        raise typer.Exit(code=1)

    observation = DirectionFindingObservation(
        location_label=location,
        orientation_note=orientation,
        signal_indication=signal,
        confidence=confidence,
        note=note,
        floorplan_object_id=object_id,
    )
    session.add_observation(observation)
    save_case(case)
    print(
        f"[green]Logged DF observation.[/green] Session {session.id} now has {len(session.observations)} observations."
    )


@app.command("conclude")
def conclude_session(
    case_name: str = typer.Argument(..., help="Case identifier."),
    session_id: str = typer.Argument(..., help="DF session id."),
    probable_source: str = typer.Argument(..., help="Probable source area or object description."),
    confidence: int = typer.Option(
        3,
        "--confidence",
        min=1,
        max=5,
        help="Operator confidence from 1 (low) to 5 (high).",
    ),
    summary: Optional[str] = typer.Option(
        None,
        "--summary",
        help="Optional conservative summary of supporting observations.",
    ),
    object_id: Optional[str] = typer.Option(
        None,
        "--object-id",
        help="Optional linked floorplan object id for the probable source.",
    ),
) -> None:
    """Conclude a DF session with a probable source assessment."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)

    session = _find_session(case, session_id)
    if session is None:
        print(f"[red]DF session '{session_id}' not found.[/red]")
        raise typer.Exit(code=1)
    if session.status == "concluded":
        print("[red]DF session is already concluded.[/red]")
        raise typer.Exit(code=1)
    if object_id is not None and _find_floorplan_object(case, object_id) is None:
        print(f"[red]Floorplan object '{object_id}' not found.[/red]")
        raise typer.Exit(code=1)

    assessment = DirectionFindingAssessment(
        probable_source=probable_source,
        confidence=confidence,
        summary=summary,
        floorplan_object_id=object_id,
    )
    session.conclude(assessment)
    save_case(case)
    print(
        f"[green]DF session concluded.[/green] Session {session.id} probable source: {assessment.probable_source}"
    )


@app.command("list")
def list_sessions(
    case_name: str = typer.Argument(..., help="Case identifier."),
) -> None:
    """List DF sessions recorded for a case."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)

    if not case.df_sessions:
        print("[yellow]No DF sessions recorded for this case.[/yellow]")
        return

    table = Table(title="Direction-Finding Sessions")
    table.add_column("Session ID")
    table.add_column("Frequency (MHz)", justify="right")
    table.add_column("Radio")
    table.add_column("Status")
    table.add_column("Observations", justify="right")
    table.add_column("Probable Source")
    for session in case.df_sessions:
        table.add_row(
            session.id,
            f"{session.frequency_mhz:.3f}",
            session.radio,
            session.status,
            str(len(session.observations)),
            session.assessment.probable_source if session.assessment else "",
        )
    print(table)


@app.command("show")
def show_session(
    case_name: str = typer.Argument(..., help="Case identifier."),
    session_id: str = typer.Argument(..., help="DF session id."),
) -> None:
    """Show one DF session in detail."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)

    session = _find_session(case, session_id)
    if session is None:
        print(f"[red]DF session '{session_id}' not found.[/red]")
        raise typer.Exit(code=1)

    print(f"[bold]DF Session[/bold] {session.id}")
    print(
        f"Frequency: {session.frequency_mhz:.3f} MHz | Radio: {session.radio} | Status: {session.status} | "
        f"Span: {session.span_mhz:.2f} MHz | Duration: {session.duration_seconds}s"
    )
    if session.target_id:
        target_text = f"Target link: {session.target_id}"
        if session.target_score is not None:
            target_text += f" (score {session.target_score:.1f})"
        print(target_text)

    if session.observations:
        table = Table(title="Observations")
        table.add_column("Time")
        table.add_column("Location")
        table.add_column("Orientation")
        table.add_column("Signal")
        table.add_column("Confidence", justify="right")
        table.add_column("Object")
        table.add_column("Note")
        for observation in session.observations:
            linked_object = _find_floorplan_object(case, observation.floorplan_object_id)
            table.add_row(
                observation.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                observation.location_label,
                observation.orientation_note,
                observation.signal_indication,
                str(observation.confidence),
                linked_object.name if linked_object else "",
                observation.note or "",
            )
        print(table)
    else:
        print("No observations recorded yet.")

    if session.assessment:
        linked_object = _find_floorplan_object(case, session.assessment.floorplan_object_id)
        print("[bold]Assessment[/bold]")
        print(
            f"Probable source: {session.assessment.probable_source} | Confidence: {session.assessment.confidence}"
        )
        if linked_object:
            print(f"Linked floorplan object: {linked_object.name}")
        if session.assessment.summary:
            print(session.assessment.summary)


def _find_target(case, target_id: str) -> Optional[FollowUpTarget]:
    """Find a stored follow-up target by id across all target sets."""
    for target_set in reversed(case.target_sets):
        for target in target_set.targets:
            if target.id == target_id:
                return target
    return None


def _find_session(case, session_id: str) -> Optional[DirectionFindingSession]:
    """Find a DF session by id."""
    for session in case.df_sessions:
        if session.id == session_id:
            return session
    return None


def _find_floorplan_object(case, object_id: Optional[str]):
    """Find a floorplan object by id when one is provided."""
    if not object_id:
        return None
    for obj in case.objects:
        if obj.id == object_id:
            return obj
    return None
