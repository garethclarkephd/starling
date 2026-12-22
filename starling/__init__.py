"""Starling: telemetry, flow metrics, model comparison, and experiment analysis."""

from starling.analysis import (
    LoroEvaluation,
    LoroModelSummary,
    StallPrecursorStats,
    WindowRecord,
    evaluate_loro,
    render_experiment_results,
    slice_run_windows,
    write_derived_windows,
)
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
from starling.metrics import FlowMetrics, compute_window_metrics
from starling.models import (
    FlowObservation,
    ModelComparison,
    ModelFit,
    compare_models,
    fit_flow_model,
    fit_queueing_baseline,
    fit_usl_baseline,
    usl_peak_density,
)
from starling.schema import (
    TelemetryCompleteness,
    TelemetryEvent,
    assess_completeness,
    validate_event,
)
from starling.transcripts import (
    detect_transcript_format,
    export_transcript_to_session_jsonl,
    parse_antigravity_transcript,
    parse_claude_code_transcript,
)

__version__ = "0.1.0"

__all__ = [
    "FlowMetrics",
    "FlowObservation",
    "LoroEvaluation",
    "LoroModelSummary",
    "ModelComparison",
    "ModelFit",
    "StallPrecursorStats",
    "TelemetryCompleteness",
    "TelemetryEvent",
    "WindowRecord",
    "__version__",
    "assess_completeness",
    "collect_git_commits",
    "collect_pytest_junit",
    "collect_run_telemetry",
    "collect_session_dir",
    "collect_session_events",
    "collect_worktree_log",
    "collect_worktree_snapshot",
    "compare_models",
    "compute_window_metrics",
    "detect_transcript_format",
    "evaluate_loro",
    "export_transcript_to_session_jsonl",
    "fit_flow_model",
    "fit_queueing_baseline",
    "fit_usl_baseline",
    "parse_antigravity_transcript",
    "parse_claude_code_transcript",
    "read_event_log",
    "render_experiment_results",
    "slice_run_windows",
    "usl_peak_density",
    "validate_event",
    "write_derived_windows",
    "write_event_log",
]
