"""Tests for event validation and missing-telemetry flagging."""

from __future__ import annotations

import pytest

from starling.schema import SchemaError, assess_completeness, validate_event


def _base_record(**overrides: object) -> dict[str, object]:
    record: dict[str, object] = {
        "run_id": "E-001",
        "timestamp": "2026-12-08T10:00:00Z",
        "stream": "git",
        "kind": "commit_merged",
        "agent_id": "worker-1",
        "module": "solver",
    }
    record.update(overrides)
    return record


def test_validate_event_allows_empty_optional_fields() -> None:
    event = validate_event(_base_record())
    assert event.files == ()
    assert event.metadata == {}


def test_validate_event_rejects_bad_timestamp_and_unknown_stream() -> None:
    with pytest.raises(SchemaError, match="timestamp"):
        validate_event(_base_record(timestamp="not-a-date"))

    with pytest.raises(SchemaError, match="stream"):
        validate_event(_base_record(stream="metrics"))


def test_assess_completeness_flags_missing_streams_without_dropping_run() -> None:
    events = [
        validate_event(_base_record(stream="git", kind="commit_merged")),
        validate_event(_base_record(stream="tests", kind="test_run")),
    ]
    status = assess_completeness("E-001", events)
    assert status.run_id == "E-001"
    assert status.event_count == 2
    assert status.present_streams == ("git", "tests")
    assert status.missing_streams == ("session",)
    assert status.is_complete is False


def test_assess_completeness_marks_complete_when_all_required_streams_exist() -> None:
    events = [
        validate_event(_base_record(stream="git", kind="commit_merged")),
        validate_event(_base_record(stream="session", kind="session_activity")),
        validate_event(_base_record(stream="tests", kind="test_run")),
    ]
    status = assess_completeness("E-001", events)
    assert status.is_complete is True
    assert status.missing_streams == ()
