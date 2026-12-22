# Target: 2D Incompressible CFD Solver

This directory follows the proving-ground pattern, splitting what the coding swarm sees from what evaluates its work.

- `starter/` contains the task specification, interface contract, and minimal public smoke checks copied into a fresh git repository at the start of each Track A run.
- `staff/` contains the hidden verification suite run externally against the built solver after or during a run, checking numerical outputs against Poiseuille flow, the Taylor-Green vortex, and published lid-driven-cavity benchmarks.

Never copy `staff/` files into a swarm's fresh solver repository, and never build the solver inside the `starling` repository itself.
