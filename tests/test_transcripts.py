"""Tests for Claude Code and Antigravity local transcript export adapters."""

from __future__ import annotations

import json
from pathlib import Path

from starling.ingest import collect_session_events
from starling.transcripts import (
    detect_transcript_format,
    export_transcript_to_session_jsonl,
)


def test_export_antigravity_transcript_decodes_quoted_args_and_relativises_paths(tmp_path: Path) -> None:
    repo = tmp_path / "solver-repo"
    repo.mkdir()
    src = tmp_path / "transcript.jsonl"
    src.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "step_index": 0,
                        "source": "USER_EXPLICIT",
                        "type": "USER_INPUT",
                        "created_at": "2026-12-08T10:00:00Z",
                        "content": "Secret user prompt text that must not be exported.",
                    }
                ),
                json.dumps(
                    {
                        "step_index": 1,
                        "source": "MODEL",
                        "type": "PLANNER_RESPONSE",
                        "created_at": "2026-12-08T10:01:00Z",
                        "model": "gemini-4-neon-high",
                        "input_tokens": 1200,
                        "cache_read_tokens": 9000,
                        "output_tokens": 250,
                        "tool_calls": [
                            {
                                "name": "edit_file",
                                "args": {
                                    "Path": json.dumps(str(repo / "cfd_solver" / "api.py")),
                                },
                            },
                            {
                                "name": "read_file",
                                "args": {
                                    "Path": json.dumps("C:/Users/example/outside.txt"),
                                },
                            },
                            {
                                "name": "run_command",
                                "args": {
                                    "CommandLine": json.dumps("git merge --abort"),
                                },
                            },
                        ],
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    assert detect_transcript_format(src) == "antigravity"
    out = tmp_path / "sessions" / "agy-worker.jsonl"
    exported = export_transcript_to_session_jsonl(src, out, agent_id="agy-worker", repo_root=repo)
    assert exported == 3
    raw_text = out.read_text(encoding="utf-8")
    assert "Secret user prompt" not in raw_text

    events = collect_session_events(out, run_id="E-001")
    assert len(events) == 3
    assert events[0].files == ("cfd_solver/api.py",)
    assert events[0].module == "cfd_solver"
    assert events[0].metadata["cache_read_tokens"] == 9000
    assert events[1].files == ()  # External file outside repo_root is filtered out
    assert events[2].kind == "merge_conflict"
    assert events[2].metadata["conflict_type"] == "textual"


def test_export_claude_code_transcript_extracts_tool_uses_and_errors(tmp_path: Path) -> None:
    repo = tmp_path / "solver-repo"
    repo.mkdir()
    src = tmp_path / "claude-session.jsonl"
    src.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "timestamp": "2026-12-08T10:05:00Z",
                        "sessionId": "sess-123",
                        "gitBranch": "gcpc/poisson",
                        "type": "assistant",
                        "message": {
                            "role": "assistant",
                            "model": "claude-opus-4-6",
                            "usage": {
                                "input_tokens": 500,
                                "cache_read_input_tokens": 12000,
                                "output_tokens": 180,
                            },
                            "content": [
                                {"type": "text", "text": "Private reasoning text"},
                                {
                                    "type": "tool_use",
                                    "name": "Edit",
                                    "input": {"file_path": str(repo / "cfd_solver" / "poisson.py")},
                                },
                            ],
                        },
                    }
                ),
                json.dumps(
                    {
                        "timestamp": "2026-12-08T10:06:00Z",
                        "sessionId": "sess-123",
                        "gitBranch": "gcpc/poisson",
                        "type": "user",
                        "message": {
                            "role": "user",
                            "content": [
                                {
                                    "type": "tool_result",
                                    "is_error": True,
                                    "content": "CONFLICT (content): Merge conflict in cfd_solver/api.py",
                                }
                            ],
                        },
                    }
                ),
                json.dumps(
                    {
                        "timestamp": "2026-12-08T10:07:00Z",
                        "sessionId": "sess-123",
                        "gitBranch": "gcpc/poisson",
                        "type": "user",
                        "message": {
                            "role": "user",
                            "content": [
                                {
                                    "type": "tool_result",
                                    "is_error": True,
                                    "content": "AssertionError: test_poiseuille failed",
                                }
                            ],
                        },
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    assert detect_transcript_format(src) == "claude_code"
    out = tmp_path / "sessions" / "claude-worker.jsonl"
    exported = export_transcript_to_session_jsonl(src, out, repo_root=repo)
    assert exported == 3
    assert "Private reasoning text" not in out.read_text(encoding="utf-8")

    events = collect_session_events(out, run_id="E-001")
    assert [e.kind for e in events] == ["session_activity", "merge_conflict", "rework"]
    assert events[0].agent_id == "gcpc/poisson"
    assert events[0].files == ("cfd_solver/poisson.py",)
    assert events[0].metadata["cache_read_tokens"] == 12000
    assert events[1].metadata["conflict_type"] == "textual"
    assert events[2].metadata["conflict_type"] == "semantic"
