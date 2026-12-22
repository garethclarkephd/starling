# Research Questions

This document records the research questions governing `starling`. Questions may be refined or split via decision records in `docs/decisions/` after the initial literature scan in `docs/literature/`.

## Track A: Build benchmark (2D incompressible CFD solver)

1. **Verification integrity:** Under what task decomposition and hidden-check tolerances can a multi-agent coding swarm produce a 2D incompressible Navier-Stokes solver that passes analytical Poiseuille flow, Taylor-Green vortex decay, and published lid-driven-cavity benchmarks without overfitting to starter tests?
2. **Failure modes under concurrency:** Which solver components (grid/boundary conditions, pressure-Poisson solver, time integration, convergence diagnostics) trigger the highest rework and integration defects as active agent concurrency increases?

## Track B: Continuum flow vs queueing models of swarm activity

3. **Predictive accuracy:** Given validated run telemetry mapping active agents per module (density), merged changes per hour (flux), shared-file contention (pressure), and conflicts plus rework (turbulence), does a continuum flow model predict swarm throughput and breakdown transitions more accurately out-of-sample than a plain queueing model?
4. **Breakdown regime identification:** Does rising shared-file pressure precede throughput collapse and turbulence spikes early enough to separate laminar progress from congested rework before merges stall?
5. **Limits of the analogy:** Under what swarm sizes, module granularities, or coordination topologies does the continuum approximation break down, leaving discrete queueing models equally accurate or superior?
