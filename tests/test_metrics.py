"""Synthetic event-log tests for Track B flow metrics and turbulence decomposition."""

from __future__ import annotations

import pytest

from starling.metrics import compute_window_metrics
from starling.schema import TelemetryEvent


def test_compute_window_metrics_on_synthetic_log() -> None:
    events = [
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-08T10:00:00Z",
            stream="git",
            kind="commit_merged",
            agent_id="a1",
            module="solver",
            files=("solver/shared.py", "solver/bc.py"),
        ),
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-08T10:20:00Z",
            stream="git",
            kind="commit_merged",
            agent_id="a2",
            module="solver",
            files=("solver/shared.py",),
        ),
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-08T10:30:00Z",
            stream="git",
            kind="merge_conflict",
            agent_id="a2",
            module="solver",
            files=("solver/shared.py",),
        ),
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-08T10:45:00Z",
            stream="tests",
            kind="rework",
            agent_id="a3",
            module="io",
            files=("io/export.py",),
        ),
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-08T10:50:00Z",
            stream="tests",
            kind="rework",
            agent_id="a3",
            module="io",
            files=("io/export.py",),
        ),
    ]

    metrics = compute_window_metrics(events, window_hours=2.0)

    # 3 distinct agents across 2 distinct modules -> density = 1.5
    assert metrics.active_agents == 3
    assert metrics.active_modules == 2
    assert metrics.density == pytest.approx(1.5)

    # 2 merged commits in 2.0 hours -> flux = 1.0/hr
    assert metrics.merged_changes == 2
    assert metrics.flux == pytest.approx(1.0)

    # 6 total file touches; 3 hit solver/shared.py (a1 & a2) -> pressure = 3/6 = 0.5
    assert metrics.total_file_touches == 6
    assert metrics.shared_file_touches == 3
    assert metrics.pressure == pytest.approx(0.5)

    # 1 textual merge_conflict + 2 semantic rework events in 2.0 hours
    assert metrics.textual_conflicts == 1
    assert metrics.semantic_rework == 2
    assert metrics.conflict_and_rework_events == 3
    assert metrics.textual_turbulence == pytest.approx(0.5)
    assert metrics.semantic_turbulence == pytest.approx(1.0)
    assert metrics.turbulence == pytest.approx(1.5)


def test_compute_window_metrics_rejects_nonpositive_window() -> None:
    with pytest.raises(ValueError, match="strictly positive"):
        compute_window_metrics([], window_hours=0.0)
