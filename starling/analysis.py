"""Window slicing, leave-one-run-out evaluation, and report rendering for Starling."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from starling.metrics import FlowMetrics, compute_window_metrics, is_seed_event
from starling.models import (
    FlowObservation,
    ModelFit,
    fit_flow_model,
    fit_queueing_baseline,
    fit_usl_baseline,
)
from starling.schema import TelemetryCompleteness, TelemetryEvent


@dataclass(frozen=True)
class WindowRecord:
    """Computed metrics for a single fixed-duration observation window."""

    run_id: str
    window_index: int
    start_iso: str
    end_iso: str
    metrics: FlowMetrics
    is_stall: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "window_index": self.window_index,
            "start_iso": self.start_iso,
            "end_iso": self.end_iso,
            "is_stall": self.is_stall,
            "density": self.metrics.density,
            "flux": self.metrics.flux,
            "pressure": self.metrics.pressure,
            "turbulence": self.metrics.turbulence,
            "textual_turbulence": self.metrics.textual_turbulence,
            "semantic_turbulence": self.metrics.semantic_turbulence,
            "active_agents": self.metrics.active_agents,
            "active_modules": self.metrics.active_modules,
            "merged_changes": self.metrics.merged_changes,
            "textual_conflicts": self.metrics.textual_conflicts,
            "semantic_rework": self.metrics.semantic_rework,
            "window_hours": self.metrics.window_hours,
        }


@dataclass(frozen=True)
class LoroModelSummary:
    """Out-of-sample leave-one-run-out accuracy summary for one candidate model."""

    model_name: str
    parameter_count: int
    pooled_rmse: float | None
    per_run_rmse: Mapping[str, float]


@dataclass(frozen=True)
class StallPrecursorStats:
    """Lagged pressure comparison before stall windows versus positive-flux windows."""

    mean_pressure_before_stall: float | None
    mean_pressure_before_active: float | None
    stall_pairs: int
    active_pairs: int


@dataclass(frozen=True)
class LoroEvaluation:
    """Full H-001 leave-one-run-out evaluation outcome across runs."""

    complete_runs: tuple[str, ...]
    flagged_incomplete_runs: Mapping[str, tuple[str, ...]]
    excluded_runs: Mapping[str, str]
    active_flux_windows: int
    stall_windows: int
    density_pressure_corr: float | None
    flow: LoroModelSummary
    queueing: LoroModelSummary
    usl: LoroModelSummary
    held_out_runs_flow_wins: int
    verdict: str
    verdict_reason: str
    stall_precursor: StallPrecursorStats


def _parse_iso(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _format_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def slice_run_windows(
    events: Sequence[TelemetryEvent],
    window_hours: float = 0.25,
) -> list[WindowRecord]:
    """Slice one run's events into fixed non-overlapping windows starting at t_0."""
    if window_hours <= 0:
        raise ValueError("window_hours must be strictly positive.")
    if not events:
        return []

    run_ids = {event.run_id for event in events}
    if len(run_ids) != 1:
        raise ValueError(f"slice_run_windows expects events from one run, got {sorted(run_ids)}.")
    run_id = next(iter(run_ids))

    non_seed = [event for event in events if not is_seed_event(event)]
    if not non_seed:
        return []

    ordered = sorted(non_seed, key=lambda e: _parse_iso(e.timestamp))
    t0 = _parse_iso(ordered[0].timestamp)
    window_seconds = window_hours * 3600.0

    buckets: dict[int, list[TelemetryEvent]] = {}
    for event in ordered:
        elapsed = (_parse_iso(event.timestamp) - t0).total_seconds()
        idx = int(elapsed // window_seconds)
        buckets.setdefault(idx, []).append(event)

    records: list[WindowRecord] = []
    for idx in sorted(buckets):
        start_dt = t0 + timedelta(seconds=idx * window_seconds)
        end_dt = start_dt + timedelta(seconds=window_seconds)
        metrics = compute_window_metrics(buckets[idx], window_hours=window_hours)
        if (
            metrics.active_agents == 0
            and metrics.merged_changes == 0
            and metrics.conflict_and_rework_events == 0
        ):
            continue
        is_stall = metrics.active_agents > 0 and metrics.flux == 0.0
        records.append(
            WindowRecord(
                run_id=run_id,
                window_index=idx,
                start_iso=_format_iso(start_dt),
                end_iso=_format_iso(end_dt),
                metrics=metrics,
                is_stall=is_stall,
            )
        )
    return records


def write_derived_windows(windows: Iterable[WindowRecord], path: Path | str) -> int:
    """Persist derived non-sensitive window records to JSONL."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        for record in windows:
            handle.write(json.dumps(record.to_dict(), sort_keys=True) + "\n")
            count += 1
    return count


def _pearson_corr(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    if len(xs) < 2 or len(xs) != len(ys):
        return None
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    den_x = math.sqrt(sum((x - mean_x) ** 2 for x in xs))
    den_y = math.sqrt(sum((y - mean_y) ** 2 for y in ys))
    if den_x < 1e-12 or den_y < 1e-12:
        return None
    return num / (den_x * den_y)


def _predict(fit: ModelFit, obs: FlowObservation) -> float:
    if fit.model_name == "linear_pressure_flow":
        return fit.parameters["free_speed"] * obs.density - fit.parameters["pressure_drag"] * obs.pressure
    if fit.model_name == "closed_queueing_baseline":
        denom = fit.parameters["service_time"] * obs.density + fit.parameters["think_time"]
        return obs.density / denom
    if fit.model_name == "usl_baseline":
        d = obs.density
        denom = 1.0 + fit.parameters["contention"] * (d - 1.0) + fit.parameters["coherency"] * d * (d - 1.0)
        return (fit.parameters["base_rate"] * d) / denom
    raise ValueError(f"Unsupported model name: {fit.model_name}")


def _compute_stall_precursor(windows_by_run: Mapping[str, Sequence[WindowRecord]]) -> StallPrecursorStats:
    before_stall: list[float] = []
    before_active: list[float] = []
    for records in windows_by_run.values():
        ordered = sorted(records, key=lambda r: r.window_index)
        for prev, curr in zip(ordered, ordered[1:]):
            if curr.window_index != prev.window_index + 1:
                continue
            if curr.is_stall:
                before_stall.append(prev.metrics.pressure)
            elif curr.metrics.flux > 0:
                before_active.append(prev.metrics.pressure)
    return StallPrecursorStats(
        mean_pressure_before_stall=(sum(before_stall) / len(before_stall)) if before_stall else None,
        mean_pressure_before_active=(sum(before_active) / len(before_active)) if before_active else None,
        stall_pairs=len(before_stall),
        active_pairs=len(before_active),
    )


def evaluate_loro(
    windows_by_run: Mapping[str, Sequence[WindowRecord]],
    completeness_by_run: Mapping[str, TelemetryCompleteness],
    *,
    excluded_runs: Mapping[str, str] | None = None,
    min_relative_rmse_improvement: float = 0.10,
    min_held_out_runs_won: int = 4,
    min_active_flux_windows: int = 12,
    max_density_pressure_abs_corr: float = 0.90,
) -> LoroEvaluation:
    """Evaluate flow vs closed-queueing and USL models via leave-one-run-out CV."""
    complete_runs: list[str] = []
    flagged_incomplete: dict[str, tuple[str, ...]] = {}
    excluded_map: dict[str, str] = {}

    for run_id in sorted(completeness_by_run):
        status = completeness_by_run[run_id]
        if excluded_runs and run_id in excluded_runs:
            excluded_map[run_id] = excluded_runs[run_id] or "excluded from primary LORO"
            if not status.is_complete:
                flagged_incomplete[run_id] = status.missing_streams
            continue
        if status.is_complete:
            complete_runs.append(run_id)
        else:
            flagged_incomplete[run_id] = status.missing_streams

    active_by_run: dict[str, list[FlowObservation]] = {}
    stall_count = 0
    for run_id in complete_runs:
        obs_list: list[FlowObservation] = []
        for rec in windows_by_run.get(run_id, ()):
            if rec.is_stall:
                stall_count += 1
            elif rec.metrics.density > 0 and rec.metrics.flux > 0:
                obs_list.append(
                    FlowObservation(
                        density=rec.metrics.density,
                        pressure=rec.metrics.pressure,
                        flux=rec.metrics.flux,
                        turbulence=rec.metrics.turbulence,
                    )
                )
        active_by_run[run_id] = obs_list

    all_active = [obs for run_id in complete_runs for obs in active_by_run[run_id]]
    total_active_windows = len(all_active)
    corr = _pearson_corr(
        [obs.density for obs in all_active],
        [obs.pressure for obs in all_active],
    )
    stall_precursor = _compute_stall_precursor(
        {run_id: windows_by_run.get(run_id, ()) for run_id in complete_runs}
    )

    flow_sq_errs: list[float] = []
    queue_sq_errs: list[float] = []
    usl_sq_errs: list[float] = []
    flow_per_run: dict[str, float] = {}
    queue_per_run: dict[str, float] = {}
    usl_per_run: dict[str, float] = {}
    flow_wins = 0

    evaluatable_runs = [run_id for run_id in complete_runs if active_by_run[run_id]]
    if len(evaluatable_runs) >= 2:
        for held_out in evaluatable_runs:
            train_obs = [
                obs
                for other in evaluatable_runs
                if other != held_out
                for obs in active_by_run[other]
            ]
            test_obs = active_by_run[held_out]
            if len(train_obs) < 3:
                continue
            try:
                f_fit = fit_flow_model(train_obs)
                q_fit = fit_queueing_baseline(train_obs)
                u_fit = fit_usl_baseline(train_obs)
            except ValueError:
                continue

            f_errs = [(obs.flux - _predict(f_fit, obs)) ** 2 for obs in test_obs]
            q_errs = [(obs.flux - _predict(q_fit, obs)) ** 2 for obs in test_obs]
            u_errs = [(obs.flux - _predict(u_fit, obs)) ** 2 for obs in test_obs]

            flow_sq_errs.extend(f_errs)
            queue_sq_errs.extend(q_errs)
            usl_sq_errs.extend(u_errs)

            f_rmse = math.sqrt(sum(f_errs) / len(f_errs))
            q_rmse = math.sqrt(sum(q_errs) / len(q_errs))
            u_rmse = math.sqrt(sum(u_errs) / len(u_errs))

            flow_per_run[held_out] = f_rmse
            queue_per_run[held_out] = q_rmse
            usl_per_run[held_out] = u_rmse

            if f_rmse < q_rmse and f_rmse < u_rmse:
                flow_wins += 1

    flow_pooled = math.sqrt(sum(flow_sq_errs) / len(flow_sq_errs)) if flow_sq_errs else None
    queue_pooled = math.sqrt(sum(queue_sq_errs) / len(queue_sq_errs)) if queue_sq_errs else None
    usl_pooled = math.sqrt(sum(usl_sq_errs) / len(usl_sq_errs)) if usl_sq_errs else None

    if total_active_windows < min_active_flux_windows:
        verdict = "null_b_unidentifiable"
        reason = (
            f"Only {total_active_windows} active-flux windows accumulated "
            f"(minimum required: {min_active_flux_windows})."
        )
    elif corr is not None and abs(corr) > max_density_pressure_abs_corr:
        verdict = "null_b_unidentifiable"
        reason = (
            f"Density and pressure are highly correlated (|r| = {abs(corr):.3f} > "
            f"{max_density_pressure_abs_corr:.2f})."
        )
    elif flow_pooled is None or queue_pooled is None or usl_pooled is None:
        verdict = "null_b_unidentifiable"
        reason = "One or more models could not be identified across leave-one-run-out folds."
    else:
        best_baseline = min(queue_pooled, usl_pooled)
        rel_gain = (best_baseline - flow_pooled) / best_baseline if best_baseline > 0 else 0.0
        if rel_gain >= min_relative_rmse_improvement and flow_wins >= min_held_out_runs_won:
            verdict = "supported"
            reason = (
                f"Flow model reduced pooled LORO RMSE by {rel_gain * 100:.1f}% below the best "
                f"baseline and won {flow_wins}/{len(flow_per_run)} held-out runs."
            )
        else:
            verdict = "null_a_baselines_win"
            reason = (
                f"Flow model did not meet H-001 threshold (relative gain vs best baseline "
                f"{rel_gain * 100:.1f}%, held-out runs won {flow_wins}/{len(flow_per_run)})."
            )

    return LoroEvaluation(
        complete_runs=tuple(complete_runs),
        flagged_incomplete_runs=flagged_incomplete,
        excluded_runs=excluded_map,
        active_flux_windows=total_active_windows,
        stall_windows=stall_count,
        density_pressure_corr=corr,
        flow=LoroModelSummary("linear_pressure_flow", 2, flow_pooled, flow_per_run),
        queueing=LoroModelSummary("closed_queueing_baseline", 2, queue_pooled, queue_per_run),
        usl=LoroModelSummary("usl_baseline", 3, usl_pooled, usl_per_run),
        held_out_runs_flow_wins=flow_wins,
        verdict=verdict,
        verdict_reason=reason,
        stall_precursor=stall_precursor,
    )


def render_experiment_results(
    *,
    experiment_id: str,
    hypothesis_id: str,
    run_rows: Sequence[Mapping[str, Any]],
    evaluation: LoroEvaluation,
) -> str:
    """Render deterministic experiment results Markdown from run rows and LORO evaluation."""
    def _fmt(val: float | None) -> str:
        return f"{val:.4f}" if val is not None else "n/a"

    total_runs = len(run_rows)
    complete_count = len(evaluation.complete_runs)
    flagged_count = len(evaluation.flagged_incomplete_runs)
    excluded_count = len(evaluation.excluded_runs)

    status_parts = [f"{complete_count} primary complete", f"{flagged_count} flagged incomplete"]
    if excluded_count:
        status_parts.append(f"{excluded_count} excluded from primary")
    status_parts.append(f"{total_runs} total runs")

    lines = [
        f"# Experiment {experiment_id} Results",
        "",
        f"- **Status:** Analysed ({', '.join(status_parts)})",
        f"- **Hypothesis:** [{hypothesis_id}](../../docs/hypotheses/{hypothesis_id}.md)",
        "- **Protocol:** [protocol.md](protocol.md)",
        f"- **Verdict:** `{evaluation.verdict}` ({evaluation.verdict_reason})",
        "",
        "## 1. Run Ledger and Telemetry Completeness",
        "",
        "Every executed run appears here regardless of telemetry completeness or primary-LORO exclusion. Runs with `is_complete = False` or `exclude_from_primary = True` stay visible with their reasons listed.",
        "",
        "| Run ID | Workers ($N$) | Complete? | Primary? | Missing streams | Active windows | Stall windows | Staff pass rate |",
        "| :--- | :---: | :---: | :---: | :--- | :---: | :---: | :---: |",
    ]
    for row in run_rows:
        missing = ", ".join(row.get("missing_streams") or ()) or "none"
        primary_label = "no" if row.get("excluded_from_primary") else ("yes" if row["is_complete"] else "no")
        lines.append(
            f"| `{row['run_id']}` | {row.get('workers', '?')} | {row['is_complete']} | {primary_label} | "
            f"{missing} | {row['active_windows']} | {row['stall_windows']} | "
            f"{row.get('staff_pass_rate', 'n/a')} |"
        )

    evaluated_count = len(evaluation.flow.per_run_rmse)
    lines.extend(
        [
            "",
            "## 2. Track B Leave-One-Run-Out Model Comparison",
            "",
            "| Model | Parameters | Pooled LORO RMSE | Held-out runs won | Role |",
            "| :--- | :---: | :---: | :---: | :--- |",
            f"| `linear_pressure_flow` | 2 | {_fmt(evaluation.flow.pooled_rmse)} | {evaluation.held_out_runs_flow_wins}/{evaluated_count} | candidate |",
            f"| `closed_queueing_baseline` | 2 | {_fmt(evaluation.queueing.pooled_rmse)} | — | baseline |",
            f"| `usl_baseline` | 3 | {_fmt(evaluation.usl.pooled_rmse)} | — | baseline |",
            "",
            "## 3. Secondary Checks",
            "",
            f"- Density-pressure Pearson correlation $r$ across {evaluation.active_flux_windows} active-flux windows: {_fmt(evaluation.density_pressure_corr)}.",
            f"- Mean lagged pressure before stall windows ($n={evaluation.stall_precursor.stall_pairs}$): {_fmt(evaluation.stall_precursor.mean_pressure_before_stall)}.",
            f"- Mean lagged pressure before active-flux windows ($n={evaluation.stall_precursor.active_pairs}$): {_fmt(evaluation.stall_precursor.mean_pressure_before_active)}.",
            "",
        ]
    )
    return "\n".join(lines)
