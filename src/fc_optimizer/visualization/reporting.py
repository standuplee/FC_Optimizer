"""Generate simple text reports (stub)."""

from __future__ import annotations

from pathlib import Path

from fc_optimizer.optimization.problem import OptimizationResult


def write_summary(result: OptimizationResult, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / "summary.txt"
    target.write_text(
        f"NPV: {result.npv:.2f}\nLCOE: {result.lcoe:.4f}\nNotes: {result.notes}\n",
        encoding="utf-8",
    )
    return target
