"""Tests for telemetry JSONL persistence and git/worktree/session/pytest ingestion."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from starling.ingest import (
    collect_git_commits,
    collect_pytest_junit,
    collect_run_telemetry,
    collect_session_dir,
    collect_session_events,
    collect_worktree_log,
    collect_worktree_snapshot,
    read_event_log,
    write_event_log,
)
from starling.schema import TelemetryEvent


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
            "GIT_CONFIG_VALUE_2": "Synthetic Agent",
            "GIT_CONFIG_KEY_3": "user.email",
            "GIT_CONFIG_VALUE_3": "agent@example.invalid",
        }
    )
    return env


def _init_sample_repo(repo: Path) -> dict[str, str]:
    repo.mkdir()
    env = _isolated_git_env()
    subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], env=env, check=True)
    solver_file = repo / "solver" / "poisson.py"
    solver_file.parent.mkdir(parents=True)
    solver_file.write_text("def solve():\n    return 0\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "solver/poisson.py"], env=env, check=True)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "feat: add poisson stub"],
        env=env,
        check=True,
    )
    return env


def test_jsonl_round_trip(tmp_path: Path) -> None:
    events = [
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-08T10:00:00Z",
            stream="git",
            kind="commit_merged",
            agent_id="worker-1",
            module="grid",
            files=("grid/mesh.py",),
            metadata={"commit": "abc123"},
        ),
        TelemetryEvent(
            run_id="E-001",
            timestamp="2026-12-08T10:15:00Z",
            stream="tests",
            kind="test_run",
            agent_id="runner",
            module="grid",
            metadata={"passed": True},
        ),
    ]
    log_path = tmp_path / "run.jsonl"
    written = write_event_log(events, log_path)
    assert written == 2
    loaded = read_event_log(log_path)
    assert loaded == events


def test_collect_git_commits_reads_isolated_solver_repo(tmp_path: Path) -> None:
    repo = tmp_path / "solver-run"
    _init_sample_repo(repo)

    events = collect_git_commits(repo, run_id="E-001")
    assert len(events) == 1
    assert events[0].stream == "git"
    assert events[0].kind == "commit_merged"
    assert events[0].module == "solver"
    assert events[0].files == ("solver/poisson.py",)
    assert events[0].agent_id == "Synthetic Agent"
    assert events[0].metadata["is_merge"] is False


def test_collect_worktree_snapshot_and_lifecycle_log(tmp_path: Path) -> None:
    repo = tmp_path / "solver-run"
    env = _init_sample_repo(repo)
    wt_dir = tmp_path / "wt-bc"
    subprocess.run(
        ["git", "-C", str(repo), "worktree", "add", str(wt_dir), "-b", "worker-bc", "main"],
        env=env,
        check=True,
    )

    snap = collect_worktree_snapshot(repo, run_id="E-001", timestamp="2026-12-08T11:00:00Z")
    branches = {event.metadata.get("branch") for event in snap}
    assert branches == {"main", "worker-bc"}
    assert all(event.stream == "worktree" for event in snap)

    wt_log = tmp_path / "worktrees.jsonl"
    wt_log.write_text(
        json.dumps(
            {
                "timestamp": "2026-12-08T11:05:00Z",
                "event": "worktree_removed",
                "branch": "worker-bc",
                "worktree_path": str(wt_dir),
            }
        )
        + "\n",
        encoding="utf-8",
    )
    logged = collect_worktree_log(wt_log, run_id="E-001")
    assert len(logged) == 1
    assert logged[0].kind == "worktree_removed"
    assert logged[0].agent_id == "worker-bc"


def test_collect_session_events_and_dir(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    session_dir.mkdir()
    agent_a = session_dir / "worker-a.jsonl"
    agent_a.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "timestamp": "2026-12-08T10:05:00Z",
                        "type": "tool_use",
                        "tool_name": "edit_file",
                        "tool_input": {"file_path": "solver/pressure.py"},
                    }
                ),
                json.dumps(
                    {
                        "timestamp": "2026-12-08T10:12:00Z",
                        "event": "conflict",
                        "files": ["solver/pressure.py"],
                        "conflict_type": "textual",
                    }
                ),
                json.dumps(
                    {
                        "timestamp": "2026-12-08T10:20:00Z",
                        "event": "rework",
                        "agent_id": "worker-a",
                        "module": "solver",
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    single = collect_session_events(agent_a, run_id="E-001")
    assert [e.kind for e in single] == ["session_activity", "merge_conflict", "rework"]
    assert single[0].agent_id == "worker-a"
    assert single[0].module == "solver"
    assert single[0].files == ("solver/pressure.py",)
    assert single[2].files == ()  # Empty optional field stays empty, not rejected.

    from_dir = collect_session_dir(session_dir, run_id="E-001")
    assert from_dir == single


def test_collect_pytest_junit_emits_test_run_and_semantic_rework(tmp_path: Path) -> None:
    junit_xml = tmp_path / "junit.xml"
    junit_xml.write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="pytest" tests="2" errors="0" failures="1" skipped="0" time="0.42" timestamp="2026-12-08T10:30:00Z">
    <testcase classname="tests.test_poiseuille" name="test_parabolic_profile" file="tests/test_poiseuille.py" time="0.12" />
    <testcase classname="tests.test_cavity" name="test_ghia_re100" file="tests/test_cavity.py" time="0.30">
      <failure message="RMSE 0.042 exceeded 0.01">AssertionError</failure>
    </testcase>
  </testsuite>
</testsuites>
""",
        encoding="utf-8",
    )

    events = collect_pytest_junit(junit_xml, run_id="E-001")
    assert len(events) == 2
    summary, rework = events
    assert summary.stream == "tests"
    assert summary.kind == "test_run"
    assert summary.metadata["passed"] == 1
    assert summary.metadata["failures"] == 1
    assert summary.metadata["all_passed"] is False

    assert rework.stream == "tests"
    assert rework.kind == "rework"
    assert rework.metadata["conflict_type"] == "semantic"
    assert rework.metadata["testcase"] == "test_ghia_re100"
    assert rework.files == ("tests/test_cavity.py",)


