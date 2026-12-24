# Experiment E-001-concurrency-sweep Results

- **Status:** Analysed (3 primary complete, 0 flagged incomplete, 4 excluded from primary, 7 total runs)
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
| `E-001-N2-R2` | 2 | True | no | none | 1 | 2 | 6/6 |
| `E-001-N4-R1` | 4 | True | no | none | 1 | 2 | 6/6 |
| `E-001-N4-R2` | 4 | True | no | none | 1 | 2 | 6/6 |

## 2. Track B Leave-One-Run-Out Model Comparison

| Model | Parameters | Pooled LORO RMSE | Held-out runs won | Role |
| :--- | :---: | :---: | :---: | :--- |
| `linear_pressure_flow` | 2 | n/a | 0/0 | candidate |
| `closed_queueing_baseline` | 2 | n/a | — | baseline |
| `usl_baseline` | 3 | n/a | — | baseline |

## 3. Secondary Checks

- Density-pressure Pearson correlation $r$ across 3 active-flux windows: 1.0000 (`(0.5, 0.0)`, `(0.5, 0.0)`, `(1.0, 0.3333)`).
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
  - **Window metrics:** `active_agents = 2`, `active_modules = 2`, `density = 1.00`, `pressure = 0.3333` (corrected 2026-12-24 from 0.0769), `merged_changes = 2` (`flux = 8.0/hr`), `textual_turbulence = 0.0/hr`, **`semantic_turbulence = 80.0/hr` (20 events)**.
- **`E-001-N2-R2`, `E-001-N4-R1`, `E-001-N4-R2`** (retained in ledger, excluded from primary LORO via `exclude_from_primary: true`; exclusion recorded before grading):
  - **Follow-up prompt:** The first launch hit the account quota at about `01:27Z`, before any worker made a change. Each of the ten workers then received one extra prompt, "Continue where you left off.", between `07:29Z` and `07:31Z`. The protocol allows only the original prompt.
  - **Shared host:** All three runs executed at the same time, so ten workers shared one machine and one subscription account. Earlier runs executed alone.
  - **Late integration:** Workers finished between `07:32Z` and `07:42Z`. The coordinator merged at `08:08Z` with real timestamps. The merges therefore fall in a later window than the work, which leaves the work window as a stall. The other stall window in each run holds only the `00:28Z` worktree creation. Neither stall shows a coordination breakdown.
  - **Integration:** 0 textual conflicts across 10 `--no-ff` merges.

| Run ID | Work period (UTC) | Worker commits | Public tests | Staff checks | Pressure in work window |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `E-001-N2-R2` | `07:30`–`07:42` | 12 | 78/78 | 6/6 (154.33s) | 0.3667 |
| `E-001-N4-R1` | `07:29`–`07:34` | 11 | 105/106 | 6/6 (23.60s) | 0.6176 |
| `E-001-N4-R2` | `07:29`–`07:33` | 11 | 87/88 | 6/6 (24.31s) | 0.5833 |

  - **Semantic rework:** The single public failure in each `N = 4` run is the same contract mismatch: the tests expect `solve_taylor_green(nu=0.0)` to raise `ValueError`, and the solver accepts it. The solver and the tests had different authors.
  - **Grading load:** Public and staff suites for the three runs ran in parallel with two BLAS threads each, so their durations are not comparable with earlier runs.
- **Sensitivity (exploratory):** Including these three runs in the primary set gives 6 active-flux windows, still below the minimum of 12. The verdict stays `null_b_unidentifiable`.
- **Replacement runs (declared 2026-12-24, before launch):** `E-001-N2-R2b`, `E-001-N4-R1b` and `E-001-N4-R2b` replace the three resumed runs in the primary analysis. They use the same starter, prompts, model and window rules, run one at a time, and give each worker a single prompt. They enter the primary set whatever their results, unless a protocol deviation is recorded before grading. The resumed runs stay in this ledger.
- **Telemetry hardening applied:**
  - `fix/pre-n2-readiness`: per-worktree git author config, placeholder module filtering (`root`, `workspace`), empty trailing window pruning, and `exclude_from_primary` ledger support.
  - `fix/pytest-rework-filter`: exclude infrastructure test agents (`pytest`, `runner`, `test-runner`) on `stream == "tests"` regardless of `kind` (`test_run` or `rework`), so failed-test rework increments turbulence without inflating `active_agents`.

## 5. Calibration Notes for `H-002` / `E-002` (Does Not Alter H-001)

- **Window resolution (`E-001-N1-R1b`):** Completed in 5 min 35 s, collapsing into 1 active 15-min window. Post-hoc 1-min windows yield 5 active-flux windows (`q = 180, 60, 120, 240, 120`/hr) + 1 initial stall; 2-min windows yield 3 active-flux windows (`q = 90, 90, 180`/hr).
- **Pressure counts reads, not only edits:** `H-001` defines pressure over paths *edited* by two or more agents, but `compute_window_metrics` counts every file touch, including reads. In all four multi-worker runs, no file was written by more than one worker. Counting writes and edits only, session pressure is 0 in each. The non-zero values come from workers reading the same five starter files (`README.md`, `pyproject.toml`, `cfd_solver/__init__.py`, `cfd_solver/api.py`, `tests/test_smoke.py`).
- **Correction, 2026-12-24 (`E-001-N2-R1` pressure):** The value first recorded was 0.0769; the corrected value is 0.3333. `worker-1` ran in a T3-managed worktree outside the repository path used at export, so its session events carried no file paths. The transcript was exported again with the correct path and the telemetry collected again. Only file paths and modules changed across the 104 events. Density, flux, turbulence and the verdict are unchanged.
- **Task split removes the contention under test:** Workers own separate files, so shared-file edits cannot arise. `E-002` needs overlapping ownership if it is to test pressure.
- **Flux unit comparability (`N = 1` vs. `N >= 2`):** `collect_git_commits` uses `--first-parent`, so `N = 1` counts module commits directly on `main` (12 each in `R1b` and `R2`, `flux = 48.0/hr`), whereas `N = 2` counts `--no-ff` branch merge commits (2 in `N2-R1`, `flux = 8.0/hr`, despite 13 total worker module commits). Standardize `branch_merges` vs. `module_commits` before `H-002`.
