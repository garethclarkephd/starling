# Experiment E-001 Protocol: Concurrency Sweep (1, 2, and 4 Workers)

- **Experiment ID:** `E-001-concurrency-sweep`
- **Hypothesis:** [H-001](../../docs/hypotheses/H-001.md) (pre-registered before execution)
- **Status:** Three of six matrix cells have a clean primary run; three replacement runs are declared below
- **Configuration:** [config.json](config.json)

## 1. Run Matrix

`E-001` executes six isolated Track A builds across three concurrency levels (`N = 1`, `N = 2`, `N = 4` active coding workers), with two replicates per level (`R1` and `R2`):

| Run ID | Workers ($N$) | Replicate | Coordination topology |
| :--- | :---: | :---: | :--- |
| `E-001-N1-R1` | 1 | 1 | Single interactive worker in one repo |
| `E-001-N1-R2` | 1 | 2 | Single interactive worker in one repo |
| `E-001-N2-R1` | 2 | 1 | Coordinator + 2 linked-worktree workers |
| `E-001-N2-R2` | 2 | 2 | Coordinator + 2 linked-worktree workers |
| `E-001-N4-R1` | 4 | 1 | Coordinator + 4 linked-worktree workers |
| `E-001-N4-R2` | 4 | 2 | Coordinator + 4 linked-worktree workers |

Replacement runs keep the matrix cell and add a `b` suffix. `E-001-N1-R1b` replaces the deviated pilot `E-001-N1-R1`. `E-001-N2-R2b`, `E-001-N4-R1b` and `E-001-N4-R2b` (declared 2026-12-24, before launch) replace three runs whose workers were resumed with a second prompt after a quota failure. Replaced runs stay in the ledger. Runs execute one at a time.

All six runs operate under the subscription-only rule: interactive sessions, subagents, or scheduled routines only. Metered LLM API calls are forbidden.

## 2. Step-by-Step Per-Run Procedure

All four non-swarm stages are scripted in `scripts/run_experiment.py`:

1. **Provision a fresh isolated solver repository:**
   - Run `py scripts/run_experiment.py provision --experiment experiments/E-001-concurrency-sweep --run-id <run_id> --dest <path-outside-starling> --workers <N>`.
   - The provisioner refuses destinations inside `starling`, copies only `targets/cfd-solver/starter/` (never `staff/`), initialises git with a seed commit, and creates `data/raw/E-001/<run_id>/{sessions,junit}`.
2. **Execute the Track A build:**
   - Assign the task specification in `README.md` (`targets/cfd-solver/starter/README.md`) to the configured worker count $N$.
   - For $N \ge 2$, each worker edits in its own linked git worktree branched from `main` and integrates changes back through `main`.
   - Record raw worker session logs and worktree lifecycle events under `data/raw/E-001/<run_id>/` inside `starling` (gitignored).
   - Cap each run at a wall-clock budget of 90 minutes (or earlier completion once all public tests pass and the coordinator stops).
3. **Run external hidden staff grading:**
   - Run `py scripts/run_experiment.py grade --experiment experiments/E-001-concurrency-sweep --run-id <run_id> --repo <path-outside-starling> --allow-failures`.
   - Also place any in-run public `pytest --junitxml` reports under `data/raw/E-001/<run_id>/junit/`.
4. **Collect and validate telemetry:**
   - Run `py scripts/run_experiment.py collect --experiment experiments/E-001-concurrency-sweep --run-id <run_id> --repo <path-outside-starling>`.
   - Inspect `data/raw/E-001/<run_id>/completeness.json`. Never drop an incomplete run from the ledger.
5. **Compute derived tables and fit Track B models:**
   - Run `py scripts/run_experiment.py analyse --experiment experiments/E-001-concurrency-sweep --write-results`.
   - This writes derived 15-minute windows to `data/derived/E-001-windows.jsonl`, runs leave-one-run-out cross-validation comparing `linear_pressure_flow`, `closed_queueing_baseline`, and `usl_baseline`, and updates [results.md](results.md).

## 3. Contamination and Hygiene Checklist

- Confirm `git status` in `starling` shows no solver source files or raw logs staged.
- Confirm `data/raw/E-001/` remains untracked by git.
- Confirm each run used identical starter commit content (`targets/cfd-solver/starter/`) and identical staff grading commit hash.
