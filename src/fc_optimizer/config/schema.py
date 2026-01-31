"""Scenario configuration schema for fuel cell deployments."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class Tariff(BaseModel):
    demand_charge: float = Field(..., description="USD/kW peak demand charge.")
    energy_charge: float = Field(..., description="USD/kWh volumetric charge.")
    export_rate: float = Field(0.0, description="USD/kWh compensation for exports.")


class FuelCellSpec(BaseModel):
    capacity_kw: float = Field(..., description="Rated electric capacity in kW.")
    heat_recovery_efficiency: float = Field(0.5, description="Fraction of heat captured.")
    electrical_efficiency: float = Field(0.5, description="Fraction of fuel converted to electricity.")
    capex_per_kw: float = Field(..., description="Installed CAPEX in USD/kW.")
    opex_per_kwh: float = Field(0.01, description="Variable OPEX in USD/kWh generated.")
    lifetime_years: int = Field(15, description="Economic life in years.")


class LoadProfile(BaseModel):
    name: str
    path: Path = Field(..., description="CSV path with time-series load data.")
    column: str = Field("load_kw", description="Column name for electric load.")
    timezone: str = Field("UTC", description="Timezone of the load profile.")


class Scenario(BaseModel):
    name: str
    load: LoadProfile
    fuel_cell: FuelCellSpec
    tariff: Tariff
    analysis_horizon_years: int = Field(20, description="Years for NPV analysis.")
    discount_rate: float = Field(0.07, description="Discount rate for NPV.")
    solver: Literal["linear", "milp"] = Field("linear", description="Optimization mode.")
