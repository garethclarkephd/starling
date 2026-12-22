# Starling Design Specification

- **Date:** 2026-12-08
- **Status:** Draft baseline (initial scaffold)
- **Repository:** `starling`

## 1. Purpose

Starling investigates multi-agent coding swarms through two coupled tracks. Track A tasks a swarm of coding agents with building a small 2D incompressible computational fluid dynamics (CFD) solver whose outputs are checked against analytical and published benchmark solutions. Track B treats the swarm's own activity during Track A as a macroscopic flow and tests whether a continuum flow model predicts throughput and breakdown better than a plain queueing baseline.

## 2. Two-Track Architecture

### Track A: Build Benchmark (2D Incompressible CFD Solver)

Track A uses the proving-ground pattern under `targets/cfd-solver/`:

- `targets/cfd-solver/starter/` holds the task specification, solver interface contract, and public smoke checks copied into a fresh git repository before each run.
- `targets/cfd-solver/staff/` holds hidden numerical verification checks executed externally against the solver the swarm produces.

The hidden checks evaluate three canonical 2D incompressible problems whose reference answers are known:

1. **Plane Poiseuille flow:** exact parabolic velocity profile and pressure-gradient balance.
2. **2D Taylor-Green vortex:** exact spatial velocity structure and viscous energy decay rate over time.
3. **2D lid-driven cavity:** velocity profiles compared against published reference benchmarks across selected Reynolds numbers.

Because each benchmark compares numerical fields against analytical formulas or published reference curves, a solver cannot pass by hardcoding edge cases or weakening its own unit tests.

### Track B: Flow Model Versus Queueing Baseline

Track B maps run telemetry collected from Track A onto four macroscopic observables computed per observation window:

- **Density:** active distinct agents per active module.
- **Flux:** merged changes per hour.
- **Pressure:** contention on shared files (file touches hitting paths edited by multiple agents within the window).
- **Turbulence:** merge conflicts and rework events per hour.

Each experiment pits a flow model using density and pressure against a plain queueing baseline fitted to the same data. Every hypothesis is written in `docs/hypotheses/H-NNN.md` and committed before its run begins. When the flow model fails to outperform the queueing baseline, that outcome still counts as a published result.

## 3. Weighing the Design

### Benefits

- **Ungameable oracle:** Analytical and published CFD benchmarks catch numerical defects that loose software tasks let slip.
- **Zero extra run cost for Track B:** Telemetry is generated as a by-product of every Track A build, so measuring swarm dynamics requires no separate benchmark suite.
- **Grounded practice:** The study builds directly on worktree-isolated multi-agent workflows already in daily use.

### Challenges

- **CFD scope and assumptions:** Selecting grid sizes, discretisation schemes, boundary conditions, and error tolerances that keep a 2D solver small enough for bounded swarm runs while still separating valid implementations from unstable ones.
- **Subscription-only execution:** Swarm runs must execute through interactive sessions, subagents, or scheduled routines covered by existing subscriptions. Metered LLM API calls are excluded from experimental runs, which constrains unattended batch throughput and requires deterministic collection around subscription surfaces.
- **Cross-surface telemetry alignment:** Combining git commit timestamps, worktree lifecycle events, session logs, and test outputs without introducing clock skew or schema drift.

### Risks and Mitigations

- **Metaphor risk:** Treating swarm coordination as fluid flow could turn out to be a descriptive analogy with no predictive advantage. *Mitigation:* pre-register every hypothesis in `docs/hypotheses/H-NNN.md` before executing the run, evaluate out-of-sample where data permits, and retain a plain queueing model as the permanent baseline.
- **Telemetry contamination:** Commits, edits, or session logs from the `starling` research repository could mix into telemetry for the CFD solver under study. *Mitigation:* every experimental run builds the solver in its own fresh git repository initialised from `targets/cfd-solver/starter/`.
- **Log leakage and repository bloat:** Raw session transcripts and host telemetry can contain private context and grow rapidly. *Mitigation:* raw logs stay under `data/raw/` (gitignored); only validated derived tables and experiment summaries enter git.

### Impacts

Running Track A consumes subscription quota and supervision time across local sessions and scheduled routines, and introduces a repeatable collection protocol that must stay isolated from unrelated repositories on the same machine.

### Alternatives Considered

