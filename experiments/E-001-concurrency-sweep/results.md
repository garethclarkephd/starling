# Experiment E-001-concurrency-sweep Results

- **Status:** Analysed (1 primary complete, 0 flagged incomplete, 1 excluded from primary, 2 total runs)
- **Hypothesis:** [H-001](../../docs/hypotheses/H-001.md)
- **Protocol:** [protocol.md](protocol.md)
- **Verdict:** `null_b_unidentifiable` (Only 1 active-flux windows accumulated (minimum required: 12).)

## 1. Run Ledger and Telemetry Completeness

Every executed run appears here regardless of telemetry completeness or primary-LORO exclusion. Runs with `is_complete = False` or `exclude_from_primary = True` stay visible with their reasons listed.

| Run ID | Workers ($N$) | Complete? | Primary? | Missing streams | Active windows | Stall windows | Staff pass rate |
| :--- | :---: | :---: | :---: | :--- | :---: | :---: | :---: |
| `E-001-N1-R1` | 1 | True | no | none | 1 | 2 | 6/6 |
| `E-001-N1-R1b` | 1 | True | yes | none | 1 | 0 | 6/6 |

## 2. Track B Leave-One-Run-Out Model Comparison

| Model | Parameters | Pooled LORO RMSE | Held-out runs won | Role |
| :--- | :---: | :---: | :---: | :--- |
| `linear_pressure_flow` | 2 | n/a | 0/0 | candidate |
| `closed_queueing_baseline` | 2 | n/a | — | baseline |
| `usl_baseline` | 3 | n/a | — | baseline |

## 3. Secondary Checks

- Density-pressure Pearson correlation $r$ across 1 active-flux windows: n/a.
- Mean lagged pressure before stall windows ($n=0$): n/a.
- Mean lagged pressure before active-flux windows ($n=0$): n/a.

## 4. Run Notes & Protocol Deviations

- **`E-001-N1-R1`** (retained in ledger, excluded from primary LORO via `exclude_from_primary: true`):
  - **Reason:** Deviated pilot — out-of-band `/review` + follow-up edits (`4c920cc4` steps 56–108), Antigravity quota pause (`22:25:33Z`–`23:04:32Z`), and all 4 commits batched within 1 second at end of run (`23:05:48Z`–`23:05:49Z`).
  - **Outcome:** 6/6 hidden staff benchmarks, 24/24 public tests, 100% telemetry stream completeness.
- **`E-001-N1-R1b`** (clean primary `N = 1` replicate 1):
  - **Execution:** Single uninterrupted run (`23:25:37Z`–`23:31:12Z`, 5 min 35 s), 12 incremental commits on `main`, zero quota pauses, zero follow-up prompts, zero subagents.
  - **Outcome:** 6/6 hidden staff benchmarks, 28/28 public tests, 100% telemetry stream completeness (`active_agents = 1`, `active_modules = 2`, `density = 0.50`, `pressure = 0.00`, `flux = 48.0/hr`).
- **Pre-`N = 2` telemetry hardening applied (`fix/pre-n2-readiness`):**
  - `worktree-add` sets per-worktree `user.name` / `user.email` to `agent_id` (`extensions.worktreeConfig=true`).
  - Placeholder modules (`root`, `workspace`) ignored when computing `active_modules` / `density` (when code modules exist).
  - Empty post-run trailing windows (0 active agents, 0 commits, 0 conflicts/rework) skipped in `slice_run_windows`.
  - `run_meta.json` supports `exclude_from_primary` + `exclusion_reason` while keeping excluded runs visible in the ledger.

## 5. Exploratory Window-Resolution Note (Post-Hoc; Does Not Alter H-001)

`E-001-N1-R1b` completed in 5 min 35 s, so the pre-registered 15-min window (`window_hours = 0.25`) collapses the entire run into 1 active-flux window. For planning `H-002` / `E-002` (not changing `H-001`):

- **1-min windows:** 5 active-flux windows (`q = 180, 60, 120, 240, 120` commits/hr) + 1 initial stall window (`q = 0`).
- **2-min windows:** 3 active-flux windows (`q = 90, 90, 180` commits/hr).
