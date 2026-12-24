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


def test_compute_window_metrics_excludes_seed_and_infrastructure_events() -> None:
    events = [
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-09T02:15:11Z",
            stream="git",
            kind="commit_merged",
            agent_id="Starling Provisioner",
            module="cfd_solver",
            files=("cfd_solver/api.py",),
            metadata={"is_seed": True},
        ),
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-23T23:05:00Z",
            stream="session",
            kind="session_activity",
            agent_id="worker-1",
            module="cfd_solver",
            files=("cfd_solver/solvers.py",),
        ),
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-23T23:05:48Z",
            stream="git",
            kind="commit_merged",
            agent_id="worker-1",
            module="cfd_solver",
            files=("cfd_solver/solvers.py",),
        ),
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-23T23:05:18Z",
            stream="tests",
            kind="test_run",
            agent_id="pytest",
            module="tests",
        ),
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-23T23:06:00Z",
            stream="worktree",
            kind="worktree_created",
            agent_id="main",
            module="workspace",
            metadata={"branch": "main", "is_snapshot": True},
        ),
    ]

    metrics = compute_window_metrics(events, window_hours=0.25)
    assert metrics.active_agents == 1
    assert metrics.active_modules == 1
    assert metrics.density == pytest.approx(1.0)
    assert metrics.merged_changes == 1
    assert metrics.flux == pytest.approx(4.0)
    assert metrics.pressure == pytest.approx(0.0)


def test_compute_window_metrics_ignores_placeholder_root_module() -> None:
    events = [
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-23T23:26:00Z",
            stream="session",
            kind="session_activity",
            agent_id="worker-1",
            module="root",
        ),
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-23T23:27:00Z",
            stream="session",
            kind="session_activity",
            agent_id="worker-1",
            module="cfd_solver",
            files=("cfd_solver/grid.py",),
        ),
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-23T23:28:00Z",
            stream="git",
            kind="commit_merged",
            agent_id="worker-1",
            module="tests",
            files=("tests/test_grid.py",),
        ),
    ]
    metrics = compute_window_metrics(events, window_hours=0.25)
    assert metrics.active_agents == 1
    assert metrics.active_modules == 2
    assert metrics.density == pytest.approx(0.5)


def test_compute_window_metrics_excludes_pytest_rework_from_active_agents() -> None:
    events = [
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-23T23:50:00Z",
            stream="session",
            kind="session_activity",
            agent_id="worker-1",
            module="cfd_solver",
            files=("cfd_solver/api.py",),
        ),
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-23T23:51:00Z",
            stream="session",
            kind="session_activity",
            agent_id="worker-2",
            module="tests",
            files=("tests/test_contract.py",),
        ),
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-23T23:55:00Z",
            stream="tests",
            kind="rework",
            agent_id="pytest",
            module="tests",
            files=("tests/test_contract.py",),
            metadata={"conflict_type": "semantic"},
        ),
    ]
    metrics = compute_window_metrics(events, window_hours=0.25)
    assert metrics.active_agents == 2
    assert metrics.active_modules == 2
    assert metrics.density == pytest.approx(1.0)
    assert metrics.pressure == pytest.approx(0.0)
    assert metrics.semantic_rework == 1
    assert metrics.semantic_turbulence == pytest.approx(4.0)
    assert metrics.turbulence == pytest.approx(4.0)
