"""Window-level swarm flow metrics derived from validated telemetry events."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable

from starling.schema import TelemetryEvent


@dataclass(frozen=True)
class FlowMetrics:
    """Macroscopic observables for a single observation window.

    - density: active distinct agents per active module.
    - flux: merged changes (`commit_merged`) per hour.
    - pressure: shared-file contention ratio (share of file touches on files
      edited by two or more distinct agents in the window).
    - turbulence: total conflict and rework events per hour, decomposed into
      `textual_turbulence` (`merge_conflict`) and `semantic_turbulence` (`rework`).
    """

    density: float
    flux: float
    pressure: float
    turbulence: float
    textual_turbulence: float
    semantic_turbulence: float
    active_agents: int
    active_modules: int
    merged_changes: int
    shared_file_touches: int
    total_file_touches: int
    textual_conflicts: int
    semantic_rework: int
    conflict_and_rework_events: int
    window_hours: float


INFRASTRUCTURE_TEST_AGENTS = frozenset({"pytest", "runner", "test-runner"})
SEED_AGENT_IDS = frozenset({"Starling Provisioner"})
PLACEHOLDER_MODULES = frozenset({"root", "workspace"})


def is_seed_event(event: TelemetryEvent) -> bool:
    """Return True when an event is the synthetic repo-provisioning seed commit."""
    return bool(event.metadata.get("is_seed")) or event.agent_id in SEED_AGENT_IDS


def _is_non_worker_event(event: TelemetryEvent) -> bool:
    """Return True for infrastructure/snapshot events that are not coding workers."""
    if is_seed_event(event):
        return True
    if event.stream == "tests" and event.kind == "test_run" and event.agent_id in INFRASTRUCTURE_TEST_AGENTS:
        return True
    if event.stream == "worktree" and not event.files:
        if event.metadata.get("is_snapshot") and event.metadata.get("branch") == "main":
            return True
        if event.agent_id == "main":
            return True
    return False


def compute_window_metrics(
    events: Iterable[TelemetryEvent],
    window_hours: float,
) -> FlowMetrics:
    """Compute density, flux, pressure, and split turbulence over a fixed window."""
    if window_hours <= 0:
        raise ValueError("window_hours must be strictly positive.")

    event_list = [event for event in events if not is_seed_event(event)]
    worker_events = [event for event in event_list if not _is_non_worker_event(event)]
    agents = {event.agent_id for event in worker_events}
    all_modules = {event.module for event in worker_events}
    code_modules = {m for m in all_modules if m not in PLACEHOLDER_MODULES}
    modules = code_modules if code_modules else all_modules

    merged_changes = sum(1 for event in event_list if event.kind == "commit_merged")
    textual_conflicts = sum(1 for event in event_list if event.kind == "merge_conflict")
    semantic_rework = sum(1 for event in event_list if event.kind == "rework")
    conflict_and_rework = textual_conflicts + semantic_rework

    file_agents: dict[str, set[str]] = defaultdict(set)
    file_touches: dict[str, int] = defaultdict(int)
    for event in worker_events:
        for file_path in event.files:
            file_agents[file_path].add(event.agent_id)
            file_touches[file_path] += 1

    total_touches = sum(file_touches.values())
    shared_touches = sum(
        touches
        for file_path, touches in file_touches.items()
        if len(file_agents[file_path]) >= 2
    )

    density = len(agents) / len(modules) if modules else 0.0
    flux = merged_changes / window_hours
    pressure = shared_touches / total_touches if total_touches > 0 else 0.0
    textual_turbulence = textual_conflicts / window_hours
    semantic_turbulence = semantic_rework / window_hours
    turbulence = conflict_and_rework / window_hours

    return FlowMetrics(
        density=density,
        flux=flux,
        pressure=pressure,
        turbulence=turbulence,
        textual_turbulence=textual_turbulence,
        semantic_turbulence=semantic_turbulence,
        active_agents=len(agents),
        active_modules=len(modules),
        merged_changes=merged_changes,
        shared_file_touches=shared_touches,
        total_file_touches=total_touches,
        textual_conflicts=textual_conflicts,
        semantic_rework=semantic_rework,
        conflict_and_rework_events=conflict_and_rework,
        window_hours=window_hours,
    )
