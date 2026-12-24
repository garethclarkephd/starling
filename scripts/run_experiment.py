"""Deterministic experiment runner for Starling Track A provisioning and Track B analysis.

Subcommands:
    provision       Copy targets/cfd-solver/starter/ into a fresh repo outside starling.
    worktree-add    Create a linked worktree in a Track A repo and log worktree_created.
    worktree-remove Remove a linked worktree in a Track A repo and log worktree_removed.
    grade           Run hidden staff/test_benchmarks.py externally against a fresh repo.
    export-session  Export a Claude Code or Antigravity transcript to session JSONL.
    collect         Ingest git, worktree, session, and pytest JUnit logs into JSONL.
    analyse         Slice windows, run LORO cross-validation, and render results.md.
    finish          Chain grade, export-session, collect, and analyse for a completed run.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from starling.analysis import (  # noqa: E402
    evaluate_loro,
    render_experiment_results,
    slice_run_windows,
    write_derived_windows,
)
from starling.ingest import collect_run_telemetry, read_event_log  # noqa: E402
from starling.schema import assess_completeness  # noqa: E402
from starling.transcripts import (  # noqa: E402
    detect_transcript_format,
    export_transcript_to_session_jsonl,
    parse_antigravity_transcript,
    parse_claude_code_transcript,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _load_config(experiment_dir: Path) -> dict[str, Any]:
    config_path = experiment_dir / "config.json"
    if not config_path.is_file():
        raise FileNotFoundError(f"Experiment config not found: {config_path}")
    return json.loads(config_path.read_text(encoding="utf-8"))


def _resolve_repo_path(repo_root: Path, rel_or_abs: str) -> Path:
    candidate = Path(rel_or_abs)
    return candidate if candidate.is_absolute() else (repo_root / candidate)


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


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
            "GIT_CONFIG_VALUE_2": "Starling Provisioner",
            "GIT_CONFIG_KEY_3": "user.email",
            "GIT_CONFIG_VALUE_3": "starling-runner@example.invalid",
        }
    )
    return env


def _parse_staff_pass_rate(xml_path: Path) -> str:
    if not xml_path.is_file():
        return "n/a"
    root = ET.parse(xml_path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
    tests = sum(int(s.attrib.get("tests", "0")) for s in suites)
    failures = sum(int(s.attrib.get("failures", "0")) for s in suites)
    errors = sum(int(s.attrib.get("errors", "0")) for s in suites)
    skipped = sum(int(s.attrib.get("skipped", "0")) for s in suites)
    passed = max(0, tests - failures - errors - skipped)
    return f"{passed}/{tests}"


def cmd_provision(args: argparse.Namespace, repo_root: Path) -> int:
    experiment_dir = _resolve_repo_path(repo_root, args.experiment)
    cfg = _load_config(experiment_dir)
    starter_dir = _resolve_repo_path(repo_root, cfg["starter_path"])
    raw_dir = _resolve_repo_path(repo_root, cfg["raw_output_dir"]) / args.run_id
    dest = Path(args.dest).resolve()

    if _is_within(dest, repo_root):
        raise ValueError(
            f"Refusing to provision solver repo inside starling repository ({repo_root}): {dest}"
        )
    if dest.exists() and any(dest.iterdir()):
        raise FileExistsError(f"Destination already exists and is non-empty: {dest}")

    shutil.copytree(starter_dir, dest, dirs_exist_ok=True)
    if (dest / "staff").exists():
        raise RuntimeError("Isolation violation: staff/ found in provisioned starter repo.")

    env = _isolated_git_env()
    subprocess.run(["git", "-C", str(dest), "init", "-b", "main"], env=env, check=True)
    subprocess.run(["git", "-C", str(dest), "add", "."], env=env, check=True)
    subprocess.run(
        ["git", "-C", str(dest), "commit", "-m", "chore: seed Track A CFD solver starter"],
        env=env,
        check=True,
    )

    (raw_dir / "sessions").mkdir(parents=True, exist_ok=True)
    (raw_dir / "junit").mkdir(parents=True, exist_ok=True)
    meta = {
        "experiment_id": cfg["experiment_id"],
        "run_id": args.run_id,
        "workers": args.workers,
        "repo_path": str(dest),
        "provisioned_at": _utc_now_iso(),
    }
    (raw_dir / "run_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(meta, indent=2))
    return 0


def _append_worktree_event(raw_dir: Path, payload: dict[str, Any]) -> Path:
    raw_dir.mkdir(parents=True, exist_ok=True)
    log_path = raw_dir / "worktrees.jsonl"
    with log_path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(payload, sort_keys=True) + "\n")
    return log_path


def cmd_worktree_add(args: argparse.Namespace, repo_root: Path) -> int:
    experiment_dir = _resolve_repo_path(repo_root, args.experiment)
    cfg = _load_config(experiment_dir)
    raw_dir = _resolve_repo_path(repo_root, cfg["raw_output_dir"]) / args.run_id
    solver_repo = Path(args.repo).resolve()
    wt_dest = Path(args.dest).resolve()

    if _is_within(wt_dest, repo_root):
        raise ValueError(
            f"Refusing to create Track A worktree inside starling repository ({repo_root}): {wt_dest}"
        )

    env = _isolated_git_env()
    agent_id = args.agent_id or args.branch
    subprocess.run(
        ["git", "-C", str(solver_repo), "worktree", "add", str(wt_dest), "-b", args.branch, args.base],
        env=env,
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(solver_repo), "config", "extensions.worktreeConfig", "true"],
        env=env,
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(wt_dest), "config", "--worktree", "user.name", agent_id],
        env=env,
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(wt_dest), "config", "--worktree", "user.email", f"{agent_id}@starling.invalid"],
        env=env,
        check=True,
    )
    payload = {
        "run_id": args.run_id,
        "timestamp": _utc_now_iso(),
        "event": "worktree_created",
        "agent_id": agent_id,
        "branch": args.branch,
        "worktree_path": str(wt_dest),
        "module": args.module,
        "git_author_set": agent_id,
    }
    log_path = _append_worktree_event(raw_dir, payload)
    print(json.dumps({**payload, "log_path": str(log_path)}, indent=2))
    return 0


def cmd_worktree_remove(args: argparse.Namespace, repo_root: Path) -> int:
    experiment_dir = _resolve_repo_path(repo_root, args.experiment)
    cfg = _load_config(experiment_dir)
    raw_dir = _resolve_repo_path(repo_root, cfg["raw_output_dir"]) / args.run_id
    solver_repo = Path(args.repo).resolve()
    wt_dest = Path(args.dest).resolve()

    env = _isolated_git_env()
    cmd = ["git", "-C", str(solver_repo), "worktree", "remove"]
    if args.force:
        cmd.append("--force")
    cmd.append(str(wt_dest))
    subprocess.run(cmd, env=env, check=True)

    payload = {
        "run_id": args.run_id,
        "timestamp": _utc_now_iso(),
        "event": "worktree_removed",
        "agent_id": args.agent_id or args.branch or wt_dest.name,
        "branch": args.branch or "",
        "worktree_path": str(wt_dest),
        "module": args.module,
    }
    log_path = _append_worktree_event(raw_dir, payload)
    print(json.dumps({**payload, "log_path": str(log_path)}, indent=2))
    return 0


def cmd_grade(args: argparse.Namespace, repo_root: Path) -> int:
    experiment_dir = _resolve_repo_path(repo_root, args.experiment)
    cfg = _load_config(experiment_dir)
    staff_tests = _resolve_repo_path(repo_root, cfg["staff_test_path"])
    raw_dir = _resolve_repo_path(repo_root, cfg["raw_output_dir"]) / args.run_id
    raw_dir.mkdir(parents=True, exist_ok=True)
    xml_out = raw_dir / "staff-junit.xml"

    env = os.environ.copy()
    env["STARLING_SOLVER_REPO"] = str(Path(args.repo).resolve())
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", str(staff_tests), "-v", f"--junitxml={xml_out}"],
        cwd=str(repo_root),
        env=env,
        check=False,
    )
    summary = {
        "run_id": args.run_id,
        "staff_pass_rate": _parse_staff_pass_rate(xml_out),
        "exit_code": proc.returncode,
        "junit_xml": str(xml_out),
        "graded_at": _utc_now_iso(),
    }
    (raw_dir / "staff_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


def cmd_export_session(args: argparse.Namespace, repo_root: Path) -> int:
    experiment_dir = _resolve_repo_path(repo_root, args.experiment)
    cfg = _load_config(experiment_dir)
    source = Path(args.source).resolve()
    detected = detect_transcript_format(source) if args.format == "auto" else args.format
    agent_id = args.agent_id or source.stem
    out_path = _resolve_repo_path(repo_root, cfg["raw_output_dir"]) / args.run_id / "sessions" / f"{agent_id}.jsonl"
    repo = Path(args.repo).resolve() if args.repo else None
    count = export_transcript_to_session_jsonl(
        source,
        out_path,
        fmt=detected,
        agent_id=agent_id,
        repo_root=repo,
    )
    payload = {
        "run_id": args.run_id,
        "format": detected,
        "agent_id": agent_id,
        "events_exported": count,
        "output_path": str(out_path),
    }
    print(json.dumps(payload, indent=2))
    return 0


def _parse_author_map(entries: Sequence[str] | None) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for entry in entries or ():
        if "=" not in entry:
            raise ValueError(f"Expected --author-map entry as 'Git Author=agent-id', got {entry!r}.")
        author, agent_id = entry.split("=", 1)
        mapping[author.strip()] = agent_id.strip()
    return mapping


def _load_run_workers(raw_dir: Path) -> int | None:
    meta_file = raw_dir / "run_meta.json"
    if not meta_file.is_file():
        return None
    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    workers = meta.get("workers")
    return int(workers) if isinstance(workers, (int, str)) and str(workers).isdigit() else None


def _export_merged_transcripts(
    sources: Sequence[Path],
    output_path: Path,
    *,
    fmt: str,
    agent_id: str,
    repo_root: Path | None,
) -> int:
    records: list[dict[str, Any]] = []
    for src in sources:
        detected = detect_transcript_format(src) if fmt == "auto" else fmt
        if detected == "antigravity":
            records.extend(parse_antigravity_transcript(src, agent_id=agent_id, repo_root=repo_root))
        elif detected == "claude_code":
            records.extend(parse_claude_code_transcript(src, agent_id=agent_id, repo_root=repo_root))
        elif detected == "starling_session":
            with src.open("r", encoding="utf-8") as handle:
                for line in handle:
                    if line.strip():
                        rec = json.loads(line)
                        rec["agent_id"] = agent_id
                        records.append(rec)
        else:
            raise ValueError(f"Unsupported transcript format: {detected!r}")
    records.sort(key=lambda r: str(r.get("timestamp", "")))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="\n") as handle:
        for rec in records:
            handle.write(json.dumps(rec, sort_keys=True) + "\n")
    return len(records)


def cmd_collect(args: argparse.Namespace, repo_root: Path) -> int:
    experiment_dir = _resolve_repo_path(repo_root, args.experiment)
    cfg = _load_config(experiment_dir)
    raw_dir = _resolve_repo_path(repo_root, cfg["raw_output_dir"]) / args.run_id
    raw_dir.mkdir(parents=True, exist_ok=True)

    session_inputs: list[Path] = []
    if args.session_logs:
        session_inputs.extend(Path(p) for p in args.session_logs)
    elif (raw_dir / "sessions").is_dir() and any((raw_dir / "sessions").glob("*.jsonl")):
        session_inputs.append(raw_dir / "sessions")

    junit_inputs: list[Path] = []
    if args.junit_xml:
        junit_inputs.extend(Path(p) for p in args.junit_xml)
    else:
        if (raw_dir / "junit").is_dir():
            junit_inputs.extend(sorted((raw_dir / "junit").glob("*.xml")))
        if (raw_dir / "staff-junit.xml").is_file():
            junit_inputs.append(raw_dir / "staff-junit.xml")

    worktree_log = Path(args.worktree_log) if args.worktree_log else None
    if worktree_log is None and (raw_dir / "worktrees.jsonl").is_file():
        worktree_log = raw_dir / "worktrees.jsonl"

    author_map = _parse_author_map(getattr(args, "author_map", None))
    expected_workers = _load_run_workers(raw_dir)

    output_jsonl = raw_dir / "events.jsonl"
    events, status = collect_run_telemetry(
        args.run_id,
        Path(args.repo),
        worktree_log=worktree_log,
        session_logs=session_inputs or None,
        junit_xml_paths=junit_inputs or None,
        output_jsonl=output_jsonl,
        required_streams=cfg.get("required_streams", ("git", "session", "tests")),
        author_agent_map=author_map or None,
        expected_workers=expected_workers,
    )

    completeness_payload = {
        "run_id": status.run_id,
        "event_count": status.event_count,
        "present_streams": list(status.present_streams),
        "missing_streams": list(status.missing_streams),
        "is_complete": status.is_complete,
        "collected_at": _utc_now_iso(),
    }
    (raw_dir / "completeness.json").write_text(
        json.dumps(completeness_payload, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(completeness_payload, indent=2))
    return 0


def cmd_analyse(args: argparse.Namespace, repo_root: Path) -> int:
    experiment_dir = _resolve_repo_path(repo_root, args.experiment)
    cfg = _load_config(experiment_dir)
    raw_root = _resolve_repo_path(repo_root, cfg["raw_output_dir"])
    derived_out = _resolve_repo_path(repo_root, cfg["derived_output_path"])
    window_hours = float(cfg.get("window_hours", 0.25))
    required_streams = tuple(cfg.get("required_streams", ("git", "session", "tests")))
    eval_cfg = cfg.get("evaluation", {})

    windows_by_run = {}
    completeness_by_run = {}
    excluded_runs: dict[str, str] = {}
    run_rows: list[dict[str, Any]] = []
    all_windows = []

    if raw_root.is_dir():
        for run_dir in sorted(p for p in raw_root.iterdir() if p.is_dir()):
            events_file = run_dir / "events.jsonl"
            if not events_file.is_file():
                continue
            run_id = run_dir.name
            events = read_event_log(events_file)
            status = assess_completeness(run_id, events, required_streams=required_streams)
            windows = slice_run_windows(events, window_hours=window_hours)

            windows_by_run[run_id] = windows
            completeness_by_run[run_id] = status
            all_windows.extend(windows)

            meta_file = run_dir / "run_meta.json"
            meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.is_file() else {}
            workers = meta.get("workers", "?")
            is_excluded = bool(meta.get("exclude_from_primary"))
            exclusion_reason = str(meta.get("exclusion_reason") or "")
            if is_excluded:
                excluded_runs[run_id] = exclusion_reason or "excluded from primary LORO"
            staff_file = run_dir / "staff_summary.json"
            if staff_file.is_file():
                staff_rate = json.loads(staff_file.read_text(encoding="utf-8")).get("staff_pass_rate", "n/a")
            else:
                staff_rate = _parse_staff_pass_rate(run_dir / "staff-junit.xml")

            active_count = sum(1 for w in windows if not w.is_stall and w.metrics.flux > 0)
            stall_count = sum(1 for w in windows if w.is_stall)
            run_rows.append(
                {
                    "run_id": run_id,
                    "workers": workers,
                    "is_complete": status.is_complete,
                    "excluded_from_primary": is_excluded,
                    "exclusion_reason": exclusion_reason,
                    "missing_streams": status.missing_streams,
                    "active_windows": active_count,
                    "stall_windows": stall_count,
                    "staff_pass_rate": staff_rate,
                }
            )

    write_derived_windows(all_windows, derived_out)

    evaluation = evaluate_loro(
        windows_by_run,
        completeness_by_run,
        excluded_runs=excluded_runs or None,
        min_relative_rmse_improvement=float(eval_cfg.get("min_relative_rmse_improvement", 0.10)),
        min_held_out_runs_won=int(eval_cfg.get("min_held_out_runs_won", 4)),
        min_active_flux_windows=int(eval_cfg.get("min_active_flux_windows", 12)),
        max_density_pressure_abs_corr=float(eval_cfg.get("max_density_pressure_abs_corr", 0.90)),
    )

    markdown = render_experiment_results(
        experiment_id=cfg["experiment_id"],
        hypothesis_id=cfg["hypothesis_id"],
        run_rows=run_rows,
        evaluation=evaluation,
    )
    if args.write_results:
        (experiment_dir / "results.md").write_text(markdown, encoding="utf-8")

    summary = {
        "experiment_id": cfg["experiment_id"],
        "derived_windows_written": len(all_windows),
        "derived_output_path": str(derived_out),
        "complete_runs": list(evaluation.complete_runs),
        "flagged_incomplete_runs": {k: list(v) for k, v in evaluation.flagged_incomplete_runs.items()},
        "excluded_runs": dict(evaluation.excluded_runs),
        "active_flux_windows": evaluation.active_flux_windows,
        "stall_windows": evaluation.stall_windows,
        "flow_loro_rmse": evaluation.flow.pooled_rmse,
        "queueing_loro_rmse": evaluation.queueing.pooled_rmse,
        "usl_loro_rmse": evaluation.usl.pooled_rmse,
        "held_out_runs_flow_wins": evaluation.held_out_runs_flow_wins,
        "verdict": evaluation.verdict,
        "verdict_reason": evaluation.verdict_reason,
    }
    print(json.dumps(summary, indent=2))
    return 0


def cmd_finish(args: argparse.Namespace, repo_root: Path) -> int:
    experiment_dir = _resolve_repo_path(repo_root, args.experiment)
    cfg = _load_config(experiment_dir)
    raw_dir = _resolve_repo_path(repo_root, cfg["raw_output_dir"]) / args.run_id
    solver_repo = Path(args.repo).resolve()

    # Copy in-run public JUnit XML if produced inside the fresh solver repo.
    run_junit = solver_repo / "run-junit.xml"
    if run_junit.is_file():
        junit_dir = raw_dir / "junit"
        junit_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(run_junit, junit_dir / "run-junit.xml")

    if not args.skip_grade:
        grade_args = argparse.Namespace(
            experiment=args.experiment,
            run_id=args.run_id,
            repo=str(solver_repo),
            allow_failures=True,
        )
        cmd_grade(grade_args, repo_root)

    transcripts = [Path(src).resolve() for src in (args.transcript or ())]
    expected_workers = _load_run_workers(raw_dir)
    should_merge = len(transcripts) > 1 and (args.merge_transcripts or expected_workers == 1)
    if should_merge:
        aid = args.agent_id or "worker-1"
        out_path = raw_dir / "sessions" / f"{aid}.jsonl"
        count = _export_merged_transcripts(
            transcripts,
            out_path,
            fmt=args.format,
            agent_id=aid,
            repo_root=solver_repo,
        )
        print(
            json.dumps(
                {
                    "run_id": args.run_id,
                    "format": args.format,
                    "agent_id": aid,
                    "sources_merged": len(transcripts),
                    "events_exported": count,
                    "output_path": str(out_path),
                },
                indent=2,
            )
        )
    else:
        for idx, src_path in enumerate(transcripts):
            if args.agent_id and len(transcripts) == 1:
                aid = args.agent_id
            elif args.agent_id:
                aid = f"{args.agent_id}-{idx + 1}"
            else:
                aid = src_path.stem
            exp_args = argparse.Namespace(
                experiment=args.experiment,
                run_id=args.run_id,
                source=str(src_path),
                repo=str(solver_repo),
                agent_id=aid,
                format=args.format,
            )
            cmd_export_session(exp_args, repo_root)

    col_args = argparse.Namespace(
        experiment=args.experiment,
        run_id=args.run_id,
        repo=str(solver_repo),
        session_logs=None,
        junit_xml=None,
        worktree_log=args.worktree_log,
        author_map=args.author_map,
    )
    cmd_collect(col_args, repo_root)

    ana_args = argparse.Namespace(
        experiment=args.experiment,
        write_results=args.write_results,
    )
    return cmd_analyse(ana_args, repo_root)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Starling deterministic experiment runner.")
    parser.add_argument(
        "--repo-root",
        default=str(REPO_ROOT),
        help="Path to the starling repository root (defaults to parent of scripts/).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_prov = sub.add_parser("provision", help="Provision an isolated fresh Track A solver repo.")
    p_prov.add_argument("--experiment", required=True, help="Experiment directory (e.g. experiments/E-001-concurrency-sweep).")
    p_prov.add_argument("--run-id", required=True, help="Run identifier (e.g. E-001-N1-R1).")
    p_prov.add_argument("--dest", required=True, help="Destination directory OUTSIDE starling.")
    p_prov.add_argument("--workers", type=int, default=1, help="Configured active worker count N.")

    p_wta = sub.add_parser("worktree-add", help="Create a linked worktree in a Track A repo and log worktree_created.")
    p_wta.add_argument("--experiment", required=True)
    p_wta.add_argument("--run-id", required=True)
    p_wta.add_argument("--repo", required=True, help="Path to the fresh Track A solver repository.")
    p_wta.add_argument("--dest", required=True, help="Destination path for the new linked worktree.")
    p_wta.add_argument("--branch", required=True, help="New branch name for the worker worktree.")
    p_wta.add_argument("--base", default="main", help="Base ref to branch from (default: main).")
    p_wta.add_argument("--agent-id", help="Optional agent identifier (defaults to branch name).")
    p_wta.add_argument("--module", default="workspace", help="Module label for the worktree event.")

    p_wtr = sub.add_parser("worktree-remove", help="Remove a linked worktree in a Track A repo and log worktree_removed.")
    p_wtr.add_argument("--experiment", required=True)
    p_wtr.add_argument("--run-id", required=True)
    p_wtr.add_argument("--repo", required=True, help="Path to the fresh Track A solver repository.")
    p_wtr.add_argument("--dest", required=True, help="Path of the linked worktree to remove.")
    p_wtr.add_argument("--branch", help="Optional branch name associated with the worktree.")
    p_wtr.add_argument("--agent-id", help="Optional agent identifier.")
    p_wtr.add_argument("--module", default="workspace", help="Module label for the worktree event.")
    p_wtr.add_argument("--force", action="store_true", help="Pass --force to git worktree remove.")

    p_grade = sub.add_parser("grade", help="Run hidden staff CFD benchmarks against a fresh repo.")
    p_grade.add_argument("--experiment", required=True)
    p_grade.add_argument("--run-id", required=True)
    p_grade.add_argument("--repo", required=True, help="Path to the fresh Track A solver repository.")
    p_grade.add_argument("--allow-failures", action="store_true", help="Exit 0 even when staff checks fail.")

    p_exp = sub.add_parser("export-session", help="Export a Claude Code or Antigravity transcript to session JSONL.")
    p_exp.add_argument("--experiment", required=True)
    p_exp.add_argument("--run-id", required=True)
    p_exp.add_argument("--source", required=True, help="Path to local Claude Code or Antigravity transcript JSONL.")
    p_exp.add_argument("--repo", help="Optional Track A solver repo root to relativise touched file paths.")
    p_exp.add_argument("--agent-id", help="Optional agent identifier (defaults to source filename stem).")
    p_exp.add_argument(
        "--format",
        choices=("auto", "antigravity", "claude_code", "starling_session"),
        default="auto",
        help="Transcript format (default: auto-detect).",
    )

    p_col = sub.add_parser("collect", help="Collect git, worktree, session, and pytest telemetry into JSONL.")
    p_col.add_argument("--experiment", required=True)
    p_col.add_argument("--run-id", required=True)
    p_col.add_argument("--repo", required=True, help="Path to the fresh Track A solver repository.")
    p_col.add_argument("--session-logs", nargs="*", help="Session JSONL file(s) or directory.")
    p_col.add_argument("--junit-xml", nargs="*", help="pytest --junitxml file(s).")
    p_col.add_argument("--worktree-log", help="Optional worktree lifecycle JSONL log.")
    p_col.add_argument(
        "--author-map",
        action="append",
        help="Map git author name to worker agent_id as 'Git Author=agent-id' (repeatable).",
    )

    p_ana = sub.add_parser("analyse", help="Slice windows, run LORO evaluation, and render results.md.")
    p_ana.add_argument("--experiment", required=True)
    p_ana.add_argument("--write-results", action="store_true", help="Write rendered Markdown to <experiment>/results.md.")

    p_fin = sub.add_parser(
        "finish",
        help="Run grade, export-session, collect, and analyse in one command for a completed run.",
    )
    p_fin.add_argument("--experiment", required=True)
    p_fin.add_argument("--run-id", required=True)
    p_fin.add_argument("--repo", required=True, help="Path to the completed Track A solver repository.")
    p_fin.add_argument("--transcript", nargs="*", help="One or more local Claude Code or Antigravity transcript JSONL files.")
    p_fin.add_argument("--agent-id", help="Optional agent identifier (or prefix when multiple transcripts are passed).")
    p_fin.add_argument(
        "--format",
        choices=("auto", "antigravity", "claude_code", "starling_session"),
        default="auto",
        help="Transcript format (default: auto-detect).",
    )
    p_fin.add_argument("--worktree-log", help="Optional worktree lifecycle JSONL log.")
    p_fin.add_argument(
        "--merge-transcripts",
        action="store_true",
        help="Merge multiple transcripts under one agent_id (automatic when run workers == 1).",
    )
    p_fin.add_argument(
        "--author-map",
        action="append",
        help="Map git author name to worker agent_id as 'Git Author=agent-id' (repeatable).",
    )
    p_fin.add_argument("--skip-grade", action="store_true", help="Skip external staff grading step.")
    p_fin.add_argument("--write-results", action="store_true", help="Write rendered Markdown to <experiment>/results.md.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    repo_root = Path(args.repo_root).resolve()

    if args.command == "provision":
        return cmd_provision(args, repo_root)
    if args.command == "worktree-add":
        return cmd_worktree_add(args, repo_root)
    if args.command == "worktree-remove":
        return cmd_worktree_remove(args, repo_root)
    if args.command == "grade":
        return cmd_grade(args, repo_root)
    if args.command == "export-session":
        return cmd_export_session(args, repo_root)
    if args.command == "collect":
        return cmd_collect(args, repo_root)
    if args.command == "analyse":
        return cmd_analyse(args, repo_root)
    if args.command == "finish":
        return cmd_finish(args, repo_root)
    raise ValueError(f"Unknown command: {args.command}")


if __name__ == "__main__":
    raise SystemExit(main())
