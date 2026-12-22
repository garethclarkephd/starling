# Project Automation Scripts

- `run_experiment.py`: deterministic experiment runner for Starling (`provision`, `worktree-add`, `worktree-remove`, `grade`, `export-session`, `collect`, `analyse`, `finish`).
- `Finish-Run.ps1`: cross-device PowerShell 5.1 wrapper that checks and fast-forwards a clean checkout, copies any `run-junit.xml` from the solver repo, and runs `grade`, `export-session`, `collect`, and `analyse` sequentially via `run_experiment.py finish`.

## Usage (PowerShell 5.1)

```powershell
py scripts/run_experiment.py provision --experiment experiments/E-001-concurrency-sweep --run-id E-001-N2-R1 --dest C:\careergithub\starling-runs\E-001-N2-R1 --workers 2
py scripts/run_experiment.py worktree-add --experiment experiments/E-001-concurrency-sweep --run-id E-001-N2-R1 --repo C:\careergithub\starling-runs\E-001-N2-R1 --dest C:\careergithub\starling-runs\E-001-N2-R1-wt1 --branch worker-1
py scripts/run_experiment.py worktree-remove --experiment experiments/E-001-concurrency-sweep --run-id E-001-N2-R1 --repo C:\careergithub\starling-runs\E-001-N2-R1 --dest C:\careergithub\starling-runs\E-001-N2-R1-wt1 --branch worker-1
.\scripts\Finish-Run.ps1 -RunId E-001-N1-R1 -Repo C:\careergithub\starling-runs\E-001-N1-R1 -Transcript "<transcript.jsonl>" -AgentId worker-1 -WriteResults
```

Pass `-NoSync` to `Finish-Run.ps1` if you want to skip the upstream `git fetch` and `git pull --ff-only` check. `provision` and `worktree-add` refuse any destination inside the `starling` repository so solver git history never mixes with study history. `worktree-add` and `worktree-remove` append `worktree_created` and `worktree_removed` timestamps to `data/raw/<experiment_id>/<run_id>/worktrees.jsonl`, which `collect` ingests automatically. `export-session` auto-detects Claude Code and Antigravity local JSONL transcripts and exports timestamps, tool names, repo-relative file paths, and token counts without copying conversation prose. Raw logs are written to `data/raw/<experiment_id>/<run_id>/` (gitignored); derived window metrics are written to `data/derived/`.
