"""Helpers for loading input time-series data."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def load_timeseries(csv_path: Path, column: str, timezone: str = "UTC") -> pd.Series:
    """Load a time-indexed series from CSV with a `timestamp` column."""
    df = pd.read_csv(csv_path, parse_dates=["timestamp"])
    df = df.set_index("timestamp").sort_index()
    if timezone:
        df.index = df.index.tz_localize(timezone, nonexistent="shift_forward", ambiguous="NaT")
    return df[column]
