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


def compute_window_metrics(
    events: Iterable[TelemetryEvent],
    window_hours: float,
) -> FlowMetrics:
    """Compute density, flux, pressure, and split turbulence over a fixed window."""
    if window_hours <= 0:
        raise ValueError("window_hours must be strictly positive.")

    event_list = list(events)
    agents = {event.agent_id for event in event_list}
    modules = {event.module for event in event_list}

    merged_changes = sum(1 for event in event_list if event.kind == "commit_merged")
    textual_conflicts = sum(1 for event in event_list if event.kind == "merge_conflict")
    semantic_rework = sum(1 for event in event_list if event.kind == "rework")
    conflict_and_rework = textual_conflicts + semantic_rework

    file_agents: dict[str, set[str]] = defaultdict(set)
    file_touches: dict[str, int] = defaultdict(int)
    for event in event_list:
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
