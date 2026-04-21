"""
HTML report generation for sweep cases.

This module takes a Case instance and renders it into an HTML
string using the Jinja2 template stored in ``templates/report.html.j2``.
It embeds the floorplan image as a base64 data URI and exports the
timestamp of the rendering. The resulting HTML can be saved to disk
or further processed into PDF.
"""

from __future__ import annotations

import base64
from datetime import datetime
from pathlib import Path
from typing import Optional

import jinja2

from sweepcli.models import Case


def render_html_report(case: Case) -> str:
    """Render the given case into an HTML report.

    Parameters
    ----------
    case:
        The case to render.

    Returns
    -------
    str
        HTML document as a string.
    """
    # Load template environment
    loader = jinja2.PackageLoader("sweepcli", "templates")
    env = jinja2.Environment(loader=loader, autoescape=True)
    template = env.get_template("report.html.j2")

    # Embed floorplan image as data URI if present
    floorplan_data_uri: Optional[str] = None
    if case.floorplan_path:
        path = Path(case.floorplan_path)
        if path.exists():
            with path.open("rb") as f:
                encoded = base64.b64encode(f.read()).decode("ascii")
            ext = path.suffix.lower().lstrip(".")
            floorplan_data_uri = f"data:image/{ext};base64,{encoded}"

    html = template.render(
        case=case,
        now=datetime.utcnow(),
        floorplan_data_uri=floorplan_data_uri,
    )
    return html