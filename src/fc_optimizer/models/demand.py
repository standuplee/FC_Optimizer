"""Demand-side modeling utilities."""

from __future__ import annotations

import pandas as pd


def annual_energy(series_kw: pd.Series) -> float:
    """Return annual energy in MWh from kW time series with hourly resolution."""
    return float(series_kw.sum() / 1000)
