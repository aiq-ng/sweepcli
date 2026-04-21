"""
Command to generate reports for sweep cases.

This command renders the case data into an HTML report using the
templating system. Optionally it can attempt to convert the HTML to
PDF using WeasyPrint if available. Generated reports are saved in
the case directory as artifacts.
"""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Optional

import typer
from rich import print

from sweepcli.storage import load_case, save_artifact
from sweepcli.reports import render_html_report

app = typer.Typer(help="Generate reports for cases.")


@app.command("generate")
def generate_report(
    case_name: str = typer.Argument(..., help="Case identifier."),
    pdf: bool = typer.Option(
        False,
        "--pdf",
        help="Generate a PDF instead of HTML (requires weasyprint).",
    ),
) -> None:
    """Render a report for the given case."""
    try:
        case = load_case(case_name)
    except FileNotFoundError:
        print(f"[red]Case '{case_name}' not found.[/red]")
        raise typer.Exit(code=1)
    html = render_html_report(case)
    # Save HTML as artifact
    html_bytes = html.encode("utf-8")
    report_name = f"report_{case_name}_{Path(case_name).name}.html"
    html_path = save_artifact(case_name, report_name, html_bytes)
    print(f"[green]HTML report saved to {html_path.name}.[/green]")
    if pdf:
        try:
            weasyprint = importlib.import_module("weasyprint")
        except ImportError:
            print(
                "[yellow]WeasyPrint is not installed; cannot generate PDF.\n"
                "Install weasyprint via pip to enable PDF output.[/yellow]"
            )
            return
        pdf_name = report_name.replace(".html", ".pdf")
        pdf_path = html_path.with_suffix(".pdf")
        weasyprint.HTML(string=html).write_pdf(str(pdf_path))
        print(f"[green]PDF report saved to {pdf_path.name}.[/green]")