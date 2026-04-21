"""
Entry point for python -m sweepcli.

Running ``python -m sweepcli`` executes the Typer app defined in
``sweepcli.app``. See the README for usage details.
"""

from .app import app


def main() -> None:
    app()


if __name__ == "__main__":  # pragma: no cover
    main()