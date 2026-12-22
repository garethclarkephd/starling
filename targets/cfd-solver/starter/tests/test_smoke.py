"""Minimal public smoke tests shipped in targets/cfd-solver/starter/."""

from __future__ import annotations

import math

import cfd_solver


def test_public_api_exports_exist() -> None:
    for symbol in (
        "PoiseuilleResult",
        "TaylorGreenResult",
        "CavityResult",
        "solve_poiseuille",
        "solve_taylor_green",
        "solve_lid_driven_cavity",
    ):
        assert hasattr(cfd_solver, symbol)


def test_poiseuille_smoke_runs_and_returns_finite_profile() -> None:
    res = cfd_solver.solve_poiseuille(ny=17)
    assert res.converged is True
    assert len(res.y) == len(res.u) == len(res.v)
    assert all(math.isfinite(float(val)) for val in res.u)
