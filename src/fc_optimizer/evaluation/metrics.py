"""Economic metrics utilities."""

from __future__ import annotations

from math import pow


def capital_recovery_factor(discount_rate: float, life_years: int) -> float:
    """Compute CRF for annualizing capital costs."""
    r = discount_rate
    n = life_years
    if n <= 0:
        raise ValueError("life_years must be positive")
    return (r * pow(1 + r, n)) / (pow(1 + r, n) - 1)
