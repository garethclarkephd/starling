"""Validated JSONL event schema and telemetry completeness checks."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Iterable, Mapping

ALLOWED_STREAMS = frozenset({"git", "worktree", "session", "tests"})
ALLOWED_KINDS = frozenset(
    {
        "commit_merged",
        "worktree_created",
        "worktree_removed",
        "session_activity",
        "test_run",
        "merge_conflict",
        "rework",
    }
)
DEFAULT_REQUIRED_STREAMS = ("git", "session", "tests")


class SchemaError(ValueError):
    """Raised when a telemetry record violates the Starling event schema."""


@dataclass(frozen=True)
class TelemetryEvent:
    """Single validated event collected from a Track A swarm run.

    Optional fields (`files`, `metadata`) may legitimately be empty when the
    source stream does not capture them; an empty optional field is not treated
    as missing telemetry.
    """

    run_id: str
    timestamp: str
    stream: str
    kind: str
    agent_id: str
    module: str
    files: tuple[str, ...] = ()
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "timestamp": self.timestamp,
            "stream": self.stream,
            "kind": self.kind,
            "agent_id": self.agent_id,
            "module": self.module,
            "files": list(self.files),
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True)
class TelemetryCompleteness:
    """Completeness report for a single run; incomplete runs are flagged, never dropped."""

    run_id: str
    present_streams: tuple[str, ...]
    missing_streams: tuple[str, ...]
    event_count: int

    @property
    def is_complete(self) -> bool:
        return len(self.missing_streams) == 0


def _require_nonempty_str(raw: Mapping[str, Any], key: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value.strip():
        raise SchemaError(f"Field '{key}' must be a non-empty string.")
    return value.strip()


def validate_event(raw: Mapping[str, Any]) -> TelemetryEvent:
    """Validate a raw mapping and return a normalized TelemetryEvent."""
    if not isinstance(raw, Mapping):
        raise SchemaError("Telemetry event must be a mapping.")

    run_id = _require_nonempty_str(raw, "run_id")
    timestamp = _require_nonempty_str(raw, "timestamp")
    try:
        datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError as exc:
        raise SchemaError(f"Field 'timestamp' is not valid ISO-8601: {timestamp!r}") from exc

    stream = _require_nonempty_str(raw, "stream")
    if stream not in ALLOWED_STREAMS:
        raise SchemaError(f"Unsupported stream {stream!r}; expected one of {sorted(ALLOWED_STREAMS)}.")

    kind = _require_nonempty_str(raw, "kind")
    if kind not in ALLOWED_KINDS:
        raise SchemaError(f"Unsupported kind {kind!r}; expected one of {sorted(ALLOWED_KINDS)}.")

    agent_id = _require_nonempty_str(raw, "agent_id")
    module = _require_nonempty_str(raw, "module")

    raw_files = raw.get("files", ())
    if raw_files is None:
        files: tuple[str, ...] = ()
    elif isinstance(raw_files, (list, tuple)) and all(isinstance(item, str) for item in raw_files):
        files = tuple(raw_files)
    else:
        raise SchemaError("Field 'files' must be a list of file path strings.")

    raw_metadata = raw.get("metadata", {})
    if raw_metadata is None:
        metadata: dict[str, Any] = {}
    elif isinstance(raw_metadata, Mapping):
        metadata = dict(raw_metadata)
    else:
        raise SchemaError("Field 'metadata' must be a mapping.")

    return TelemetryEvent(
        run_id=run_id,
        timestamp=timestamp,
        stream=stream,
        kind=kind,
        agent_id=agent_id,
        module=module,
        files=files,
        metadata=metadata,
    )


def assess_completeness(
    run_id: str,
    events: Iterable[TelemetryEvent],
    required_streams: Iterable[str] = DEFAULT_REQUIRED_STREAMS,
) -> TelemetryCompleteness:
    """Flag missing required telemetry streams for a run without discarding it."""
    required = tuple(required_streams)
    matching = [event for event in events if event.run_id == run_id]
    present = tuple(sorted({event.stream for event in matching}))
    present_set = set(present)
    missing = tuple(sorted(stream for stream in required if stream not in present_set))
    return TelemetryCompleteness(
        run_id=run_id,
        present_streams=present,
        missing_streams=missing,
        event_count=len(matching),
    )
