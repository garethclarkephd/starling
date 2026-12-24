"""Tests for fixed-window slicing, H-001 LORO evaluation, and Markdown rendering."""

from __future__ import annotations

import pytest

from starling.analysis import (
    WindowRecord,
    evaluate_loro,
    render_experiment_results,
    slice_run_windows,
)
from starling.metrics import FlowMetrics
from starling.schema import TelemetryCompleteness, TelemetryEvent


def _make_window(
    run_id: str,
    idx: int,
    *,
    density: float,
    pressure: float,
    flux: float,
    is_stall: bool = False,
) -> WindowRecord:
    metrics = FlowMetrics(
        density=density,
        flux=flux,
        pressure=pressure,
        turbulence=0.0,
        textual_turbulence=0.0,
        semantic_turbulence=0.0,
        active_agents=max(1, int(round(density))),
        active_modules=1,
        merged_changes=0 if is_stall else max(1, int(round(flux * 0.25))),
        shared_file_touches=0,
        total_file_touches=0,
        textual_conflicts=0,
        semantic_rework=0,
        conflict_and_rework_events=0,
        window_hours=0.25,
    )
    return WindowRecord(
        run_id=run_id,
        window_index=idx,
        start_iso=f"2026-12-08T10:{idx * 15:02d}:00Z",
        end_iso=f"2026-12-08T10:{(idx + 1) * 15:02d}:00Z",
        metrics=metrics,
        is_stall=is_stall,
    )


def _complete(run_id: str) -> TelemetryCompleteness:
    return TelemetryCompleteness(
        run_id=run_id,
        present_streams=("git", "session", "tests"),
        missing_streams=(),
        event_count=10,
    )


def test_slice_run_windows_separates_active_flux_and_stall_windows() -> None:
    events = [
        TelemetryEvent(
            run_id="R1",
            timestamp="2026-12-01T00:00:00Z",
            stream="git",
            kind="commit_merged",
            agent_id="Starling Provisioner",
            module="root",
            files=("README.md",),
            metadata={"is_seed": True},
        ),
        TelemetryEvent(
            run_id="R1",
            timestamp="2026-12-08T10:00:00Z",
            stream="git",
            kind="commit_merged",
            agent_id="a1",
            module="solver",
            files=("solver/a.py",),
        ),
        # Second window (10:15..10:30): session activity only -> stall window (flux = 0).
        TelemetryEvent(
            run_id="R1",
            timestamp="2026-12-08T10:20:00Z",
            stream="session",
            kind="session_activity",
            agent_id="a1",
            module="solver",
            files=("solver/a.py",),
        ),
    ]
    windows = slice_run_windows(events, window_hours=0.25)
    assert len(windows) == 2
    assert windows[0].window_index == 0
    assert windows[0].start_iso == "2026-12-08T10:00:00Z"
    assert windows[0].is_stall is False
    assert windows[0].metrics.flux == pytest.approx(4.0)
    assert windows[1].window_index == 1
    assert windows[1].is_stall is True
    assert windows[1].metrics.flux == pytest.approx(0.0)


def test_evaluate_loro_supports_flow_when_pressure_drives_flux() -> None:
    # 6 complete runs, 3 active windows each (18 windows >= 12), low density-pressure corr.
    specs = {
        "R1": [(1.0, 0.1), (2.0, 0.8), (4.0, 0.2)],
        "R2": [(1.0, 0.3), (2.0, 0.2), (4.0, 1.5)],
        "R3": [(1.0, 0.05), (3.0, 1.2), (5.0, 0.4)],
        "R4": [(2.0, 0.9), (3.0, 0.1), (5.0, 1.8)],
        "R5": [(1.5, 0.2), (3.5, 1.4), (4.5, 0.3)],
        "R6": [(1.5, 0.6), (3.5, 0.2), (4.5, 1.6)],
    }
    windows_by_run = {
        rid: [
            _make_window(rid, idx, density=d, pressure=p, flux=2.2 * d - 1.1 * p)
            for idx, (d, p) in enumerate(pts)
        ]
        for rid, pts in specs.items()
    }
    completeness = {rid: _complete(rid) for rid in specs}
    # Add an incomplete run: must be flagged, not dropped, and excluded from LORO.
    windows_by_run["R_BAD"] = [_make_window("R_BAD", 0, density=2.0, pressure=0.5, flux=100.0)]
    completeness["R_BAD"] = TelemetryCompleteness(
        run_id="R_BAD",
        present_streams=("git",),
        missing_streams=("session", "tests"),
        event_count=1,
    )

    ev = evaluate_loro(windows_by_run, completeness)
    assert ev.verdict == "supported"
    assert ev.active_flux_windows == 18
    assert ev.held_out_runs_flow_wins == 6
    assert ev.flow.pooled_rmse is not None and ev.flow.pooled_rmse < 1e-9
    assert ev.flagged_incomplete_runs == {"R_BAD": ("session", "tests")}

    md = render_experiment_results(
        experiment_id="E-001",
        hypothesis_id="H-001",
        run_rows=[
            {
                "run_id": "R_BAD",
                "workers": 2,
                "is_complete": False,
                "missing_streams": ("session", "tests"),
                "active_windows": 1,
                "stall_windows": 0,
                "staff_pass_rate": "0/6",
            }
        ],
        evaluation=ev,
    )
    assert "`R_BAD`" in md
    assert "session, tests" in md
    assert "`supported`" in md


