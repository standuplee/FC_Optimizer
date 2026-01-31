"""Command-line entrypoints for running optimization scenarios."""

from __future__ import annotations

import argparse
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Fuel cell deployment optimizer")
    parser.add_argument(
        "--config",
        type=Path,
        required=True,
        help="Path to a YAML scenario configuration file.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("outputs"),
        help="Directory to store reports and artifacts.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    # Placeholder: wire up loading, optimization, and reporting.
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
