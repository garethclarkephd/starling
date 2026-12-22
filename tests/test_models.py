"""Synthetic parameter-recovery tests for flow, queueing, and Gunther USL models."""

from __future__ import annotations

import math

import pytest

from starling.models import (
    FlowObservation,
    compare_models,
    fit_flow_model,
    fit_queueing_baseline,
    fit_usl_baseline,
    usl_peak_density,
)


def test_flow_model_recovers_known_synthetic_parameters() -> None:
    true_free_speed = 3.2
    true_pressure_drag = 1.75
    samples = [
        (1.0, 0.1),
        (2.0, 0.4),
        (3.0, 0.2),
        (4.0, 0.9),
        (5.0, 1.5),
    ]
    observations = [
        FlowObservation(
            density=d,
            pressure=p,
            flux=true_free_speed * d - true_pressure_drag * p,
        )
        for d, p in samples
    ]

    fit = fit_flow_model(observations)
    assert fit.parameters["free_speed"] == pytest.approx(true_free_speed, abs=1e-9)
    assert fit.parameters["pressure_drag"] == pytest.approx(true_pressure_drag, abs=1e-9)
    assert fit.rmse == pytest.approx(0.0, abs=1e-9)


def test_queueing_baseline_recovers_known_synthetic_parameters() -> None:
    true_service_time = 0.25
    true_think_time = 0.80
    densities = [0.5, 1.0, 2.0, 4.0, 8.0]
    observations = [
        FlowObservation(
            density=d,
            pressure=0.1 * d,
            flux=d / (true_service_time * d + true_think_time),
        )
        for d in densities
    ]

    fit = fit_queueing_baseline(observations)
    assert fit.parameters["service_time"] == pytest.approx(true_service_time, abs=1e-9)
    assert fit.parameters["think_time"] == pytest.approx(true_think_time, abs=1e-9)
    assert fit.rmse == pytest.approx(0.0, abs=1e-9)


def test_usl_baseline_recovers_retrograde_parameters_and_peak_density() -> None:
    true_base_rate = 2.5
    true_contention = 0.12
    true_coherency = 0.04
    densities = [1.0, 2.0, 4.0, 6.0, 8.0, 10.0]
    observations = [
        FlowObservation(
            density=d,
            pressure=0.1,
            flux=(true_base_rate * d)
            / (1.0 + true_contention * (d - 1.0) + true_coherency * d * (d - 1.0)),
        )
        for d in densities
    ]

    # Verify retrograde collapse exists in the synthetic series (peak near sqrt(0.88/0.04) ~ 4.69).
    assert observations[-1].flux < observations[2].flux

    fit = fit_usl_baseline(observations)
    assert fit.parameters["base_rate"] == pytest.approx(true_base_rate, abs=1e-9)
    assert fit.parameters["contention"] == pytest.approx(true_contention, abs=1e-9)
    assert fit.parameters["coherency"] == pytest.approx(true_coherency, abs=1e-9)
    assert fit.rmse == pytest.approx(0.0, abs=1e-9)

    peak = usl_peak_density(true_contention, true_coherency)
    assert peak == pytest.approx(math.sqrt((1.0 - true_contention) / true_coherency), abs=1e-9)


def test_compare_models_reports_when_usl_beats_flow_on_density_driven_collapse() -> None:
    # Pure retrograde USL process with unrelated pressure values: USL must beat flow.
    points = [
        (1.0, 0.8),
        (2.0, 0.2),
        (4.0, 0.9),
        (6.0, 0.1),
        (8.0, 0.7),
        (10.0, 0.3),
    ]
    observations = [
        FlowObservation(
            density=d,
            pressure=p,
            flux=(3.0 * d) / (1.0 + 0.10 * (d - 1.0) + 0.05 * d * (d - 1.0)),
        )
        for d, p in points
    ]

    comparison = compare_models(observations)
    assert comparison.usl is not None
    assert comparison.flow_beats_usl is False
    assert comparison.flow_beats_all_baselines is False
    assert comparison.usl.rmse < comparison.flow.rmse


def test_compare_models_reports_when_pressure_flow_beats_both_baselines() -> None:
    # Same densities repeated at low vs high shared-file pressure: density-only models cannot separate them.
    samples = [
        (2.0, 0.1),
        (2.0, 0.9),
        (4.0, 0.2),
        (4.0, 1.4),
        (6.0, 0.3),
        (6.0, 2.0),
    ]
    observations = [
        FlowObservation(density=d, pressure=p, flux=2.0 * d - 1.2 * p)
        for d, p in samples
    ]

    comparison = compare_models(observations)
    assert comparison.usl is not None
    assert comparison.flow_beats_queueing is True
    assert comparison.flow_beats_usl is True
    assert comparison.flow_beats_all_baselines is True
    assert comparison.flow.rmse == pytest.approx(0.0, abs=1e-9)
