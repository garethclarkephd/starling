"""Reference flow, closed-queueing, and Gunther USL models for Track B comparison.

These closed-form reference models establish the fitting, synthetic recovery,
and baseline-comparison harness (see ADR-0001). Exact empirical functional forms
and out-of-sample criteria are locked per pre-registered hypothesis
(`docs/hypotheses/H-NNN.md`).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Mapping, Sequence


@dataclass(frozen=True)
class FlowObservation:
    """Single window observation used to fit and compare Track B models."""

    density: float
    pressure: float
    flux: float
    turbulence: float = 0.0


@dataclass(frozen=True)
class ModelFit:
    """Fitted model parameters and predictions."""

    model_name: str
    parameters: Mapping[str, float]
    predictions: tuple[float, ...]
    rmse: float


@dataclass(frozen=True)
class ModelComparison:
    """Side-by-side comparison of the flow model against queueing and USL baselines."""

    flow: ModelFit
    queueing: ModelFit
    rmse_delta: float
    flow_beats_queueing: bool
    usl: ModelFit | None = None
    usl_rmse_delta: float | None = None
    flow_beats_usl: bool | None = None
    flow_beats_all_baselines: bool = False


def _rmse(actual: Sequence[float], predicted: Sequence[float]) -> float:
    if not actual:
        raise ValueError("Cannot compute RMSE on an empty sequence.")
    mse = sum((a - p) ** 2 for a, p in zip(actual, predicted)) / len(actual)
    return math.sqrt(mse)


def _solve_linear_system(matrix: list[list[float]], rhs: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting for small dense systems."""
    n = len(rhs)
    aug = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]

    for col in range(n):
        pivot_row = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[pivot_row][col]) < 1e-12:
            raise ValueError("Design matrix is singular; observations lack variation to identify parameters.")
        if pivot_row != col:
            aug[col], aug[pivot_row] = aug[pivot_row], aug[col]

        pivot = aug[col][col]
        for row in range(col + 1, n):
            factor = aug[row][col] / pivot
            for k in range(col, n + 1):
                aug[row][k] -= factor * aug[col][k]

    solution = [0.0] * n
    for i in range(n - 1, -1, -1):
        remainder = aug[i][n] - sum(aug[i][j] * solution[j] for j in range(i + 1, n))
        solution[i] = remainder / aug[i][i]
    return solution


def fit_flow_model(observations: Sequence[FlowObservation]) -> ModelFit:
    """Fit the linear pressure-drag flow model: flux = free_speed * density - pressure_drag * pressure."""
    if len(observations) < 2:
        raise ValueError("At least two observations are required to fit the flow model.")

    s_dd = sum(obs.density * obs.density for obs in observations)
    s_dp = sum(obs.density * (-obs.pressure) for obs in observations)
    s_pp = sum(obs.pressure * obs.pressure for obs in observations)
    s_df = sum(obs.density * obs.flux for obs in observations)
    s_pf = sum((-obs.pressure) * obs.flux for obs in observations)

    free_speed, pressure_drag = _solve_linear_system(
        [[s_dd, s_dp], [s_dp, s_pp]],
        [s_df, s_pf],
    )
    preds = tuple(free_speed * obs.density - pressure_drag * obs.pressure for obs in observations)
    actual = [obs.flux for obs in observations]
    return ModelFit(
        model_name="linear_pressure_flow",
        parameters={"free_speed": free_speed, "pressure_drag": pressure_drag},
        predictions=preds,
        rmse=_rmse(actual, preds),
    )


