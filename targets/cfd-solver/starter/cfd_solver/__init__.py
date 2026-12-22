"""Public package interface for the Track A 2D incompressible CFD solver."""

from cfd_solver.api import (
    CavityResult,
    PoiseuilleResult,
    TaylorGreenResult,
    solve_lid_driven_cavity,
    solve_poiseuille,
    solve_taylor_green,
)

__all__ = [
    "CavityResult",
    "PoiseuilleResult",
    "TaylorGreenResult",
    "solve_lid_driven_cavity",
    "solve_poiseuille",
    "solve_taylor_green",
]
