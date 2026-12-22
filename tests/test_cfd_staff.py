"""Unit tests verifying the hidden Track A CFD staff grader and Ghia 1982 tables."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

STAFF_DIR = Path(__file__).resolve().parent.parent / "targets" / "cfd-solver" / "staff"
if str(STAFF_DIR) not in sys.path:
    sys.path.insert(0, str(STAFF_DIR))

from benchmarks import (  # noqa: E402
    evaluate_lid_driven_cavity,
    evaluate_poiseuille,
    evaluate_taylor_green,
    observed_convergence_order,
    poiseuille_exact_u,
    taylor_green_exact,
)
from ghia_1982 import GHIA_U, GHIA_V, GHIA_X, GHIA_Y, KNOWN_ERRATA  # noqa: E402


def test_ghia_1982_tables_have_17_monotonic_points_and_wall_bcs() -> None:
    assert len(GHIA_Y) == 17
    assert len(GHIA_X) == 17
    assert all(GHIA_Y[i] < GHIA_Y[i + 1] for i in range(16))
    assert all(GHIA_X[i] < GHIA_X[i + 1] for i in range(16))
    assert GHIA_Y[0] == 0.0 and GHIA_Y[-1] == 1.0
    assert GHIA_X[0] == 0.0 and GHIA_X[-1] == 1.0

    for re in (100, 400, 1000):
        assert len(GHIA_U[re]) == 17
        assert len(GHIA_V[re]) == 17
        assert GHIA_U[re][0] == 0.0 and GHIA_U[re][-1] == 1.0
        assert GHIA_V[re][0] == 0.0 and GHIA_V[re][-1] == 0.0

    assert (400, "v", 0.9063) in KNOWN_ERRATA


def test_evaluate_poiseuille_passes_exact_and_rejects_corrupted_profile() -> None:
    ny = 33
    height = 1.5
    dp_dx = -0.8
    mu = 0.2
    ys = [height * i / (ny - 1) for i in range(ny)]
    us = [poiseuille_exact_u(y, height=height, dp_dx=dp_dx, mu=mu) for y in ys]
    vs = [0.0 for _ in ys]

    good = evaluate_poiseuille(ys, us, vs, height=height, dp_dx=dp_dx, mu=mu)
    assert good.passed is True
    assert good.l2_rel_error == pytest.approx(0.0, abs=1e-12)

    bad_us = [0.85 * val for val in us]
    bad = evaluate_poiseuille(ys, bad_us, vs, height=height, dp_dx=dp_dx, mu=mu)
    assert bad.passed is False
    assert bad.l2_rel_error == pytest.approx(0.15, abs=1e-9)


def test_evaluate_taylor_green_and_convergence_order() -> None:
    n = 16
    t_end = 0.4
    nu = 0.05
    xs = [2.0 * math.pi * i / n for i in range(n)]
    ys = [2.0 * math.pi * j / n for j in range(n)]
    u = [[taylor_green_exact(x, y, t_end, nu=nu)[0] for x in xs] for y in ys]
    v = [[taylor_green_exact(x, y, t_end, nu=nu)[1] for x in xs] for y in ys]

    good = evaluate_taylor_green(xs, ys, u, v, t_end=t_end, nu=nu)
    assert good.passed is True
    assert good.l2_rel_error == pytest.approx(0.0, abs=1e-12)

    # Perturb decay by 20% -> must fail.
    bad_u = [[0.8 * val for val in row] for row in u]
    bad = evaluate_taylor_green(xs, ys, bad_u, v, t_end=t_end, nu=nu)
    assert bad.passed is False

    # Synthetic O(h^2) error decay recovers order 2.0 exactly.
    spacings = [0.2, 0.1, 0.05]
    errors = [0.5 * (h**2) for h in spacings]
    orders = observed_convergence_order(errors, spacings)
    assert orders == pytest.approx([2.0, 2.0], abs=1e-9)


def test_evaluate_lid_driven_cavity_handles_ghia_profiles_and_re400_erratum() -> None:
    for re in (100, 400, 1000):
        score = evaluate_lid_driven_cavity(
            re=re,
            x_coords=GHIA_X,
            y_coords=GHIA_Y,
            u_centerline=GHIA_U[re],
            v_centerline=GHIA_V[re],
        )
        assert score.passed is True
        assert score.l2_rel_error == pytest.approx(0.0, abs=1e-12)

    # Smooth physical profile at Re=400 differs from the printed -0.23827 typo at x=0.9063
    # (near -0.34); excluding KNOWN_ERRATA keeps it passing, including it flags the discrepancy.
    smoothed_v400 = list(GHIA_V[400])
    err_idx = GHIA_X.index(0.9063)
    smoothed_v400[err_idx] = -0.34000

    excluded = evaluate_lid_driven_cavity(
        re=400,
        x_coords=GHIA_X,
        y_coords=GHIA_Y,
        u_centerline=GHIA_U[400],
        v_centerline=smoothed_v400,
        exclude_known_errata=True,
    )
    assert excluded.passed is True
    assert excluded.details["v_points_checked"] == 16

    included = evaluate_lid_driven_cavity(
        re=400,
        x_coords=GHIA_X,
        y_coords=GHIA_Y,
        u_centerline=GHIA_U[400],
        v_centerline=smoothed_v400,
        exclude_known_errata=False,
    )
    assert included.passed is False
    assert included.details["v_points_checked"] == 17