def test_evaluate_loro_returns_null_a_when_usl_beats_flow() -> None:
    specs = {
        "R1": [(1.0, 0.9), (3.0, 0.1), (6.0, 0.8)],
        "R2": [(2.0, 0.2), (4.0, 0.7), (8.0, 0.1)],
        "R3": [(1.5, 0.6), (5.0, 0.2), (9.0, 0.7)],
        "R4": [(2.5, 0.1), (6.0, 0.9), (10.0, 0.2)],
        "R5": [(1.0, 0.4), (4.5, 0.8), (7.5, 0.3)],
        "R6": [(2.0, 0.8), (5.5, 0.2), (8.5, 0.6)],
    }
    windows_by_run = {
        rid: [
            _make_window(
                rid,
                idx,
                density=d,
                pressure=p,
                flux=(3.0 * d) / (1.0 + 0.10 * (d - 1.0) + 0.05 * d * (d - 1.0)),
            )
            for idx, (d, p) in enumerate(pts)
        ]
        for rid, pts in specs.items()
    }
    completeness = {rid: _complete(rid) for rid in specs}

    ev = evaluate_loro(windows_by_run, completeness)
    assert ev.verdict == "null_a_baselines_win"
    assert ev.usl.pooled_rmse is not None and ev.flow.pooled_rmse is not None
    assert ev.usl.pooled_rmse < ev.flow.pooled_rmse


def test_evaluate_loro_returns_null_b_on_collinear_or_sparse_data() -> None:
    # Perfectly collinear pressure = 0.2 * density -> |r| = 1.0 > 0.90.
    specs = {f"R{i}": [(float(j), 0.2 * j) for j in (1, 2, 4)] for i in range(1, 7)}
    windows_by_run = {
        rid: [
            _make_window(rid, idx, density=d, pressure=p, flux=2.0 * d)
            for idx, (d, p) in enumerate(pts)
        ]
        for rid, pts in specs.items()
    }
    completeness = {rid: _complete(rid) for rid in specs}

    ev = evaluate_loro(windows_by_run, completeness)
    assert ev.verdict == "null_b_unidentifiable"
    assert ev.density_pressure_corr is not None and abs(ev.density_pressure_corr) > 0.99

    # Too few active windows (< 12) also triggers null_b_unidentifiable.
    sparse = evaluate_loro({"R1": windows_by_run["R1"]}, {"R1": _complete("R1")})
    assert sparse.verdict == "null_b_unidentifiable"


def test_stall_precursor_computes_lagged_pressure_before_stalls() -> None:
    windows = {
        "R1": [
            _make_window("R1", 0, density=2.0, pressure=0.2, flux=4.0),
            _make_window("R1", 1, density=2.0, pressure=0.8, flux=4.0),
            _make_window("R1", 2, density=2.0, pressure=0.9, flux=0.0, is_stall=True),
        ]
    }
    ev = evaluate_loro(windows, {"R1": _complete("R1")})
    assert ev.stall_windows == 1
    assert ev.stall_precursor.stall_pairs == 1
    assert ev.stall_precursor.active_pairs == 1
    assert ev.stall_precursor.mean_pressure_before_stall == pytest.approx(0.8)
    assert ev.stall_precursor.mean_pressure_before_active == pytest.approx(0.2)


def test_slice_run_windows_skips_empty_trailing_infra_windows() -> None:
    events = [
        TelemetryEvent(
            run_id="R1",
            timestamp="2026-12-08T10:00:00Z",
            stream="git",
            kind="commit_merged",
            agent_id="worker-1",
            module="cfd_solver",
            files=("cfd_solver/api.py",),
        ),
        TelemetryEvent(
            run_id="R1",
            timestamp="2026-12-08T10:30:00Z",
            stream="tests",
            kind="test_run",
            agent_id="pytest",
            module="tests",
        ),
        TelemetryEvent(
            run_id="R1",
            timestamp="2026-12-08T10:35:00Z",
            stream="worktree",
            kind="worktree_created",
            agent_id="main",
            module="workspace",
            metadata={"branch": "main", "is_snapshot": True},
        ),
    ]
    windows = slice_run_windows(events, window_hours=0.25)
    assert len(windows) == 1
    assert windows[0].window_index == 0
    assert windows[0].metrics.active_agents == 1


def test_evaluate_loro_excludes_flagged_runs_from_primary_totals() -> None:
    windows = {
        "R1": [_make_window("R1", 0, density=1.0, pressure=0.0, flux=4.0)],
        "R1_DEV": [_make_window("R1_DEV", 0, density=1.0, pressure=0.0, flux=16.0)],
    }
    completeness = {"R1": _complete("R1"), "R1_DEV": _complete("R1_DEV")}
    ev = evaluate_loro(
        windows,
        completeness,
        excluded_runs={"R1_DEV": "deviated pilot"},
    )
    assert ev.complete_runs == ("R1",)
    assert ev.excluded_runs == {"R1_DEV": "deviated pilot"}
    assert ev.active_flux_windows == 1
    md = render_experiment_results(
        experiment_id="E-001",
        hypothesis_id="H-001",
        run_rows=[
            {
                "run_id": "R1",
                "workers": 1,
                "is_complete": True,
                "excluded_from_primary": False,
                "missing_streams": (),
                "active_windows": 1,
                "stall_windows": 0,
                "staff_pass_rate": "6/6",
            },
            {
                "run_id": "R1_DEV",
                "workers": 1,
                "is_complete": True,
                "excluded_from_primary": True,
                "missing_streams": (),
                "active_windows": 1,
                "stall_windows": 0,
                "staff_pass_rate": "6/6",
            },
        ],
        evaluation=ev,
    )
    assert "`R1_DEV`" in md
    assert "| no |" in md
    assert "1 excluded from primary" in md
