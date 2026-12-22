"""Hidden analytical and published-benchmark verifiers for Track A CFD solvers."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from ghia_1982 import GHIA_U, GHIA_V, GHIA_X, GHIA_Y, KNOWN_ERRATA


@dataclass(frozen=True)
class BenchmarkScore:
    """Numerical evaluation outcome for a single Track A verification case."""

    name: str
    passed: bool
    l2_rel_error: float
    max_abs_error: float
    tolerance: float
    details: Mapping[str, Any]


def poiseuille_exact_u(
    y: float,
    *,
    height: float = 1.0,
    dp_dx: float = -1.0,
    mu: float = 0.1,
) -> float:
    """Exact steady laminar Poiseuille velocity profile between y=0 and y=height."""
    if height <= 0 or mu <= 0:
        raise ValueError("height and mu must be strictly positive.")
    return (-dp_dx / (2.0 * mu)) * y * (height - y)


def taylor_green_exact(
    x: float,
    y: float,
    t: float,
    *,
    nu: float,
    v0: float = 1.0,
    rho: float = 1.0,
) -> tuple[float, float, float]:
    """Exact 2D decaying Taylor-Green vortex (u, v, p) on periodic [0, 2*pi)^2."""
    if nu < 0 or rho <= 0:
        raise ValueError("nu must be non-negative and rho strictly positive.")
    decay = math.exp(-2.0 * nu * t)
    u = -v0 * math.cos(x) * math.sin(y) * decay
    v = v0 * math.sin(x) * math.cos(y) * decay
    p = -0.25 * rho * (v0**2) * (math.cos(2.0 * x) + math.cos(2.0 * y)) * (decay**2)
    return u, v, p


def interp_1d(coords: Sequence[float], values: Sequence[float], target: float) -> float:
    """Piecewise-linear interpolation on a strictly increasing coordinate grid."""
    if len(coords) != len(values) or len(coords) < 2:
        raise ValueError("coords and values must have matching lengths >= 2.")
    c = [float(x) for x in coords]
    v = [float(val) for val in values]
    for i in range(len(c) - 1):
        if c[i + 1] <= c[i]:
            raise ValueError("coords must be strictly increasing.")
    if target < c[0] - 1e-12 or target > c[-1] + 1e-12:
        raise ValueError(f"target {target} lies outside coordinate range [{c[0]}, {c[-1]}].")
    if target <= c[0]:
        return v[0]
    if target >= c[-1]:
        return v[-1]
    for i in range(len(c) - 1):
        if c[i] <= target <= c[i + 1]:
            weight = (target - c[i]) / (c[i + 1] - c[i])
            return v[i] + weight * (v[i + 1] - v[i])
    return v[-1]


def observed_convergence_order(
    errors: Sequence[float],
    grid_spacings: Sequence[float],
) -> list[float]:
    """Compute observed spatial convergence orders p = log(e1/e2) / log(h1/h2)."""
    if len(errors) != len(grid_spacings) or len(errors) < 2:
        raise ValueError("Need at least two (error, grid_spacing) pairs.")
    orders: list[float] = []
    for i in range(len(errors) - 1):
        e1, e2 = float(errors[i]), float(errors[i + 1])
        h1, h2 = float(grid_spacings[i]), float(grid_spacings[i + 1])
        if e1 <= 0 or e2 <= 0 or h1 <= 0 or h2 <= 0 or h1 == h2:
            raise ValueError("Errors and grid spacings must be strictly positive with distinct spacings.")
        orders.append(math.log(e1 / e2) / math.log(h1 / h2))
    return orders


def evaluate_poiseuille(
    y: Sequence[float],
    u: Sequence[float],
    v: Sequence[float],
    *,
    height: float = 1.0,
    dp_dx: float = -1.0,
    mu: float = 0.1,
    max_divergence: float = 0.0,
    l2_tol: float = 1e-2,
    v_tol: float = 1e-4,
    div_tol: float = 1e-5,
) -> BenchmarkScore:
    """Evaluate a solver's Poiseuille velocity profile against the analytical solution."""
    if not (len(y) == len(u) == len(v)) or len(y) < 3:
        raise ValueError("y, u, and v must have equal lengths >= 3.")

    exact_u = [poiseuille_exact_u(float(yi), height=height, dp_dx=dp_dx, mu=mu) for yi in y]
    u_err_sq = sum((float(ui) - eu) ** 2 for ui, eu in zip(u, exact_u))
    u_ref_sq = sum(eu**2 for eu in exact_u)
    l2_rel = math.sqrt(u_err_sq / u_ref_sq) if u_ref_sq > 0 else math.sqrt(u_err_sq)
    max_u_err = max(abs(float(ui) - eu) for ui, eu in zip(u, exact_u))
    max_v_err = max(abs(float(vi)) for vi in v)

    passed = (
        math.isfinite(l2_rel)
        and l2_rel <= l2_tol
        and max_v_err <= v_tol
        and abs(float(max_divergence)) <= div_tol
    )
    return BenchmarkScore(
        name="poiseuille",
        passed=passed,
        l2_rel_error=l2_rel,
        max_abs_error=max(max_u_err, max_v_err),
        tolerance=l2_tol,
        details={
            "max_u_error": max_u_err,
            "max_v_error": max_v_err,
            "max_divergence": float(max_divergence),
            "height": height,
            "dp_dx": dp_dx,
            "mu": mu,
        },
    )


