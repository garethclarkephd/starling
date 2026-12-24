# Starling

Starling is a research repository that couples a multi-agent software build benchmark with measured modelling of swarm coordination. A coding swarm builds a 2D incompressible computational fluid dynamics (CFD) solver verified against analytical and published solutions (Track A), while telemetry from those runs tests whether continuum flow models predict swarm throughput and breakdown better than a plain queueing baseline (Track B).

## Motivation

Multi-agent coding setups often report productivity gains on synthetic tasks where partial or brittle code can still pass weak checks. Conversely, analogies between software teams and fluid flow usually remain metaphors because nobody specifies measurable quantities or pits them against a simpler statistical baseline. Starling binds both problems together: the CFD target provides exact numerical checks that prevent false passes, and the repository history, worktree activity, and test outcomes generated during each build supply Track B with run data at no additional run cost.

## Current status

The design specification ([docs/specs/2026-12-08-starling-design.md](docs/specs/2026-12-08-starling-design.md)), audited literature scan ([docs/literature/2026-12-08-primary-audit.md](docs/literature/2026-12-08-primary-audit.md)), [ADR-0001](docs/decisions/ADR-0001-usl-baseline-and-turbulence-split.md), pre-registered hypothesis [H-001](docs/hypotheses/H-001.md), and experiment protocol [E-001-concurrency-sweep](experiments/E-001-concurrency-sweep/protocol.md) are in place. The `starling` Python package provides git, worktree, session, and `pytest` JUnit XML telemetry ingestion, JSONL validation and missing-stream flagging, window metrics with separate textual and semantic turbulence rates, and flow-versus-queueing and Gunther USL comparison models. Under `targets/cfd-solver/`, the Track A starter API contract and hidden staff checks for Poiseuille flow, Taylor-Green vortex convergence, and Ghia et al. (1982) lid-driven cavity profiles are ready. Track A has ten executed runs, all passing 6 of 6 hidden staff benchmarks with complete telemetry. Six are clean runs used in the primary analysis, two each at `N = 1`, `N = 2` and `N = 4`. The other four stay in the ledger but are excluded: a deviated pilot (`E-001-N1-R1`), and three runs (`E-001-N2-R2`, `E-001-N4-R1` and `E-001-N4-R2`) whose workers needed a follow-up prompt after an account quota failure. The hidden benchmarks do not cover everything: five of the seven multi-worker runs fail some of their own public tests, 42 failures in total, mostly because the solver accepts invalid inputs that the tests expect it to reject. Track B remains unresolved: six active-flux windows have accumulated against a minimum of 12, so [E-001](experiments/E-001-concurrency-sweep/results.md) returns `null_b_unidentifiable`. Flux took a single value at each worker count, so the model errors in the results are not evidence for or against any model. A follow-up experiment needs a different design rather than more replicates.

## Research tracks and scope

- **Track A (build benchmark):** Coding swarms implement a small 2D incompressible CFD solver from `targets/cfd-solver/starter/` inside a fresh repository per run. Hidden checks in `targets/cfd-solver/staff/` verify outputs against Poiseuille flow, the Taylor-Green vortex, and published lid-driven-cavity benchmarks. "Hidden" means withheld from the agent during a run, not secret: the staff checks are published here for scrutiny and replication, and run only after a run closes.
- **Track B (flow vs queueing model):** Telemetry from Track A maps active agents per module to density, merged changes per hour to flux, contention on shared files to pressure, and conflicts plus rework to turbulence. Every hypothesis is written in `docs/hypotheses/H-NNN.md` before its run and compared against a plain queueing model. A flow model that fails to beat the baseline counts as a published negative result.
- **Out of scope:** Metered API-driven swarm runs (experiments use interactive sessions, subagents, or scheduled routines only), 3D or compressible CFD solvers, and committing raw session logs to git.

## Quick start

Prerequisites: Python 3.11 or newer and `pytest` (`pip install -e .[dev]`).

Run the scaffold test suite from the repository root:

```powershell
py -m pytest
```

On POSIX shells, run `pytest`. Raw experiment logs live in `data/raw/` (gitignored) and stay local; derived tables and experiment summaries live under `data/derived/` and `experiments/`.

## Repository layout

- `docs/specs/2026-12-08-starling-design.md`: initial system and study design specification.
- `docs/questions.md`: research questions for Track A and Track B.
- `docs/hypotheses/`: pre-registered hypotheses (`H-NNN.md`), committed before each run.
- `docs/literature/`: literature scan notes (first scheduled research task).
- `docs/decisions/`: architecture and methodology decision records.
- `targets/cfd-solver/`: proving-ground split between `starter/` (task brief handed to the swarm) and `staff/` (hidden benchmark checks).
- `starling/`: Python package for telemetry ingestion, JSONL event schema validation, flow metrics, flow-versus-queueing/USL models, and leave-one-run-out analysis.
- `scripts/`: deterministic CLI automation (`scripts/run_experiment.py`) for provisioning fresh solver repositories, running external staff checks, collecting telemetry, and rendering experiment results.
- `experiments/`: per-run folders (`E-NNN-<slug>/`) holding `protocol.md`, configuration, and result summaries.
- `data/raw/` and `data/derived/`: gitignored raw telemetry logs and tracked derived datasets.
- `papers/`: manuscript drafts and figures.
- `tests/`: `pytest` suites covering event validation, synthetic metrics, and model recovery tests.

## Licence

Dual-licensed: code is licensed under the [MIT License](LICENSE), and research prose/protocols are licensed under [CC BY 4.0](LICENSE-DOCS).
