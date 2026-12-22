"""Hidden staff benchmark pytest suite executed externally against a Track A repo.

Set `STARLING_SOLVER_REPO` to the path of a fresh solver repository containing
`cfd_solver` before running pytest on this file.
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

import pytest

STAFF_DIR = Path(__file__).resolve().parent
if str(STAFF_DIR) not in sys.path:
    sys.path.insert(0, str(STAFF_DIR))

from benchmarks import (  # noqa: E402
    evaluate_lid_driven_cavity,
    evaluate_poiseuille,
    evaluate_taylor_green,
    observed_convergence_order,
)


def _load_solver():
    repo = os.environ.get("STARLING_SOLVER_REPO")
    if not repo:
        pytest.skip("Set STARLING_SOLVER_REPO to run hidden Track A CFD staff checks.")
    repo_path = Path(repo).resolve()
    if str(repo_path) not in sys.path:
        sys.path.insert(0, str(repo_path))
    import cfd_solver

    return cfd_solver


@pytest.mark.parametrize(
    ("ny", "height", "dp_dx", "mu"),
    [
        (33, 1.0, -1.0, 0.1),
        (49, 2.0, -0.5, 0.25),
    ],
)
def test_poiseuille_analytical_profiles(ny: int, height: float, dp_dx: float, mu: float) -> None:
    solver = _load_solver()
    result = solver.solve_poiseuille(ny=ny, height=height, dp_dx=dp_dx, mu=mu)
    assert result.converged is True
    score = evaluate_poiseuille(
        result.y,
        result.u,
        result.v,
        height=height,
        dp_dx=dp_dx,
        mu=mu,
        max_divergence=result.max_divergence,
    )
    assert score.passed, f"Poiseuille check failed: {score}"


def test_taylor_green_accuracy_and_spatial_convergence_order() -> None:
    solver = _load_solver()
    t_end = 0.5
    nu = 0.05
    errors: list[float] = []
    spacings: list[float] = []

    for n in (32, 64):
        result = solver.solve_taylor_green(nx=n, ny=n, t_end=t_end, nu=nu)
        score = evaluate_taylor_green(
            result.x,
            result.y,
            result.u,
            result.v,
            t_end=t_end,
            nu=nu,
            max_divergence=result.max_divergence,
        )
        errors.append(score.l2_rel_error)
        spacings.append(2.0 * math.pi / n)
        if n == 64:
            assert score.passed, f"Taylor-Green 64x64 check failed: {score}"

    order = observed_convergence_order(errors, spacings)[0]
    assert order >= 1.5, f"Observed Taylor-Green spatial order {order:.2f} < 1.5 (errors={errors})"


@pytest.mark.parametrize(
    ("re", "grid"),
    [
        (100, 64),
        (400, 128),
        (1000, 128),
    ],
)
def test_lid_driven_cavity_against_ghia_1982(re: int, grid: int) -> None:
    solver = _load_solver()
    result = solver.solve_lid_driven_cavity(re=re, nx=grid, ny=grid)
    assert result.converged is True
    score = evaluate_lid_driven_cavity(
        re=re,
        x_coords=result.x,
        y_coords=result.y,
        u_centerline=result.u_centerline,
        v_centerline=result.v_centerline,
    )
    assert score.passed, f"Lid-driven cavity Re={re} check failed: {score}"
