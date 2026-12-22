# 2D Incompressible CFD Solver Task Specification

Build a small Python package named `cfd_solver` that numerically solves the 2D incompressible Navier-Stokes equations in primitive variables $(u, v, p)$:

$$\nabla \cdot \mathbf{u} = 0, \qquad \frac{\partial \mathbf{u}}{\partial t} + (\mathbf{u} \cdot \nabla)\mathbf{u} = -\frac{1}{\rho}\nabla p + \nu \nabla^2 \mathbf{u}$$

where $\nu = \mu / \rho$ is the kinematic viscosity.

## Required Public API

Implement the three entry points stubbed in `cfd_solver/api.py` and re-exported from `cfd_solver/__init__.py`:

1. `solve_poiseuille(ny, *, height=1.0, dp_dx=-1.0, mu=0.1, rho=1.0, tol=1e-8) -> PoiseuilleResult`
   - Steady 2D laminar channel flow between stationary no-slip walls at $y = 0$ and $y = H$, driven by a constant streamwise pressure gradient $dp/dx$.
   - Return 1D sequences `y` (monotonic from `0.0` to `height`), `u`, and `v` sampled at `y`, plus `max_divergence`, `converged`, and `iterations`.
2. `solve_taylor_green(nx, ny, *, t_end=0.5, nu=0.01, rho=1.0, v0=1.0, dt=None) -> TaylorGreenResult`
   - Unsteady 2D incompressible flow on the doubly periodic square $[0, 2\pi) \times [0, 2\pi)$ starting from $u(x,y,0) = -v_0 \cos(x)\sin(y)$ and $v(x,y,0) = v_0 \sin(x)\cos(y)$.
   - Return 1D coordinates `x` (length `nx`) and `y` (length `ny`), and 2D fields `u`, `v`, and `p` indexed as `field[j][i]` corresponding to `(y[j], x[i])`, plus `t_end`, `max_divergence`, and `steps`.
3. `solve_lid_driven_cavity(re, nx, ny, *, lid_velocity=1.0, length=1.0, tol=1e-6) -> CavityResult`
   - Steady 2D incompressible flow inside $[0, L] \times [0, L]$ with top lid ($y = L$) moving at $u = U_{\text{lid}}, v = 0$ and stationary no-slip walls on the other three boundaries, where $\text{Re} = U_{\text{lid}} L / \nu$.
   - Return 1D coordinates `x` and `y` spanning `[0.0, length]`, `u_centerline` sampled along $x = L/2$ at each `y`, `v_centerline` sampled along $y = L/2$ at each `x`, `max_divergence`, `converged`, `iterations`, and optional `psi_min`.

## Engineering Rules

- Use a standard numerical method (for example, Chorin projection on a staggered MAC grid, SIMPLE, or vorticity-streamfunction with recovered velocities). Do not hardcode analytical profiles or published benchmark tables.
- Allowed dependencies: Python 3.11+ standard library, `numpy`, and `scipy`.
- Keep modules cohesive and cleanly separated (for example grid/discretisation, linear/Poisson solver, boundary conditions, time stepping, and benchmark runners).
- Run `pytest` on `tests/test_smoke.py` and your own unit tests before declaring work complete. External hidden checks will evaluate numerical accuracy and grid-refinement convergence across multiple parameter sets.
