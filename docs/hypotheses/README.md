# Pre-registered Hypotheses

Every experimental claim tested in `starling` is written in this directory as `H-NNN.md` and committed before its corresponding run in `experiments/E-NNN-<slug>/` begins.

Each hypothesis file states the observable quantities and windowing rules from `starling.metrics`, the flow-model prediction and competing baselines, the quantitative evaluation criterion including null outcomes, and the inclusion rules for missing-telemetry flags. Null results remain part of the permanent record.

## Index

- [H-001.md](H-001.md): shared-file pressure versus closed-queueing and Gunther USL baselines on a 1/2/4-worker concurrency sweep (`E-001-concurrency-sweep`; pre-registered, not yet executed).
