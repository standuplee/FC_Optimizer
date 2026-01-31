"""Costing helpers for CAPEX/OPEX and tariffs."""

from __future__ import annotations

from fc_optimizer.config.schema import FuelCellSpec, Tariff


def annual_capex_recovery(spec: FuelCellSpec, capital_recovery_factor: float) -> float:
    """Compute annualized CAPEX using a capital recovery factor."""
    return spec.capacity_kw * spec.capex_per_kw * capital_recovery_factor


def energy_bill(energy_kwh: float, tariff: Tariff) -> float:
    return energy_kwh * tariff.energy_charge


def demand_bill(peak_kw: float, tariff: Tariff) -> float:
    return peak_kw * tariff.demand_charge
