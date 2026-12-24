"""End-to-end tests for scripts/run_experiment.py (provision -> collect -> analyse)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import run_experiment  # noqa: E402


def _isolated_git_env() -> dict[str, str]:
    env = os.environ.copy()
    env.update(
        {
            "GIT_CONFIG_COUNT": "4",
            "GIT_CONFIG_KEY_0": "commit.gpgsign",
            "GIT_CONFIG_VALUE_0": "false",
            "GIT_CONFIG_KEY_1": "core.hooksPath",
            "GIT_CONFIG_VALUE_1": ".git/hooks",
            "GIT_CONFIG_KEY_2": "user.name",
            "GIT_CONFIG_VALUE_2": "Worker A",
            "GIT_CONFIG_KEY_3": "user.email",
            "GIT_CONFIG_VALUE_3": "worker@example.invalid",
        }
    )
    return env


def _setup_temp_starling(tmp_path: Path) -> Path:
    """Create a minimal temporary starling tree so CLI tests never touch real data/."""
    fake_root = tmp_path / "fake-starling"
    shutil.copytree(REPO_ROOT / "targets" / "cfd-solver", fake_root / "targets" / "cfd-solver")
    exp_dir = fake_root / "experiments" / "E-999-test"
    exp_dir.mkdir(parents=True)
    cfg = {
        "experiment_id": "E-999-test",
        "hypothesis_id": "H-001",
        "window_hours": 0.25,
        "required_streams": ["git", "session", "tests"],
        "starter_path": "targets/cfd-solver/starter",
        "staff_test_path": "targets/cfd-solver/staff/test_benchmarks.py",
        "raw_output_dir": "data/raw/E-999",
        "derived_output_path": "data/derived/E-999-windows.jsonl",
        "evaluation": {
            "min_relative_rmse_improvement": 0.10,
            "min_held_out_runs_won": 1,
            "min_active_flux_windows": 1,
            "max_density_pressure_abs_corr": 0.90,
        },
    }
    (exp_dir / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    return fake_root


def test_provision_refuses_destination_inside_starling(tmp_path: Path) -> None:
    fake_root = _setup_temp_starling(tmp_path)
    inside_dest = fake_root / "nested-solver"

    with pytest.raises(ValueError, match="Refusing to provision"):
        run_experiment.main(
            [
                "--repo-root",
                str(fake_root),
                "provision",
                "--experiment",
                "experiments/E-999-test",
                "--run-id",
                "R1",
                "--dest",
                str(inside_dest),
            ]
        )


def test_provision_collect_and_analyse_pipeline(tmp_path: Path) -> None:
    fake_root = _setup_temp_starling(tmp_path)
    fresh_repo = tmp_path / "isolated-runs" / "R1"

    rc = run_experiment.main(
        [
            "--repo-root",
            str(fake_root),
            "provision",
            "--experiment",
            "experiments/E-999-test",
            "--run-id",
            "R1",
            "--dest",
            str(fresh_repo),
            "--workers",
            "2",
        ]
    )
    assert rc == 0
    assert (fresh_repo / "cfd_solver" / "api.py").is_file()
    assert not (fresh_repo / "staff").exists()

    # Simulate one worker commit plus session and pytest logs in the raw run dir.
    env = _isolated_git_env()
    (fresh_repo / "cfd_solver" / "poisson.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(fresh_repo), "add", "cfd_solver/poisson.py"], env=env, check=True)
    subprocess.run(
        ["git", "-C", str(fresh_repo), "commit", "-m", "feat: poisson module"],
        env=env,
        check=True,
    )

    raw_run = fake_root / "data" / "raw" / "E-999" / "R1"
    transcript_src = tmp_path / "agy-transcript.jsonl"
    transcript_src.write_text(
        json.dumps(
            {
                "step_index": 1,
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "created_at": "2026-12-08T10:05:00Z",
                "model": "gemini-4-neon-high",
                "input_tokens": 800,
                "output_tokens": 120,
                "tool_calls": [
                    {
                        "name": "edit_file",
                        "args": {"Path": json.dumps(str(fresh_repo / "cfd_solver" / "poisson.py"))},
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    rc = run_experiment.main(
        [
            "--repo-root",
            str(fake_root),
            "export-session",
            "--experiment",
            "experiments/E-999-test",
            "--run-id",
            "R1",
            "--source",
            str(transcript_src),
            "--repo",
            str(fresh_repo),
            "--agent-id",
            "worker-1",
        ]
    )
    assert rc == 0
    assert (raw_run / "sessions" / "worker-1.jsonl").is_file()
    (raw_run / "staff-junit.xml").write_text(
        '<testsuite name="pytest" tests="6" errors="0" failures="2" skipped="0" time="1.0" timestamp="2026-12-08T10:10:00Z">'
        '<testcase classname="staff" name="test_p1" file="staff/test_benchmarks.py" time="0.1" />'
        "</testsuite>",
        encoding="utf-8",
    )

    rc = run_experiment.main(
        [
            "--repo-root",
            str(fake_root),
            "collect",
            "--experiment",
            "experiments/E-999-test",
            "--run-id",
            "R1",
            "--repo",
            str(fresh_repo),
        ]
    )
    assert rc == 0
    completeness = json.loads((raw_run / "completeness.json").read_text(encoding="utf-8"))
    assert completeness["is_complete"] is True
    assert completeness["missing_streams"] == []

    rc = run_experiment.main(
        [
            "--repo-root",
            str(fake_root),
            "analyse",
            "--experiment",
            "experiments/E-999-test",
            "--write-results",
        ]
    )
    assert rc == 0
    assert (fake_root / "data" / "derived" / "E-999-windows.jsonl").is_file()
    results_md = (fake_root / "experiments" / "E-999-test" / "results.md").read_text(encoding="utf-8")
    assert "`R1`" in results_md
    assert "4/6" in results_md


def test_worktree_add_and_remove_log_lifecycle_events(tmp_path: Path) -> None:
    fake_root = _setup_temp_starling(tmp_path)
    fresh_repo = tmp_path / "isolated-runs" / "R2"
    wt_dest = tmp_path / "isolated-runs" / "R2-wt1"

    assert (
        run_experiment.main(
            [
                "--repo-root",
                str(fake_root),
                "provision",
                "--experiment",
                "experiments/E-999-test",
                "--run-id",
                "R2",
                "--dest",
                str(fresh_repo),
                "--workers",
                "2",
            ]
        )
        == 0
    )

    # Refuses creating a Track A worktree inside starling.
    with pytest.raises(ValueError, match="Refusing to create Track A worktree"):
        run_experiment.main(
            [
                "--repo-root",
                str(fake_root),
                "worktree-add",
                "--experiment",
                "experiments/E-999-test",
                "--run-id",
                "R2",
                "--repo",
                str(fresh_repo),
                "--dest",
                str(fake_root / "bad-wt"),
                "--branch",
                "worker-1",
            ]
        )

    assert (
        run_experiment.main(
            [
                "--repo-root",
                str(fake_root),
                "worktree-add",
                "--experiment",
                "experiments/E-999-test",
                "--run-id",
                "R2",
                "--repo",
                str(fresh_repo),
                "--dest",
                str(wt_dest),
                "--branch",
                "worker-1",
            ]
        )
        == 0
    )
    assert wt_dest.is_dir()
    wt_author = subprocess.run(
        ["git", "-C", str(wt_dest), "config", "--worktree", "user.name"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert wt_author == "worker-1"

    assert (
        run_experiment.main(
            [
                "--repo-root",
                str(fake_root),
                "worktree-remove",
                "--experiment",
                "experiments/E-999-test",
                "--run-id",
                "R2",
                "--repo",
                str(fresh_repo),
                "--dest",
                str(wt_dest),
                "--branch",
                "worker-1",
            ]
        )
        == 0
    )
    assert not wt_dest.exists()

    # Collect auto-discovers worktrees.jsonl and ingests both created and removed events.
    assert (
        run_experiment.main(
            [
                "--repo-root",
                str(fake_root),
                "collect",
                "--experiment",
                "experiments/E-999-test",
                "--run-id",
                "R2",
                "--repo",
                str(fresh_repo),
            ]
        )
        == 0
    )
    events_path = fake_root / "data" / "raw" / "E-999" / "R2" / "events.jsonl"
    wt_events = [
        json.loads(line)
        for line in events_path.read_text(encoding="utf-8").splitlines()
        if json.loads(line)["stream"] == "worktree"
    ]
    assert [e["kind"] for e in wt_events] == ["worktree_created", "worktree_removed"]
    assert wt_events[0]["agent_id"] == "worker-1"


def test_finish_subcommand_copies_run_junit_exports_transcript_collects_and_analyses(tmp_path: Path) -> None:
    fake_root = _setup_temp_starling(tmp_path)
    fresh_repo = tmp_path / "isolated-runs" / "R3"

    assert (
        run_experiment.main(
            [
                "--repo-root",
                str(fake_root),
                "provision",
                "--experiment",
                "experiments/E-999-test",
                "--run-id",
                "R3",
                "--dest",
                str(fresh_repo),
                "--workers",
                "1",
            ]
        )
        == 0
    )

    (fresh_repo / "run-junit.xml").write_text(
        '<testsuite name="pytest" tests="2" errors="0" failures="0" skipped="0" time="0.2" timestamp="2026-12-09T01:00:00Z">'
        '<testcase classname="tests.test_smoke" name="test_ok" file="tests/test_smoke.py" time="0.2" />'
        "</testsuite>",
        encoding="utf-8",
    )
    transcript_src = tmp_path / "worker.jsonl"
    transcript_src.write_text(
        json.dumps(
            {
                "step_index": 1,
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "created_at": "2026-12-09T01:05:00Z",
                "tool_calls": [
                    {
                        "name": "edit_file",
                        "args": {"Path": json.dumps(str(fresh_repo / "cfd_solver" / "api.py"))},
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )

    rc = run_experiment.main(
        [
            "--repo-root",
            str(fake_root),
            "finish",
            "--experiment",
            "experiments/E-999-test",
            "--run-id",
            "R3",
            "--repo",
            str(fresh_repo),
            "--transcript",
            str(transcript_src),
            "--agent-id",
            "worker-1",
            "--skip-grade",
            "--write-results",
        ]
    )
    assert rc == 0

    raw_run = fake_root / "data" / "raw" / "E-999" / "R3"
    assert (raw_run / "junit" / "run-junit.xml").is_file()
    assert (raw_run / "sessions" / "worker-1.jsonl").is_file()
    completeness = json.loads((raw_run / "completeness.json").read_text(encoding="utf-8"))
    assert completeness["is_complete"] is True
    results_md = (fake_root / "experiments" / "E-999-test" / "results.md").read_text(encoding="utf-8")
    assert "`R3`" in results_md


def test_finish_merges_multiple_transcripts_for_single_worker(tmp_path: Path) -> None:
    fake_root = _setup_temp_starling(tmp_path)
    fresh_repo = tmp_path / "isolated-runs" / "R4"

    assert (
        run_experiment.main(
            [
                "--repo-root",
                str(fake_root),
                "provision",
                "--experiment",
                "experiments/E-999-test",
                "--run-id",
                "R4",
                "--dest",
                str(fresh_repo),
                "--workers",
                "1",
            ]
        )
        == 0
    )

    env = _isolated_git_env()
    (fresh_repo / "cfd_solver" / "solvers.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(fresh_repo), "add", "cfd_solver/solvers.py"], env=env, check=True)
    subprocess.run(["git", "-C", str(fresh_repo), "commit", "-m", "feat: solver"], env=env, check=True)
    (fresh_repo / "run-junit.xml").write_text(
        '<testsuite name="pytest" tests="1" errors="0" failures="0" skipped="0" time="0.1" timestamp="2026-12-09T02:10:00Z">'
        '<testcase classname="tests.test_smoke" name="test_ok" file="tests/test_smoke.py" time="0.1" />'
        "</testsuite>",
        encoding="utf-8",
    )

    t1 = tmp_path / "part1.jsonl"
    t1.write_text(
        json.dumps(
            {
                "step_index": 1,
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "created_at": "2026-12-09T02:00:00Z",
                "tool_calls": [
                    {
                        "name": "edit_file",
                        "args": {"Path": json.dumps(str(fresh_repo / "cfd_solver" / "solvers.py"))},
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    t2 = tmp_path / "part2.jsonl"
    t2.write_text(
        json.dumps(
            {
                "step_index": 2,
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "created_at": "2026-12-09T02:05:00Z",
                "tool_calls": [
                    {
                        "name": "edit_file",
                        "args": {"Path": json.dumps(str(fresh_repo / "cfd_solver" / "solvers.py"))},
                    }
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )

    rc = run_experiment.main(
        [
            "--repo-root",
            str(fake_root),
            "finish",
            "--experiment",
            "experiments/E-999-test",
            "--run-id",
            "R4",
            "--repo",
            str(fresh_repo),
            "--transcript",
            str(t1),
            str(t2),
            "--agent-id",
            "worker-1",
            "--skip-grade",
            "--write-results",
        ]
    )
    assert rc == 0

    raw_run = fake_root / "data" / "raw" / "E-999" / "R4"
    sessions_dir = raw_run / "sessions"
    assert sorted(p.name for p in sessions_dir.glob("*.jsonl")) == ["worker-1.jsonl"]
    lines = [json.loads(line) for line in (sessions_dir / "worker-1.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 2
    assert {r["agent_id"] for r in lines} == {"worker-1"}

    events = [json.loads(line) for line in (raw_run / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    non_seed_git = [e for e in events if e["stream"] == "git" and not e["metadata"].get("is_seed")]
    assert len(non_seed_git) == 1
    assert non_seed_git[0]["agent_id"] == "worker-1"
