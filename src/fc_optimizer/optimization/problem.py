"""Placeholder optimization problem builder."""

from __future__ import annotations

from dataclasses import dataclass

from fc_optimizer.config.schema import Scenario


@dataclass
class OptimizationResult:
    npv: float
    lcoe: float
    notes: str


def solve(scenario: Scenario) -> OptimizationResult:
    """Solve the deployment optimization (stub)."""
    # TODO: implement optimization logic.
    return OptimizationResult(npv=0.0, lcoe=0.0, notes="Stub solution")