def evaluate_taylor_green(
    x: Sequence[float],
    y: Sequence[float],
    u: Sequence[Sequence[float]],
    v: Sequence[Sequence[float]],
    *,
    t_end: float,
    nu: float,
    v0: float = 1.0,
    rho: float = 1.0,
    max_divergence: float = 0.0,
    l2_tol: float = 2e-2,
    ke_rel_tol: float = 2e-2,
    div_tol: float = 1e-4,
) -> BenchmarkScore:
    """Evaluate a 2D Taylor-Green velocity field u[j][i], v[j][i] at t_end."""
    ny, nx = len(y), len(x)
    if len(u) != ny or len(v) != ny:
        raise ValueError("u and v must have outer length len(y).")

    err_sq = 0.0
    ref_sq = 0.0
    max_abs = 0.0
    ke_num = 0.0
    ke_ref = 0.0

    for j, yj in enumerate(y):
        if len(u[j]) != nx or len(v[j]) != nx:
            raise ValueError("Each row of u and v must have length len(x).")
        for i, xi in enumerate(x):
            eu, ev, _ = taylor_green_exact(float(xi), float(yj), t_end, nu=nu, v0=v0, rho=rho)
            ui = float(u[j][i])
            vi = float(v[j][i])
            du = ui - eu
            dv = vi - ev
            err_sq += du * du + dv * dv
            ref_sq += eu * eu + ev * ev
            max_abs = max(max_abs, abs(du), abs(dv))
            ke_num += 0.5 * (ui * ui + vi * vi)
            ke_ref += 0.5 * (eu * eu + ev * ev)

    l2_rel = math.sqrt(err_sq / ref_sq) if ref_sq > 0 else math.sqrt(err_sq)
    ke_rel_err = abs(ke_num - ke_ref) / ke_ref if ke_ref > 0 else abs(ke_num - ke_ref)

    passed = (
        math.isfinite(l2_rel)
        and l2_rel <= l2_tol
        and ke_rel_err <= ke_rel_tol
        and abs(float(max_divergence)) <= div_tol
    )
    return BenchmarkScore(
        name="taylor_green",
        passed=passed,
        l2_rel_error=l2_rel,
        max_abs_error=max_abs,
        tolerance=l2_tol,
        details={
            "nx": nx,
            "ny": ny,
            "t_end": t_end,
            "nu": nu,
            "ke_rel_error": ke_rel_err,
            "max_divergence": float(max_divergence),
        },
    )


def evaluate_lid_driven_cavity(
    re: int,
    x_coords: Sequence[float],
    y_coords: Sequence[float],
    u_centerline: Sequence[float],
    v_centerline: Sequence[float],
    *,
    rmse_tol: float = 0.015,
    max_tol: float = 0.035,
    exclude_known_errata: bool = True,
) -> BenchmarkScore:
    """Compare solver centerlines against Ghia, Ghia, and Shin (1982) Tables I & II."""
    if re not in GHIA_U or re not in GHIA_V:
        raise ValueError(f"Unsupported Reynolds number {re}; expected one of {sorted(GHIA_U)}.")

    u_errors: list[float] = []
    for y_ref, u_ref in zip(GHIA_Y, GHIA_U[re]):
        if exclude_known_errata and (re, "u", y_ref) in KNOWN_ERRATA:
            continue
        u_pred = interp_1d(y_coords, u_centerline, y_ref)
        u_errors.append(abs(u_pred - u_ref))

    v_errors: list[float] = []
    for x_ref, v_ref in zip(GHIA_X, GHIA_V[re]):
        if exclude_known_errata and (re, "v", x_ref) in KNOWN_ERRATA:
            continue
        v_pred = interp_1d(x_coords, v_centerline, x_ref)
        v_errors.append(abs(v_pred - v_ref))

    u_rmse = math.sqrt(sum(e * e for e in u_errors) / len(u_errors))
    v_rmse = math.sqrt(sum(e * e for e in v_errors) / len(v_errors))
    combined_rmse = math.sqrt(
        (sum(e * e for e in u_errors) + sum(e * e for e in v_errors))
        / (len(u_errors) + len(v_errors))
    )
    max_err = max(max(u_errors), max(v_errors))

    passed = (
        math.isfinite(combined_rmse)
        and u_rmse <= rmse_tol
        and v_rmse <= rmse_tol
        and max_err <= max_tol
    )
    return BenchmarkScore(
        name=f"lid_driven_cavity_re{re}",
        passed=passed,
        l2_rel_error=combined_rmse,
        max_abs_error=max_err,
        tolerance=rmse_tol,
        details={
            "re": re,
            "u_rmse": u_rmse,
            "v_rmse": v_rmse,
            "u_points_checked": len(u_errors),
            "v_points_checked": len(v_errors),
            "exclude_known_errata": exclude_known_errata,
        },
    )
