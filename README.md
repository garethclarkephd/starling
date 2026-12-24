# Starling

Starling couples a multi-agent software build benchmark (**Track A**) with quantitative modelling of coding-swarm coordination (**Track B**). Coding agents build a 2D incompressible computational fluid dynamics (CFD) solver verified against analytical and published solutions, while telemetry from those same runs tests whether shared-file contention ("pressure") predicts throughput better than density-only queueing baselines.

![Visual abstract](docs/figures/visual-abstract.svg)

**[Open interactive visual abstract →](https://garethclarkephd.github.io/garethclarkephd/visuals/starling/interactive.html)**

## Background

Multi-agent coding systems show wide swings in performance depending on task structure and coordination overhead ([Kim et al., 2025/2026](https://arxiv.org/abs/2512.08296); [Li et al., 2026](https://arxiv.org/abs/2606.00655)). Asynchronous worktree workflows improve completion on software benchmarks ([Geng & Neubig, 2026](https://arxiv.org/abs/2603.21489)), yet merge conflicts remain common in parallel AI pull requests ([Ogenrwot & Businge, 2026](https://arxiv.org/abs/2604.03551)), and conflict-free synchronisation still leaves semantic defects ([Pugachev, 2025](https://arxiv.org/abs/2510.18893)). Queueing schedulers offer one baseline ([Carbowitz & Kumar, 2026](https://arxiv.org/abs/2606.03115)), while Gunther's Universal Scalability Law (USL) models throughput as a rational function of concurrency, contention, and coherency delay ([Gunther, 2008](https://arxiv.org/abs/0808.1431)).

On the domain side, CFD benchmarks for LLMs evaluate executability, solution accuracy, and numerical convergence ([Somasekharan et al., 2025/2026](https://arxiv.org/abs/2509.20374)), and multi-agent workflows have been applied to immersed-boundary 3D sphere flows ([Xu et al., 2025](https://arxiv.org/abs/2507.23693)).

## Motivation

Evaluating coding swarms on synthetic tasks with weak tests lets brittle code pass as progress. Meanwhile, analogies between software teams and fluid flow usually stay metaphorical because nobody defines measurable variables or tests them against a plain queueing model. A 2D Navier-Stokes solver fixes both gaps: exact physics checks catch broken numerical solvers, and the git history, session events, and `pytest` logs generated during each build supply Track B telemetry at zero extra run cost.

## Pre-Registered Hypothesis (`H-001`)

Committed before any `E-001` run executed ([`docs/hypotheses/H-001.md`](docs/hypotheses/H-001.md)):

- **H-001:** Across worker counts `N ∈ {1, 2, 4}`, a linear flow model incorporating shared-file contention (`pressure`) predicts held-out active-window merge throughput (`flux`) better than density-only queueing baselines (`closed_queueing_baseline` and Gunther's `usl_baseline`).
- **Secondary check:** Separate `textual_turbulence` (git merge conflicts/hr) from `semantic_turbulence` (test-detected rework/hr) to test whether worktree isolation merely converts merge conflicts into semantic contract mismatches.

## Falsification Strategy

Evaluation uses leave-one-run-out (LORO) cross-validation across complete primary runs (all three telemetry streams—`git`, `session`, `tests`—present; incomplete or deviated runs stay visible in the ledger and are excluded from primary totals):

- **Positive support:** `linear_pressure_flow` lowers pooled LORO RMSE by at least 10% versus *both* baselines and wins on at least 4 of 6 held-out runs.
- **Null outcome A (negative result):** Either density-only baseline matches or beats `linear_pressure_flow` within 10%. Published as a negative result.
- **Null outcome B (unidentifiable / collinear):** `|r(density, pressure)| > 0.90` or fewer than 12 active-flux windows accumulate. Reported as inconclusive; fixes belong in `H-002` / `E-002`, never as retroactive edits to `H-001`.

## Methodology

- **Track A (`targets/cfd-solver/`):** Each run provisions a fresh repository from `starter/` (API contract + brief). Agents implement a 2D incompressible CFD solver and write their own public tests. After the run closes, `staff/` checks run externally against Poiseuille flow, Taylor-Green vortex convergence, and Ghia et al. (1982) lid-driven cavity profiles ([`doi:10.1016/0021-9991(82)90058-4`](https://doi.org/10.1016/0021-9991(82)90058-4), cross-referenced with Botella & Peyret 1998 [`doi:10.1016/S0045-7930(98)00002-4`](https://doi.org/10.1016/S0045-7930(98)00002-4)). "Hidden" means **withheld from the agent during the run, not secret**—the staff checks live in this repo for scrutiny and replication.
- **Track B (`starling/`):** Fixed 15-minute non-overlapping windows compute density (`rho`: active agents per active module), flux (`q`: merged commits/hr), pressure (`P`: share of touches on shared files), and split textual vs semantic turbulence. Stall windows (`q = 0`) are retained and checked separately for lagged precursors.
- **Out of scope:** Metered API-driven swarm runs, 3D or compressible CFD, and committing raw session logs to git.

## Results (`E-001-concurrency-sweep`, 24 Dec 2026)

Full ledger, run notes, failure breakdown, and corrections are in [`experiments/E-001-concurrency-sweep/results.md`](experiments/E-001-concurrency-sweep/results.md).

- **Track A — 10 executed runs, all `6/6` hidden staff benchmarks:** Six clean primary runs (two each at `N = 1, 2, 4`) plus four excluded runs retained in the ledger (`E-001-N1-R1` deviated pilot; `N2-R2`, `N4-R1`, `N4-R2` resumed after a quota pause).
- **Multi-worker contract gap (42 public-test failures):** All three `N = 1` runs passed 100% (`0/77` failures). Five of the seven multi-worker runs failed some of their own public tests (`38/279` at `N = 2`, `4/339` at `N = 4`). Forty-one of 42 failures are missing input-validation checks (`nan`, `inf`, `0.0` not raising `ValueError`) where solver and tests had different authors; one (`E-001-N2-R2b`, `solve_taylor_green` at `t_end = 0.0`) is a real numerical error (`0.86%` low = `cos(dx/2)` on a `24×24` grid from face-to-cell-centre averaging). Hidden staff checks use valid physical inputs only, so `6/6` misses all 42.
- **Track B — `null_b_unidentifiable`:** Six active-flux windows accumulated against the minimum of 12 (`r(density, pressure) = 0.8943`, just under the `0.90` ceiling). Model RMSE values (`linear_pressure_flow` `24.74`, `closed_queueing_baseline` `17.51`, `usl_baseline` `0.00`) are **not evidence for or against any model**: flux took exactly one value per worker count (`48`, `8`, `16`/hr for `N = 1, 2, 4`), so a three-parameter USL curve interpolates three points with zero error by construction.
- **Measurement defects caught for `E-002`:**
  1. `compute_window_metrics` counted file *reads* (shared starter files), not only edits; write-only pressure was `0` in every multi-worker run because workers owned disjoint files.
  2. `E-001-N2-R1` pressure was corrected on 24 Dec 2026 from `0.0769` to `0.3333` after re-exporting a managed worktree transcript path.
  3. `--first-parent` git logging counted individual commits at `N = 1` (`48`/hr) versus merge commits at `N >= 2` (`8`–`16`/hr); units must be standardised before `H-002`.

## Next Steps (`H-002` / `E-002`)

- **Overlapping ownership & longer builds:** Assign shared-module edits and repeated integration checkpoints inside each run so flux can vary with pressure rather than equalling `N` per window.
- **Fix telemetry before running `H-002`:** Restrict pressure to multi-agent *writes/edits*, standardise flux units (`branch_merges` vs `module_commits`), and use 1–2 min windows for sub-10-min builds.
- **Contract-first multi-worker checks:** Test whether a shared input-validation contract or periodic state reset ([Tan et al., 2026](https://arxiv.org/abs/2610.20563)) eliminates the split-author contract failures.
- **Expand staff checks:** Add boundary/invalid-input cases and `t_end = 0.0` exactness checks to `targets/cfd-solver/staff/` in a new benchmark version without altering `E-001` scoring retroactively.

## Quick Start

Prerequisites: Python 3.11+ and `pytest` (`pip install -e ".[dev]"`).

```powershell
py -m pytest
```

Raw experiment logs stay local under `data/raw/` (gitignored); derived tables and summaries live in `data/derived/` and `experiments/`.

## Repository Layout

- `docs/` — Design spec (`specs/`), primary literature audit (`literature/`), ADRs (`decisions/`), research questions (`questions.md`), pre-registered hypotheses (`hypotheses/`), and static visual abstract (`figures/`).
- `targets/cfd-solver/` — Track A `starter/` brief and withheld `staff/` verification checks.
- `starling/` — Telemetry ingestion, JSONL validation, flow metrics, queueing/USL models, and LORO evaluation.
- `scripts/run_experiment.py` — Provisions isolated solver repos, runs external checks, collects telemetry, and renders reports.
- `experiments/E-001-concurrency-sweep/` — Protocol, config, and full results ledger.
- `papers/`, `data/derived/`, `tests/` — Manuscript drafts, tracked derived data, and unit/recovery tests.

## References

All 12 audited primary citations are documented with provenance in [`docs/literature/2026-12-08-primary-audit.md`](docs/literature/2026-12-08-primary-audit.md).

## Licence

Code is licensed under the [MIT License](LICENSE); research prose and protocols are licensed under [CC BY 4.0](LICENSE-DOCS).
