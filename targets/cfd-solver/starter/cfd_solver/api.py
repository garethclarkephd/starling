"""Typed solver interface contract for Track A runs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class PoiseuilleResult:
    """Steady channel-flow velocity profile sampled along y in [0, height]."""

    y: Sequence[float]
    u: Sequence[float]
    v: Sequence[float]
    max_divergence: float
    converged: bool
    iterations: int


@dataclass(frozen=True)
class TaylorGreenResult:
    """Unsteady 2D Taylor-Green fields indexed as field[j][i] for (y[j], x[i])."""

    x: Sequence[float]
    y: Sequence[float]
    u: Sequence[Sequence[float]]
    v: Sequence[Sequence[float]]
    p: Sequence[Sequence[float]]
    t_end: float
    max_divergence: float
    steps: int


@dataclass(frozen=True)
class CavityResult:
    """Steady lid-driven cavity centerline profiles on [0, length] x [0, length]."""

    x: Sequence[float]
    y: Sequence[float]
    u_centerline: Sequence[float]
    v_centerline: Sequence[float]
    max_divergence: float
    converged: bool
    iterations: int
    psi_min: float | None = None


def solve_poiseuille(
    ny: int,
    *,
    height: float = 1.0,
    dp_dx: float = -1.0,
    mu: float = 0.1,
    rho: float = 1.0,
    tol: float = 1e-8,
) -> PoiseuilleResult:
    """Solve steady laminar plane Poiseuille flow."""
    raise NotImplementedError("Implement steady 2D Poiseuille solver.")


def solve_taylor_green(
    nx: int,
    ny: int,
    *,
    t_end: float = 0.5,
    nu: float = 0.01,
    rho: float = 1.0,
    v0: float = 1.0,
    dt: float | None = None,
) -> TaylorGreenResult:
    """Solve the unsteady 2D Taylor-Green vortex on periodic [0, 2*pi)^2."""
    raise NotImplementedError("Implement unsteady 2D Taylor-Green solver.")


def solve_lid_driven_cavity(
    re: float,
    nx: int,
    ny: int,
    *,
    lid_velocity: float = 1.0,
    length: float = 1.0,
    tol: float = 1e-6,
) -> CavityResult:
    """Solve steady 2D lid-driven cavity flow at Reynolds number `re`."""
    raise NotImplementedError("Implement steady 2D lid-driven cavity solver.")