def fit_queueing_baseline(observations: Sequence[FlowObservation]) -> ModelFit:
    """Fit a closed-queueing throughput bound: flux = density / (service_time * density + think_time).

    Linearised in reciprocal form as (1 / flux) = service_time + think_time * (1 / density).
    """
    if len(observations) < 2:
        raise ValueError("At least two observations are required to fit the queueing baseline.")
    for obs in observations:
        if obs.density <= 0 or obs.flux <= 0:
            raise ValueError("Queueing baseline requires strictly positive density and flux.")

    n = float(len(observations))
    inv_d = [1.0 / obs.density for obs in observations]
    inv_f = [1.0 / obs.flux for obs in observations]

    s_x = sum(inv_d)
    s_xx = sum(x * x for x in inv_d)
    s_y = sum(inv_f)
    s_xy = sum(x * y for x, y in zip(inv_d, inv_f))

    service_time, think_time = _solve_linear_system(
        [[n, s_x], [s_x, s_xx]],
        [s_y, s_xy],
    )
    preds = tuple(
        obs.density / (service_time * obs.density + think_time)
        for obs in observations
    )
    actual = [obs.flux for obs in observations]
    return ModelFit(
        model_name="closed_queueing_baseline",
        parameters={"service_time": service_time, "think_time": think_time},
        predictions=preds,
        rmse=_rmse(actual, preds),
    )


def usl_peak_density(contention: float, coherency: float) -> float | None:
    """Return the optimal density rho* = sqrt((1 - alpha) / beta) when retrograde scaling exists."""
    if coherency <= 0 or contention >= 1.0:
        return None
    return math.sqrt((1.0 - contention) / coherency)


def fit_usl_baseline(observations: Sequence[FlowObservation]) -> ModelFit:
    """Fit Gunther's Universal Scalability Law (USL) baseline.

    Model:
        flux = (base_rate * density) / (1 + contention * (density - 1) + coherency * density * (density - 1))

    Linearised as:
        density / flux = c0 + c1 * (density - 1) + c2 * density * (density - 1)
    where base_rate = 1 / c0, contention = c1 / c0, and coherency = c2 / c0.
    """
    if len(observations) < 3:
        raise ValueError("At least three observations are required to fit the USL baseline.")
    for obs in observations:
        if obs.density <= 0 or obs.flux <= 0:
            raise ValueError("USL baseline requires strictly positive density and flux.")

    rows = [
        (1.0, obs.density - 1.0, obs.density * (obs.density - 1.0))
        for obs in observations
    ]
    targets = [obs.density / obs.flux for obs in observations]

    ata = [[0.0] * 3 for _ in range(3)]
    atb = [0.0] * 3
    for row, y in zip(rows, targets):
        for i in range(3):
            atb[i] += row[i] * y
            for j in range(3):
                ata[i][j] += row[i] * row[j]

    c0, c1, c2 = _solve_linear_system(ata, atb)
    if abs(c0) < 1e-12:
        raise ValueError("Degenerate USL fit: estimated c0 is zero.")

    base_rate = 1.0 / c0
    contention = c1 / c0
    coherency = c2 / c0

    preds = tuple(
        (base_rate * obs.density)
        / (1.0 + contention * (obs.density - 1.0) + coherency * obs.density * (obs.density - 1.0))
        for obs in observations
    )
    actual = [obs.flux for obs in observations]
    return ModelFit(
        model_name="usl_baseline",
        parameters={
            "base_rate": base_rate,
            "contention": contention,
            "coherency": coherency,
        },
        predictions=preds,
        rmse=_rmse(actual, preds),
    )


def compare_models(observations: Sequence[FlowObservation]) -> ModelComparison:
    """Fit the flow model alongside closed-queueing and (when n >= 3) USL baselines."""
    flow_fit = fit_flow_model(observations)
    queueing_fit = fit_queueing_baseline(observations)
    q_delta = queueing_fit.rmse - flow_fit.rmse
    beats_q = flow_fit.rmse < queueing_fit.rmse

    usl_fit: ModelFit | None = None
    usl_delta: float | None = None
    beats_usl: bool | None = None
    if len(observations) >= 3:
        usl_fit = fit_usl_baseline(observations)
        usl_delta = usl_fit.rmse - flow_fit.rmse
        beats_usl = flow_fit.rmse < usl_fit.rmse

    beats_all = beats_q and (beats_usl is not False)
    return ModelComparison(
        flow=flow_fit,
        queueing=queueing_fit,
        rmse_delta=q_delta,
        flow_beats_queueing=beats_q,
        usl=usl_fit,
        usl_rmse_delta=usl_delta,
        flow_beats_usl=beats_usl,
        flow_beats_all_baselines=beats_all,
    )
