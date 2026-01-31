# FC Optimizer

Scaffolding for an optimization toolkit that evaluates the economics of installing fuel cells in buildings. This setup provides a modular layout for data ingestion, techno-economic modeling, scenario configuration, and optimization workflows.

## Layout
- `src/fc_optimizer/` core package
  - `config/` configuration schemas and defaults
  - `data/` data loaders and validation
  - `models/` demand, cost, and asset models
  - `optimization/` optimization problem assembly and solvers
  - `evaluation/` KPIs, economics, and sensitivity analysis
  - `visualization/` reporting and plots
  - `cli.py` entrypoint for running scenarios
- `tests/` unit tests
- `data/` placeholders for raw and processed data
- `notebooks/` for exploratory analysis
- `docs/` for specifications and reports

## Getting started
1. Create a virtualenv with Python 3.10+.
2. Install editable package and dev tools: `pip install -e .[dev]`
3. Add your data into `data/raw/` and describe assumptions in `docs/`.
4. Build your first scenario by implementing modules under `src/fc_optimizer/`.