def test_collect_run_telemetry_combines_streams_and_flags_incomplete_runs(tmp_path: Path) -> None:
    repo = tmp_path / "solver-run"
    _init_sample_repo(repo)
    session_file = tmp_path / "worker-1.jsonl"
    session_file.write_text(
        json.dumps(
            {
                "timestamp": "2026-12-08T10:05:00Z",
                "type": "tool_use",
                "file_path": "solver/poisson.py",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    junit_xml = tmp_path / "junit.xml"
    junit_xml.write_text(
        '<testsuite name="pytest" tests="1" errors="0" failures="0" skipped="0" time="0.1" timestamp="2026-12-08T10:10:00Z">'
        '<testcase classname="tests.test_smoke" name="test_ok" file="tests/test_smoke.py" time="0.1" />'
        "</testsuite>",
        encoding="utf-8",
    )

    out_log = tmp_path / "raw" / "E-001.jsonl"
    events, completeness = collect_run_telemetry(
        "E-001",
        repo,
        session_logs=[session_file],
        junit_xml_paths=[junit_xml],
        output_jsonl=out_log,
    )
    assert completeness.is_complete is True
    assert completeness.missing_streams == ()
    assert set(completeness.present_streams) == {"git", "session", "tests", "worktree"}
    assert read_event_log(out_log) == events

    # Omitting session and tests flags them explicitly rather than dropping the run.
    partial_events, partial_status = collect_run_telemetry("E-002", repo)
    assert len(partial_events) >= 1
    assert partial_status.is_complete is False
    assert partial_status.missing_streams == ("session", "tests")


def test_collect_tags_seed_commit_and_maps_single_worker_git_author(tmp_path: Path) -> None:
    repo = tmp_path / "solver-run"
    repo.mkdir()
    seed_env = os.environ.copy()
    seed_env.update(
        {
            "GIT_CONFIG_COUNT": "4",
            "GIT_CONFIG_KEY_0": "commit.gpgsign",
            "GIT_CONFIG_VALUE_0": "false",
            "GIT_CONFIG_KEY_1": "core.hooksPath",
            "GIT_CONFIG_VALUE_1": ".git/hooks",
            "GIT_CONFIG_KEY_2": "user.name",
            "GIT_CONFIG_VALUE_2": "Starling Provisioner",
            "GIT_CONFIG_KEY_3": "user.email",
            "GIT_CONFIG_VALUE_3": "runner@example.invalid",
        }
    )
    subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], env=seed_env, check=True)
    (repo / "README.md").write_text("seed\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "README.md"], env=seed_env, check=True)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "chore: seed Track A CFD solver starter"],
        env=seed_env,
        check=True,
    )

    worker_env = _isolated_git_env()
    (repo / "solver.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "solver.py"], env=worker_env, check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "feat: solver"], env=worker_env, check=True)

    session_file = tmp_path / "worker-1.jsonl"
    session_file.write_text(
        json.dumps(
            {
                "timestamp": "2026-12-08T10:05:00Z",
                "type": "tool_use",
                "agent_id": "worker-1",
                "file_path": "solver.py",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    events, _ = collect_run_telemetry(
        "E-001",
        repo,
        session_logs=[session_file],
        expected_workers=1,
    )
    git_events = [e for e in events if e.stream == "git"]
    assert len(git_events) == 2
    seed_ev = next(e for e in git_events if e.metadata.get("is_seed"))
    work_ev = next(e for e in git_events if not e.metadata.get("is_seed"))
    assert seed_ev.agent_id == "Starling Provisioner"
    assert work_ev.agent_id == "worker-1"
    assert work_ev.metadata["git_author"] == "Synthetic Agent"
    snap_events = [e for e in events if e.stream == "worktree"]
    assert all(e.metadata.get("is_snapshot") is True for e in snap_events)
