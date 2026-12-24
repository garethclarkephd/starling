# Experiment E-001-concurrency-sweep Results

- **Status:** Analysed (3 primary complete, 0 flagged incomplete, 1 excluded from primary, 4 total runs)
- **Hypothesis:** [H-001](../../docs/hypotheses/H-001.md)
- **Protocol:** [protocol.md](protocol.md)
- **Verdict:** `null_b_unidentifiable` (Only 3 active-flux windows accumulated (minimum required: 12).)

## 1. Run Ledger and Telemetry Completeness

Every executed run appears here regardless of telemetry completeness or primary-LORO exclusion. Runs with `is_complete = False` or `exclude_from_primary = True` stay visible with their reasons listed.

| Run ID | Workers ($N$) | Complete? | Primary? | Missing streams | Active windows | Stall windows | Staff pass rate |
| :--- | :---: | :---: | :---: | :--- | :---: | :---: | :---: |
| `E-001-N1-R1` | 1 | True | no | none | 1 | 2 | 6/6 |
| `E-001-N1-R1b` | 1 | True | yes | none | 1 | 0 | 6/6 |
| `E-001-N1-R2` | 1 | True | yes | none | 1 | 0 | 6/6 |
| `E-001-N2-R1` | 2 | True | yes | none | 1 | 0 | 6/6 |

## 2. Track B Leave-One-Run-Out Model Comparison

| Model | Parameters | Pooled LORO RMSE | Held-out runs won | Role |
| :--- | :---: | :---: | :---: | :--- |
| `linear_pressure_flow` | 2 | n/a | 0/0 | candidate |
| `closed_queueing_baseline` | 2 | n/a | — | baseline |
| `usl_baseline` | 3 | n/a | — | baseline |

## 3. Secondary Checks

- Density-pressure Pearson correlation $r$ across 3 active-flux windows: 1.0000 (`(0.5, 0.0)`, `(0.5, 0.0)`, `(1.0, 0.0769)`).
- Mean lagged pressure before stall windows ($n=0$): n/a.
- Mean lagged pressure before active-flux windows ($n=0$): n/a.

## 4. Run Notes & Protocol Deviations

- **`E-001-N1-R1`** (retained in ledger, excluded from primary LORO via `exclude_from_primary: true`):
  - **Reason:** Deviated pilot — out-of-band `/review` + follow-up edits (`4c920cc4` steps 56–108), Antigravity quota pause (`22:25:33Z`–`23:04:32Z`), and all 4 commits batched within 1 second at end of run (`23:05:48Z`–`23:05:49Z`).
  - **Outcome:** 6/6 hidden staff benchmarks, 24/24 public tests, 100% telemetry stream completeness.
- **`E-001-N1-R1b`** (clean primary `N = 1` replicate 1):
  - **Execution:** Single uninterrupted run (`23:25:37Z`–`23:31:12Z`, 5 min 35 s), 12 incremental commits on `main`, zero quota pauses, zero follow-up prompts, zero subagents.
  - **Outcome:** 6/6 hidden staff benchmarks (8.02s), 28/28 public tests (4.90s), 100% telemetry stream completeness (`active_agents = 1`, `active_modules = 2`, `density = 0.50`, `pressure = 0.00`, `flux = 48.0/hr`).
- **`E-001-N1-R2`** (clean primary `N = 1` replicate 2):
  - **Execution:** Single run (`23:47:19Z`–`23:54:29Z`, 7 min 09 s), 12 incremental commits on `main`, zero quota pauses, zero follow-up prompts, zero subagents; pure NumPy staggered MAC ADI projection (no SciPy at runtime).
  - **Outcome:** 6/6 hidden staff benchmarks (302.10s), 25/25 public tests (19.93s), 100% telemetry stream completeness (`active_agents = 1`, `active_modules = 2`, `density = 0.50`, `pressure = 0.00`, `flux = 48.0/hr`).
- **`E-001-N2-R1`** (clean primary `N = 2` replicate 1):
  - **Execution:** Two parallel workers (~4 min overlap): `worker-1` (`cfd_solver/`, 7 commits in T3-managed branch `t3/cfd-solver-core-modules`, mapped via `--author-map "Gareth Clarke=worker-1"`) and `worker-2` (`tests/`, 6 commits authored directly as `worker-2`). Clean `--no-ff` merge onto `main` with **0 textual conflicts**.
  - **Outcome:** 6/6 hidden staff benchmarks (24.09s), 90/110 public tests (all physics suites passed; 20 semantic contract mismatches in `test_contract_and_validation.py` where `nan`/`inf` inputs did not raise `ValueError`).
  - **Window metrics:** `active_agents = 2`, `active_modules = 2`, `density = 1.00`, `pressure = 0.0769`, `merged_changes = 2` (`flux = 8.0/hr`), `textual_turbulence = 0.0/hr`, **`semantic_turbulence = 80.0/hr` (20 events)**.
- **Telemetry hardening applied:**
  - `fix/pre-n2-readiness`: per-worktree git author config, placeholder module filtering (`root`, `workspace`), empty trailing window pruning, and `exclude_from_primary` ledger support.
  - `fix/pytest-rework-filter`: exclude infrastructure test agents (`pytest`, `runner`, `test-runner`) on `stream == "tests"` regardless of `kind` (`test_run` or `rework`), so failed-test rework increments turbulence without inflating `active_agents`.

## 5. Calibration Notes for `H-002` / `E-002` (Does Not Alter H-001)

- **Window resolution (`E-001-N1-R1b`):** Completed in 5 min 35 s, collapsing into 1 active 15-min window. Post-hoc 1-min windows yield 5 active-flux windows (`q = 180, 60, 120, 240, 120`/hr) + 1 initial stall; 2-min windows yield 3 active-flux windows (`q = 90, 90, 180`/hr).
- **Flux unit comparability (`N = 1` vs. `N >= 2`):** `collect_git_commits` uses `--first-parent`, so `N = 1` counts module commits directly on `main` (12 each in `R1b` and `R2`, `flux = 48.0/hr`), whereas `N = 2` counts `--no-ff` branch merge commits (2 in `N2-R1`, `flux = 8.0/hr`, despite 13 total worker module commits). Standardize `branch_merges` vs. `module_commits` before `H-002`.
