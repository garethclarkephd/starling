# ADR-0001: Add Gunther USL Baseline and Split Textual from Semantic Turbulence

- **Date:** 2026-12-08
- **Status:** Accepted
- **Supersedes:** Reference baseline details in `docs/specs/2026-12-08-starling-design.md` (Section 2 and Section 5)
- **Trigger:** [Initial literature scan](../literature/2026-12-08-initial-scan.md)

## Context

The initial `starling` scaffold compares a linear pressure-drag flow model against a 2-parameter closed-queueing throughput bound (`flux = density / (service_time * density + think_time)`) and aggregates all `merge_conflict` and `rework` events into a single `turbulence` rate.

Two findings from the initial literature scan expose blind spots in that setup:

1. Standard closed-queueing bounds are monotonically non-decreasing in concurrency. Neil Gunther's Universal Scalability Law (USL), derived from a state-dependent machine-repairman queueing model, adds a quadratic coherency penalty $\beta \rho(\rho - 1)$ that predicts retrograde throughput collapse using density alone. Without USL as a baseline, a flow model could beat closed queueing simply because it can bend downward, even if shared-file pressure adds no predictive power.
2. Recent multi-agent coding studies (`AgenticFlict`, `CodeCRDT`) show that worktree or CRDT isolation lowers textual merge conflicts while leaving semantic integration failures (clean git merges that break tests or cross-file invariants) intact. Collapsing both into one count hides whether a run broke down through textual collisions or semantic rework.

## Options Weighed

1. **Adopt USL alongside closed queueing and split turbulence into textual and semantic components (Chosen).**
   - *Benefits:* Forces Track B's flow model to beat a density-only retrograde queueing baseline (`usl_baseline`), closing an easy false-positive loophole; lets `starling.metrics` distinguish textual git collisions from test-detected semantic failures without changing the event schema.
   - *Challenges:* Fitting USL's three parameters (`base_rate`, `contention`, `coherency`) requires at least three distinct density levels per fit and adds a 3x3 linear solve.
   - *Risks:* With small sample counts in early experiments, a 3-parameter USL model can overfit in-sample compared with 2-parameter models. *Mitigation:* Pre-registered hypotheses (`H-NNN.md`) will evaluate models out-of-sample or with parameter-count-penalised criteria once multi-run data exists.
   - *Impacts:* Small additive updates to `starling/models.py`, `starling/metrics.py`, and their synthetic unit tests; no breaking changes to existing JSONL event logs.
2. **Keep only the 2-parameter closed-queueing baseline and combined turbulence (Do nothing).**
   - *Benefits:* Simpler code and fewer parameters to estimate from early runs.
   - *Challenges:* Leaves Track B vulnerable to the obvious objection that any retrograde curve beats a monotonic queueing bound regardless of whether file pressure matters.
   - *Risks:* Conflates textual merge friction with semantic test failures under worktree isolation.
3. **Replace closed queueing entirely with USL.**
   - *Benefits:* Single baseline model to report.
   - *Challenges:* Loses the simplest 2-parameter saturation benchmark when an experiment has only two concurrency points or monotonic throughput.

## Decision

1. Add `fit_usl_baseline` to `starling/models.py`, parameterised as:

   $$X(\rho) = \frac{v_0 \rho}{1 + \alpha(\rho - 1) + \beta \rho(\rho - 1)}$$

   and fitted in closed form via its linearised reciprocal form $\rho / X(\rho) = c_0 + c_1(\rho - 1) + c_2 \rho(\rho - 1)$. `compare_models` evaluates the flow model against both `closed_queueing_baseline` and `usl_baseline` whenever three or more observations are available.
2. Extend `FlowMetrics` in `starling/metrics.py` with `textual_conflicts`, `semantic_rework`, `textual_turbulence`, and `semantic_turbulence`, preserving `conflict_and_rework_events` and `turbulence` as their exact sums.

## Reversal Conditions

Revisit this decision if live Track A runs show that reciprocal linearisation of USL introduces unacceptable bias under high measurement noise (in which case switch `fit_usl_baseline` to nonlinear least squares while keeping the same model equation), or if telemetry streams cannot reliably distinguish semantic test rework from exploratory test-driven development failures.
