# Experiments

Each experiment lives in its own numbered folder, `E-NNN-<slug>/`, containing `protocol.md`, configuration files, and `results.md`. Raw logs from each run stay in `data/raw/` (gitignored). Runs with missing telemetry streams are flagged explicitly in `results.md` and derived tables; they are never silently dropped.

## Index

- [E-001-concurrency-sweep](E-001-concurrency-sweep/protocol.md): 1/2/4-worker Track A concurrency sweep testing [H-001](../docs/hypotheses/H-001.md) (pre-registered, not yet executed).
