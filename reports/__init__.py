"""
Report generation utilities.

This package provides functions to render case data into human‑readable
HTML or PDF reports. The default implementation uses Jinja2
templates. For PDF generation a third‑party tool such as WeasyPrint
may be used if installed; otherwise HTML output can be converted by
external means.
"""

from .html_report import render_html_report

__all__ = ["render_html_report"]