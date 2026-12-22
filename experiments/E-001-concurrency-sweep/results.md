# Experiment E-001 Results

- **Status:** Not yet executed (pre-registered template)
- **Hypothesis:** [H-001](../../docs/hypotheses/H-001.md)
- **Protocol:** [protocol.md](protocol.md)

## 1. Run Ledger and Telemetry Completeness

Every executed run is logged here regardless of telemetry completeness. Runs with `is_complete = False` stay visible with their missing streams named.

| Run ID | Workers ($N$) | Complete? | Missing streams | Active windows | Stall windows | Staff pass rate |
| :--- | :---: | :---: | :--- | :---: | :---: | :---: |
| `E-001-N1-R1` | 1 | pending | — | — | — | — |
| `E-001-N1-R2` | 1 | pending | — | — | — | — |
| `E-001-N2-R1` | 2 | pending | — | — | — | — |
| `E-001-N2-R2` | 2 | pending | — | — | — | — |
| `E-001-N4-R1` | 4 | pending | — | — | — | — |
| `E-001-N4-R2` | 4 | pending | — | — | — | — |

## 2. Track B Leave-One-Run-Out Model Comparison

| Model | Parameters | Pooled LORO RMSE | Held-out runs won (of 6) | Verdict against H-001 |
| :--- | :---: | :---: | :---: | :--- |
| `linear_pressure_flow` | 2 | pending | — | pending |
| `closed_queueing_baseline` | 2 | pending | — | baseline |
| `usl_baseline` | 3 | pending | — | baseline |

## 3. Secondary Checks (Turbulence Split and Stall Precursors)

- Textual vs semantic turbulence by concurrency level ($N = 1, 2, 4$): pending execution.
- Lagged shared-file pressure before stall windows ($q = 0$) vs positive-flux windows ($q > 0$): pending execution.
- Density-pressure Pearson correlation $|r|$ across active-flux windows: pending execution.
