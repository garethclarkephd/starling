"""Telemetry ingestion and JSONL persistence for Starling runs."""

from __future__ import annotations

import json
import subprocess
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from starling.schema import (
    DEFAULT_REQUIRED_STREAMS,
    TelemetryCompleteness,
    TelemetryEvent,
    assess_completeness,
    validate_event,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _sort_key(event: TelemetryEvent) -> datetime:
    dt = datetime.fromisoformat(event.timestamp.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _module_from_files(files: Sequence[str], default_module: str) -> str:
    if not files:
        return default_module
    first_parts = files[0].replace("\\", "/").lstrip("./").split("/")
    if len(first_parts) > 1 and first_parts[0]:
        return first_parts[0]
    return default_module


def write_event_log(events: Iterable[TelemetryEvent], path: Path | str) -> int:
    """Write validated TelemetryEvent objects to a JSONL file."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        for event in events:
            handle.write(json.dumps(event.to_dict(), sort_keys=True) + "\n")
            count += 1
    return count


def read_event_log(path: Path | str) -> list[TelemetryEvent]:
    """Read and validate a JSONL telemetry log."""
    source = Path(path)
    events: list[TelemetryEvent] = []
    with source.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                raw = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_number} of {source}: {exc}") from exc
            events.append(validate_event(raw))
    return events


SEED_COMMIT_AUTHOR = "Starling Provisioner"
SEED_COMMIT_PREFIX = "chore: seed Track A"


def _is_seed_commit(author: str, subject: str) -> bool:
    return author == SEED_COMMIT_AUTHOR and subject.startswith(SEED_COMMIT_PREFIX)


def collect_git_commits(
    repo_path: Path | str,
    run_id: str,
    *,
    default_module: str = "root",
    author_agent_map: Mapping[str, str] | None = None,
) -> list[TelemetryEvent]:
    """Extract commit history from an isolated Track A solver repository."""
    repo = Path(repo_path)
    cmd = [
        "git",
        "-C",
        str(repo),
        "log",
        "--reverse",
        "-m",
        "--first-parent",
        "--name-only",
        "--format=__COMMIT__%n%H%n%P%n%aI%n%an%n%s",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    events: list[TelemetryEvent] = []
    blocks = [block.strip() for block in result.stdout.split("__COMMIT__") if block.strip()]
    for block in blocks:
        lines = block.splitlines()
        if len(lines) < 5:
            continue
        commit_hash = lines[0].strip()
        parents = [p for p in lines[1].strip().split() if p]
        iso_time = lines[2].strip()
        author = lines[3].strip()
        subject = lines[4].strip()
        touched = tuple(dict.fromkeys(line.strip() for line in lines[5:] if line.strip()))
        is_seed = _is_seed_commit(author, subject)
        mapped_agent = author if is_seed else (author_agent_map.get(author, author) if author_agent_map else author)
        meta: dict[str, Any] = {
            "commit": commit_hash,
            "subject": subject,
            "is_merge": len(parents) >= 2,
            "parent_count": len(parents),
        }
        if is_seed:
            meta["is_seed"] = True
        if mapped_agent != author:
            meta["git_author"] = author
        events.append(
            TelemetryEvent(
                run_id=run_id,
                timestamp=iso_time,
                stream="git",
                kind="commit_merged",
                agent_id=mapped_agent,
                module=_module_from_files(touched, default_module),
                files=touched,
                metadata=meta,
            )
        )
    return events


def collect_worktree_snapshot(
    repo_path: Path | str,
    run_id: str,
    *,
    timestamp: str | None = None,
    default_module: str = "workspace",
) -> list[TelemetryEvent]:
    """Capture active linked and main worktrees from `git worktree list --porcelain`."""
    repo = Path(repo_path)
    snap_time = timestamp or _utc_now_iso()
    cmd = ["git", "-C", str(repo), "worktree", "list", "--porcelain"]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)

    events: list[TelemetryEvent] = []
    blocks = [block.strip() for block in result.stdout.strip().split("\n\n") if block.strip()]
    for block in blocks:
        meta: dict[str, Any] = {}
        worktree_path = ""
        branch_name = ""
        for line in block.splitlines():
            if line.startswith("worktree "):
                worktree_path = line[len("worktree ") :].strip()
                meta["worktree_path"] = worktree_path
            elif line.startswith("HEAD "):
                meta["head"] = line[len("HEAD ") :].strip()
            elif line.startswith("branch "):
                branch_ref = line[len("branch ") :].strip()
                branch_name = branch_ref.removeprefix("refs/heads/")
                meta["branch"] = branch_name
            elif line == "detached":
                meta["detached"] = True
            elif line == "bare":
                meta["bare"] = True
            elif line.startswith("locked"):
                meta["locked"] = True
            elif line.startswith("prunable"):
                meta["prunable"] = True

        if not worktree_path:
            continue

        agent_id = branch_name or Path(worktree_path).name or "worktree"
        meta["is_snapshot"] = True
        events.append(
            validate_event(
                {
                    "run_id": run_id,
                    "timestamp": snap_time,
                    "stream": "worktree",
                    "kind": "worktree_created",
                    "agent_id": agent_id,
                    "module": default_module,
                    "files": [],
                    "metadata": meta,
                }
            )
        )
    return events


def collect_worktree_log(
    log_path: Path | str,
    run_id: str,
    *,
    default_module: str = "workspace",
) -> list[TelemetryEvent]:
    """Read a JSONL worktree lifecycle log (`worktree_created` / `worktree_removed`)."""
    source = Path(log_path)
    events: list[TelemetryEvent] = []
    with source.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                raw = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_number} of {source}: {exc}") from exc
            if not isinstance(raw, Mapping):
                raise ValueError(f"Expected JSON object on line {line_number} of {source}.")
            kind = str(raw.get("kind") or raw.get("event") or "worktree_created").strip()
            branch = raw.get("branch")
            wt_path = raw.get("worktree_path") or raw.get("path")
            agent_id = str(
                raw.get("agent_id")
                or branch
                or (Path(str(wt_path)).name if wt_path else "worktree")
            ).strip()
            meta = dict(raw.get("metadata") or {})
            if branch:
                meta.setdefault("branch", branch)
            if wt_path:
                meta.setdefault("worktree_path", str(wt_path))
            events.append(
                validate_event(
                    {
                        "run_id": str(raw.get("run_id") or run_id),
                        "timestamp": raw.get("timestamp"),
                        "stream": "worktree",
                        "kind": kind,
                        "agent_id": agent_id,
                        "module": str(raw.get("module") or default_module),
                        "files": list(raw.get("files") or ()),
                        "metadata": meta,
                    }
                )
            )
    return events


def _extract_session_files(raw: Mapping[str, Any]) -> tuple[str, ...]:
    collected: list[str] = []
    raw_files = raw.get("files")
    if isinstance(raw_files, (list, tuple)):
        collected.extend(str(item) for item in raw_files if isinstance(item, str) and item.strip())
    for key in ("file_path", "path", "target_file"):
        val = raw.get(key)
        if isinstance(val, str) and val.strip():
            collected.append(val.strip())
    tool_input = raw.get("tool_input")
    if isinstance(tool_input, Mapping):
        for key in ("file_path", "path", "Path", "TargetFile"):
            val = tool_input.get(key)
            if isinstance(val, str) and val.strip():
                collected.append(val.strip())
    return tuple(dict.fromkeys(collected))


def _infer_session_kind(raw: Mapping[str, Any]) -> str:
    explicit = raw.get("kind")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()
    event_type = str(raw.get("event") or raw.get("type") or "").strip().lower()
    if event_type in ("merge_conflict", "conflict"):
        return "merge_conflict"
    if event_type in ("rework", "retry", "revert", "rollback"):
        return "rework"
    return "session_activity"


def collect_session_events(
    log_path: Path | str,
    run_id: str,
    *,
    default_agent: str | None = None,
    default_module: str = "root",
) -> list[TelemetryEvent]:
    """Ingest a raw agent session JSONL transcript into validated session events."""
    source = Path(log_path)
    fallback_agent = default_agent or source.stem or "session"
    events: list[TelemetryEvent] = []
    with source.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                raw = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_number} of {source}: {exc}") from exc
            if not isinstance(raw, Mapping):
                raise ValueError(f"Expected JSON object on line {line_number} of {source}.")

            files = _extract_session_files(raw)
            agent_id = str(
                raw.get("agent_id")
                or raw.get("agent")
                or raw.get("sessionId")
                or fallback_agent
            ).strip()
            module = str(raw.get("module") or _module_from_files(files, default_module)).strip()
            kind = _infer_session_kind(raw)

            meta = dict(raw.get("metadata") or {})
            for passthrough in ("tool", "tool_name", "role", "type", "conflict_type", "surface"):
                if passthrough in raw and raw[passthrough] is not None:
                    meta.setdefault(passthrough, raw[passthrough])

            events.append(
                validate_event(
                    {
                        "run_id": str(raw.get("run_id") or run_id),
                        "timestamp": raw.get("timestamp"),
                        "stream": "session",
                        "kind": kind,
                        "agent_id": agent_id,
                        "module": module,
                        "files": list(files),
                        "metadata": meta,
                    }
                )
            )
    return events


def collect_session_dir(
    dir_path: Path | str,
    run_id: str,
    *,
    default_module: str = "root",
) -> list[TelemetryEvent]:
    """Ingest all `.jsonl` session logs inside a directory."""
    directory = Path(dir_path)
    events: list[TelemetryEvent] = []
    for path in sorted(directory.glob("*.jsonl")):
        events.extend(
            collect_session_events(
                path,
                run_id,
                default_agent=path.stem,
                default_module=default_module,
            )
        )
    return events


def collect_pytest_junit(
    xml_path: Path | str,
    run_id: str,
    *,
    timestamp: str | None = None,
    agent_id: str = "pytest",
    default_module: str = "tests",
    emit_failure_rework: bool = True,
) -> list[TelemetryEvent]:
    """Ingest a `pytest --junitxml` report into `tests` stream events."""
    source = Path(xml_path)
    tree = ET.parse(source)
    root = tree.getroot()

    suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
    events: list[TelemetryEvent] = []

    for suite in suites:
        suite_ts = suite.attrib.get("timestamp") or timestamp or _utc_now_iso()
        tests_count = int(suite.attrib.get("tests", "0"))
        failures_count = int(suite.attrib.get("failures", "0"))
        errors_count = int(suite.attrib.get("errors", "0"))
        skipped_count = int(suite.attrib.get("skipped", "0"))
        duration_s = float(suite.attrib.get("time", "0.0"))
        passed_count = max(0, tests_count - failures_count - errors_count - skipped_count)

        testcases = list(suite.findall("testcase"))
        suite_files: list[str] = []
        for tc in testcases:
            file_attr = tc.attrib.get("file")
            if file_attr:
                suite_files.append(file_attr)
        unique_files = tuple(dict.fromkeys(suite_files))

        events.append(
            validate_event(
                {
                    "run_id": run_id,
                    "timestamp": suite_ts,
                    "stream": "tests",
                    "kind": "test_run",
                    "agent_id": agent_id,
                    "module": _module_from_files(unique_files, default_module),
                    "files": list(unique_files),
                    "metadata": {
                        "suite": suite.attrib.get("name", "pytest"),
                        "tests": tests_count,
                        "passed": passed_count,
                        "failures": failures_count,
                        "errors": errors_count,
                        "skipped": skipped_count,
                        "duration_s": duration_s,
                        "all_passed": failures_count == 0 and errors_count == 0,
                    },
                }
            )
        )

        if not emit_failure_rework:
            continue

        for tc in testcases:
            failure_el = tc.find("failure")
            error_el = tc.find("error")
            if failure_el is None and error_el is None:
                continue
            outcome_el = failure_el if failure_el is not None else error_el
            tc_file = tc.attrib.get("file")
            tc_files = (tc_file,) if tc_file else ()
            classname = tc.attrib.get("classname", "")
            tc_module = (
                _module_from_files(tc_files, default_module)
                if tc_files
                else (classname.split(".")[0] if classname else default_module)
            )
            events.append(
                validate_event(
                    {
                        "run_id": run_id,
                        "timestamp": suite_ts,
                        "stream": "tests",
                        "kind": "rework",
                        "agent_id": agent_id,
                        "module": tc_module,
                        "files": list(tc_files),
                        "metadata": {
                            "source": "pytest_failure" if failure_el is not None else "pytest_error",
                            "conflict_type": "semantic",
                            "classname": classname,
                            "testcase": tc.attrib.get("name", ""),
                            "message": (outcome_el.attrib.get("message") or "").strip()
                            if outcome_el is not None
                            else "",
                        },
                    }
                )
            )

    return events


def _remap_single_worker_git_commits(
    events: list[TelemetryEvent],
    worker_agent_id: str,
) -> list[TelemetryEvent]:
    remapped: list[TelemetryEvent] = []
    for event in events:
        if (
            event.stream == "git"
            and not event.metadata.get("is_seed")
            and event.agent_id != SEED_COMMIT_AUTHOR
            and event.agent_id != worker_agent_id
        ):
            meta = dict(event.metadata)
            meta.setdefault("git_author", event.agent_id)
            remapped.append(
                TelemetryEvent(
                    run_id=event.run_id,
                    timestamp=event.timestamp,
                    stream=event.stream,
                    kind=event.kind,
                    agent_id=worker_agent_id,
                    module=event.module,
                    files=event.files,
                    metadata=meta,
                )
            )
        else:
            remapped.append(event)
    return remapped


def collect_run_telemetry(
    run_id: str,
    repo_path: Path | str,
    *,
    worktree_log: Path | str | None = None,
    include_worktree_snapshot: bool = True,
    session_logs: Sequence[Path | str] | Path | str | None = None,
    junit_xml_paths: Sequence[Path | str] | None = None,
    output_jsonl: Path | str | None = None,
    required_streams: Iterable[str] = DEFAULT_REQUIRED_STREAMS,
    author_agent_map: Mapping[str, str] | None = None,
    expected_workers: int | None = None,
) -> tuple[list[TelemetryEvent], TelemetryCompleteness]:
    """Run all configured collectors for a Track A repo and flag missing streams."""
    events: list[TelemetryEvent] = []
    events.extend(collect_git_commits(repo_path, run_id, author_agent_map=author_agent_map))

    if worktree_log is not None:
        events.extend(collect_worktree_log(worktree_log, run_id))
    elif include_worktree_snapshot:
        events.extend(collect_worktree_snapshot(repo_path, run_id))

    if session_logs is not None:
        if isinstance(session_logs, (Path, str)):
            session_path = Path(session_logs)
            if session_path.is_dir():
                events.extend(collect_session_dir(session_path, run_id))
            else:
                events.extend(collect_session_events(session_path, run_id))
        else:
            for item in session_logs:
                p = Path(item)
                if p.is_dir():
                    events.extend(collect_session_dir(p, run_id))
                else:
                    events.extend(collect_session_events(p, run_id))

    if expected_workers == 1 and not author_agent_map:
        session_agents = {e.agent_id for e in events if e.stream == "session"}
        if len(session_agents) == 1:
            events = _remap_single_worker_git_commits(events, next(iter(session_agents)))

    if junit_xml_paths is not None:
        for xml_path in junit_xml_paths:
            events.extend(collect_pytest_junit(xml_path, run_id))

    events.sort(key=_sort_key)

    if output_jsonl is not None:
        write_event_log(events, output_jsonl)

    completeness = assess_completeness(run_id, events, required_streams=required_streams)
    return events, completeness
