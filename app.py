"""
Entry point for the sweep CLI application.

This module wires together the top‑level Typer application and
subcommand modules located in the ``commands`` package. The CLI is
structured using nested subcommands so that users can easily find
functionality grouped by domain. For example ``sweep init`` creates a
new case, ``sweep baseline`` runs a baseline RF sweep, and
``sweep report`` generates a human‑readable report.

All commands return either Python values or exit codes. Errors are
surfaced to the user via exceptions or Rich messages.
"""

import typer

from sweepcli.commands import (
    init,
    baseline,
    quick,
    inspect as inspect_cmd,
    wifi,
    bluetooth,
    report,
    mark,
    note,
    compare,
    df,
    findings,
    targets,
)


app = typer.Typer(
    help="Sweep CLI – defensive RF sweep assistant.", add_completion=False
)

# Register each subcommand under the root ``app``. Users can run
# ``sweep init`` or ``sweep baseline`` and so on. Note that the
# submodules themselves create their own Typer instances, which allows
# subcommands and options to be encapsulated within each file.
app.add_typer(init.app, name="init", help="Create or list sweep cases.")
app.add_typer(
    baseline.app,
    name="baseline",
    help="Run baseline RF sweep and record the results."
)
app.add_typer(
    quick.app,
    name="quick",
    help="Run a quick sweep to look for differences from the baseline."
)
app.add_typer(
    inspect_cmd.app,
    name="inspect",
    help="Inspect a specific frequency range or single frequency in detail."
)
app.add_typer(
    wifi.app,
    name="wifi",
    help="Inventory Wi‑Fi devices in the room using Kismet or similar tools."
)
app.add_typer(
    bluetooth.app,
    name="bluetooth",
    help="Inventory Bluetooth devices in the room."
)
app.add_typer(
    mark.app,
    name="mark",
    help="Mark objects or features on the room floorplan."
)
app.add_typer(
    note.app,
    name="note",
    help="Attach free‑form notes to the case."
)
app.add_typer(
    compare.app,
    name="compare",
    help="Compare the latest sweep results against a baseline."
)
app.add_typer(
    findings.app,
    name="findings",
    help="Review and manage suspicious findings from analyses."
)
app.add_typer(
    targets.app,
    name="targets",
    help="Generate and review ranked follow-up target frequencies."
)
app.add_typer(
    df.app,
    name="df",
    help="Record manual direction-finding sessions and observations."
)
app.add_typer(
    report.app,
    name="report",
    help="Generate a summary report for the current case."
)


def version_callback(value: bool) -> None:
    """Print the application version and exit.

    This callback is bound to the ``--version`` option. If the option
    is provided it prints the version information then raises
    ``SystemExit`` to stop further processing. Having a custom
    callback allows Rich formatting or other side effects before
    exiting.
    """
    if value:
        import importlib.metadata

        version = importlib.metadata.version("sweepcli") if False else "0.1.0"
        typer.echo(f"Sweep CLI version {version}")
        raise typer.Exit()


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    version: bool = typer.Option(
        None,
        "--version",
        is_eager=True,
        help="Show the application version and exit.",
        callback=version_callback,
    ),
) -> None:
    """Top level callback for the root command.

    If invoked without a subcommand, display the help message. This
    pattern ensures that running ``sweep`` without additional
    arguments prints usage information rather than doing nothing.
    """
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())


if __name__ == "__main__":  # pragma: no cover
    app()