1. **Track A alone (CFD swarm benchmark without Track B):** Evaluates coding-swarm capability on numerical software, but leaves coordination breakdown unmodelled.
2. **Track B alone on existing git histories:** Avoids running new swarms, but lacks controlled protocols, uniform session telemetry, and an independent numerical correctness oracle.
3. **Do nothing:** Continues relying on informal rules of thumb for agent concurrency and file contention without testing whether flow variables explain breakdown.

### Verdict

The linked two-track design wins over each narrower alternative because Track A provides both a hard verification target and controlled telemetry for Track B in the same run, while pre-registration and the queueing baseline contain the risk of overfitting the fluid analogy.

## 4. Repository Layout

```text
starling/
  README.md  AGENTS.md  CLAUDE.md  PROJECT.yaml  pyproject.toml  .gitignore
  docs/
    questions.md             research questions for Track A and Track B
    hypotheses/H-NNN.md      pre-registered hypotheses written before each run
    literature/              initial literature scan (first task; no prior assumptions)
    decisions/               architecture and methodology decision records
    specs/                   design specifications
  targets/
    cfd-solver/
      starter/               task specification and starter contract given to the swarm
      staff/                 hidden numerical checks against known solutions
  starling/                  Python package: ingest -> schema -> metrics -> models
  experiments/
    E-NNN-<slug>/            protocol.md, run configuration, results summary
  data/
    raw/                     gitignored raw logs and session dumps
    derived/                 tracked derived datasets
  papers/                    manuscript drafts and figures
  tests/                     pytest verification suites
```

## 5. Data Pipeline and Telemetry Integrity

Each experimental run follows four deterministic steps:

1. **Provision:** A protocol in `experiments/E-NNN-<slug>/protocol.md` initialises a fresh solver repository from `targets/cfd-solver/starter/` and runs the coding swarm under subscription-only surfaces.
2. **Collect:** Ingestion adapters under `starling/ingest.py` extract git history, worktree events, session activity, and test outcomes into a validated JSONL log conforming to `starling/schema.py`.
3. **Analyse:** `starling/metrics.py` computes density, flux, pressure, and turbulence per window, and `starling/models.py` fits both the flow model and the queueing baseline.
4. **Report:** Derived metrics, model fit comparisons, and completeness flags are written into `experiments/E-NNN-<slug>/results.md` and `data/derived/`.

### Missing-Telemetry Policy

Every run is checked with `assess_completeness` against its required telemetry streams (`git`, `session`, `tests` by default). Runs missing a required stream are flagged explicitly in both derived outputs and experiment summaries; they are never silently dropped. Optional event fields (`files`, `metadata`) may legitimately be empty when a source stream does not emit them and are not reported as missing data.

## 6. Verification and Testing (`pytest`)

Verification rests on three test layers run via `py -m pytest` (or `pytest` on POSIX):

1. **CFD solver verification (`targets/cfd-solver/staff/`):** Checks Track A solver outputs against analytical Poiseuille flow, Taylor-Green vortex decay, and published lid-driven-cavity profiles.
2. **Synthetic metric tests (`tests/test_metrics.py`, `tests/test_schema.py`, `tests/test_ingest.py`):** Verify JSONL schema validation, missing-telemetry flagging, isolated git history ingestion, and density/flux/pressure/turbulence calculations on synthetic event logs.
3. **Synthetic model parameter recovery (`tests/test_models.py`):** Generate noiseless synthetic flows and queueing curves with known parameters and verify that `fit_flow_model` and `fit_queueing_baseline` recover those parameters accurately, and that `compare_models` favours the queueing baseline when the data-generating process is pure queueing.

Tests that invoke `git` isolate themselves from host-global signing and hook configuration using `GIT_CONFIG_COUNT` (`commit.gpgsign=false`, `core.hooksPath=.git/hooks`).

## 7. Immediate Next Steps

1. **Literature scan (`docs/literature/`):** Survey recent work on multi-agent coding swarms, queueing and continuum models of software flow, and 2D incompressible CFD benchmark suites before fixing model equations or benchmark tolerances.
2. **Lock CFD target spec (`targets/cfd-solver/`):** Define the exact starter API contract and hidden benchmark tolerances in `starter/` and `staff/`, recording the choices in `docs/decisions/`.
3. **Pre-register `H-001` and run `E-001`:** Commit `docs/hypotheses/H-001.md` and `experiments/E-001-<slug>/protocol.md` before launching the first isolated Track A run.
