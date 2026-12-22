"""Export adapters for Claude Code and Antigravity local JSONL transcripts.

Converts real local agent transcripts into minimal, normalized Starling session
JSONL logs (timestamps, agent/session IDs, tool names, repo-relative file paths,
and token counts) without copying conversation prose or private prompt text.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Mapping


def _decode_maybe_json_str(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if not stripped:
        return None
    if len(stripped) >= 2 and stripped[0] == '"' and stripped[-1] == '"':
        try:
            decoded = json.loads(stripped)
            if isinstance(decoded, str):
                return decoded.strip() or None
        except json.JSONDecodeError:
            pass
    return stripped


def _normalize_repo_path(raw_path: str, repo_root: Path | None) -> str | None:
    cleaned = raw_path.strip().replace("\\", "/")
    if not cleaned:
        return None
    if repo_root is None:
        return cleaned

    root_norm = str(repo_root.resolve()).replace("\\", "/").rstrip("/")
    candidate = Path(raw_path)
    if candidate.is_absolute():
        cand_norm = str(candidate.resolve()).replace("\\", "/")
        if cand_norm.lower().startswith(root_norm.lower() + "/"):
            return cand_norm[len(root_norm) + 1 :]
        return None
    return cleaned.lstrip("./")


def _extract_paths_from_mapping(
    mapping: Mapping[str, Any],
    repo_root: Path | None,
) -> list[str]:
    paths: list[str] = []
    for key in ("Path", "TargetFile", "file_path", "path", "notebook_path", "target_file"):
        decoded = _decode_maybe_json_str(mapping.get(key))
        if decoded:
            norm = _normalize_repo_path(decoded, repo_root)
            if norm:
                paths.append(norm)
    return list(dict.fromkeys(paths))


def detect_transcript_format(path: Path | str) -> str:
    """Detect whether a JSONL file is an Antigravity, Claude Code, or Starling session log."""
    source = Path(path)
    with source.open("r", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if not stripped:
                continue
            try:
                obj = json.loads(stripped)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, Mapping):
                continue
            if "step_index" in obj or ("created_at" in obj and "type" in obj):
                return "antigravity"
            if "sessionId" in obj or ("message" in obj and isinstance(obj.get("message"), Mapping)):
                return "claude_code"
            if "timestamp" in obj and ("kind" in obj or "event" in obj or "tool_name" in obj):
                return "starling_session"
    raise ValueError(f"Could not detect transcript format for {source}.")


def _infer_command_kind(command: str | None) -> tuple[str, str | None]:
    if not command:
        return "session_activity", None
    lower = command.lower()
    if "git merge" in lower and "--abort" in lower:
        return "merge_conflict", "textual"
    if "git revert" in lower or "git reset --hard" in lower:
        return "rework", "semantic"
    return "session_activity", None


def parse_antigravity_transcript(
    path: Path | str,
    *,
    agent_id: str | None = None,
    repo_root: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Extract normalized session event records from an Antigravity transcript.jsonl."""
    source = Path(path)
    root = Path(repo_root) if repo_root is not None else None
    fallback_agent = agent_id or source.parent.parent.parent.name or source.stem
    records: list[dict[str, Any]] = []

    with source.open("r", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if not stripped:
                continue
            try:
                obj = json.loads(stripped)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, Mapping):
                continue
            if obj.get("type") != "PLANNER_RESPONSE":
                continue
            timestamp = obj.get("created_at")
            if not isinstance(timestamp, str) or not timestamp.strip():
                continue

            tool_calls = obj.get("tool_calls") or []
            token_meta: dict[str, Any] = {
                "surface": "antigravity",
                "step_index": obj.get("step_index"),
                "model": obj.get("model"),
                "input_tokens": obj.get("input_tokens"),
                "cache_read_tokens": obj.get("cache_read_tokens"),
                "output_tokens": obj.get("output_tokens"),
            }
            token_meta = {k: v for k, v in token_meta.items() if v is not None}

            if not tool_calls:
                records.append(
                    {
                        "timestamp": timestamp,
                        "agent_id": fallback_agent,
                        "kind": "session_activity",
                        "surface": "antigravity",
                        "files": [],
                        "metadata": token_meta,
                    }
                )
                continue

            for call in tool_calls:
                if not isinstance(call, Mapping):
                    continue
                tool_name = str(call.get("name") or "unknown")
                args = call.get("args") if isinstance(call.get("args"), Mapping) else {}
                files = _extract_paths_from_mapping(args, root)
                cmd_text = _decode_maybe_json_str(args.get("CommandLine"))
                kind, conflict_type = _infer_command_kind(cmd_text)

                meta = dict(token_meta)
                meta["tool_name"] = tool_name
                if conflict_type:
                    meta["conflict_type"] = conflict_type
                records.append(
                    {
                        "timestamp": timestamp,
                        "agent_id": fallback_agent,
                        "kind": kind,
                        "surface": "antigravity",
                        "tool_name": tool_name,
                        "files": files,
                        "metadata": meta,
                    }
                )
    return records


