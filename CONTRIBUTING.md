# Contributing to `starling`

Thank you for helping tighten the CFD benchmark, telemetry definitions, or verification checks.

## Ground Rules

- **Never alter `E-001` retroactively.** `experiments/E-001-concurrency-sweep/` is a frozen record of executed runs under `H-001`. Corrections to telemetry bugs or parsing errors are logged transparently with dates and diffs; design changes belong in a new hypothesis/experiment (`H-002` / `E-002`).
- **Keep raw session logs out of git.** `data/raw/` is gitignored; commit only sanitized, derived tables and reproducible summaries under `data/derived/` or `experiments/`.
- **Separate public and withheld checks honestly.** Staff checks in `targets/cfd-solver/staff/` are withheld from agents during runs, not secret. Do not modify `staff/` assertions without bumping the benchmark version.
- **Report nulls and artefacts plainly.** When a metric is unidentifiable or a curve interpolates too few points, label it as such instead of reporting a fit score as evidence.

## Local Setup & Checks

Prerequisites: Python 3.11+ and `pytest`.

```powershell
pip install -e ".[dev]"
py -m pytest
```

## Pull Requests

1. Open an issue before changing telemetry window metrics (`density`, `flux`, `pressure`, turbulence definitions) or LORO evaluation logic.
2. Add unit or recovery tests under `tests/` for any parsing, metric, or runner change.
3. Note whether the change affects Track A (solver benchmark), Track B (coordination telemetry), or documentation only.

## Licences

By contributing, you agree that code is licensed under the [MIT License](LICENSE) and research prose/protocols under [CC BY 4.0](LICENSE-DOCS).