def parse_claude_code_transcript(
    path: Path | str,
    *,
    agent_id: str | None = None,
    repo_root: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Extract normalized session event records from a Claude Code JSONL transcript."""
    source = Path(path)
    root = Path(repo_root) if repo_root is not None else None
    records: list[dict[str, Any]] = []

    with source.open("r", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if not stripped:
                continue
            try:
                obj = json.loads(stripped)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, Mapping):
                continue

            timestamp = obj.get("timestamp")
            if not isinstance(timestamp, str) or not timestamp.strip():
                continue

            resolved_agent = (
                agent_id
                or (str(obj["agentId"]) if obj.get("agentId") else None)
                or (str(obj["gitBranch"]) if obj.get("gitBranch") else None)
                or (str(obj["sessionId"]) if obj.get("sessionId") else None)
                or source.stem
            )
            message = obj.get("message")
            if not isinstance(message, Mapping):
                continue

            usage = message.get("usage") if isinstance(message.get("usage"), Mapping) else {}
            base_meta: dict[str, Any] = {
                "surface": "claude_code",
                "model": message.get("model"),
                "session_id": obj.get("sessionId"),
                "git_branch": obj.get("gitBranch"),
                "is_sidechain": obj.get("isSidechain"),
                "input_tokens": usage.get("input_tokens"),
                "cache_read_tokens": usage.get("cache_read_input_tokens"),
                "output_tokens": usage.get("output_tokens"),
            }
            base_meta = {k: v for k, v in base_meta.items() if v is not None}

            content = message.get("content")
            if not isinstance(content, list):
                continue

            emitted_any = False
            for block in content:
                if not isinstance(block, Mapping):
                    continue
                btype = block.get("type")
                if btype == "tool_use":
                    emitted_any = True
                    tool_name = str(block.get("name") or "unknown")
                    tool_input = block.get("input") if isinstance(block.get("input"), Mapping) else {}
                    files = _extract_paths_from_mapping(tool_input, root)
                    cmd_text = _decode_maybe_json_str(tool_input.get("command"))
                    kind, conflict_type = _infer_command_kind(cmd_text)
                    meta = dict(base_meta)
                    meta["tool_name"] = tool_name
                    if conflict_type:
                        meta["conflict_type"] = conflict_type
                    records.append(
                        {
                            "timestamp": timestamp,
                            "agent_id": resolved_agent,
                            "kind": kind,
                            "surface": "claude_code",
                            "tool_name": tool_name,
                            "files": files,
                            "metadata": meta,
                        }
                    )
                elif btype == "tool_result" and block.get("is_error") is True:
                    emitted_any = True
                    content_str = str(block.get("content") or "").lower()
                    is_conflict = "merge conflict" in content_str or "conflict (" in content_str
                    kind = "merge_conflict" if is_conflict else "rework"
                    meta = dict(base_meta)
                    meta["tool_error"] = True
                    meta["conflict_type"] = "textual" if is_conflict else "semantic"
                    records.append(
                        {
                            "timestamp": timestamp,
                            "agent_id": resolved_agent,
                            "kind": kind,
                            "surface": "claude_code",
                            "files": [],
                            "metadata": meta,
                        }
                    )

            if not emitted_any and obj.get("type") == "assistant":
                records.append(
                    {
                        "timestamp": timestamp,
                        "agent_id": resolved_agent,
                        "kind": "session_activity",
                        "surface": "claude_code",
                        "files": [],
                        "metadata": base_meta,
                    }
                )

    return records


def export_transcript_to_session_jsonl(
    source_path: Path | str,
    output_path: Path | str,
    *,
    fmt: str = "auto",
    agent_id: str | None = None,
    repo_root: Path | str | None = None,
) -> int:
    """Convert a local Claude Code or Antigravity transcript into a Starling session JSONL file."""
    source = Path(source_path)
    detected = detect_transcript_format(source) if fmt == "auto" else fmt

    if detected == "antigravity":
        records: Iterable[dict[str, Any]] = parse_antigravity_transcript(
            source, agent_id=agent_id, repo_root=repo_root
        )
    elif detected == "claude_code":
        records = parse_claude_code_transcript(source, agent_id=agent_id, repo_root=repo_root)
    elif detected == "starling_session":
        records = []
        with source.open("r", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    records.append(json.loads(line))
    else:
        raise ValueError(f"Unsupported transcript format: {detected!r}")

    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        for rec in records:
            handle.write(json.dumps(rec, sort_keys=True) + "\n")
            count += 1
    return count
