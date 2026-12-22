# CFD Solver Staff Checks

This directory holds the hidden numerical verification suite for Track A runs. Never copy these files into a swarm's fresh solver repository.

## Running Against a Fresh Solver Repository

Set `STARLING_SOLVER_REPO` to the path of the fresh Track A solver repository and invoke `pytest` from the `starling` root:

```powershell
$env:STARLING_SOLVER_REPO = "C:\path\to\fresh-solver-repo"
py -m pytest targets/cfd-solver/staff/test_benchmarks.py -v --junitxml=data/raw/E-001-staff.xml
```

When `STARLING_SOLVER_REPO` is unset, `test_benchmarks.py` skips cleanly so running `py -m pytest` inside `starling` tests the package and staff verification helpers without requiring a built solver.

## Verification Criteria

1. **Plane Poiseuille flow (`benchmarks.evaluate_poiseuille`):** Checks two distinct parameter combinations (`height`, `dp_dx`, `mu`) against the exact parabolic profile $u(y) = -\frac{1}{2\mu}\frac{dp}{dx} y(H - y)$ and $v = 0$. Passing requires relative L2 error below `1e-2` and `max_divergence <= 1e-5`.
2. **2D Taylor-Green vortex (`benchmarks.evaluate_taylor_green` and `observed_convergence_order`):** Evaluates velocity fields against $u = -v_0\cos(x)\sin(y)e^{-2\nu t}$ and $v = v_0\sin(x)\cos(y)e^{-2\nu t}$ across `32x32` and `64x64` grids. Passing requires relative L2 error below `2e-2` on `64x64`, kinetic energy decay error below `2e-2`, and observed spatial convergence order of at least `1.5`.
3. **2D lid-driven cavity (`ghia_1982.py` and `benchmarks.evaluate_lid_driven_cavity`):** Compares linearly interpolated centerline velocities $u(0.5, y)$ and $v(x, 0.5)$ against the 17-point Tables I and II of Ghia, Ghia, and Shin (1982), *J. Comput. Phys.* 48(3), 387-411, at $\text{Re} = 100$ (`64x64`), $\text{Re} = 400$ (`128x128`), and $\text{Re} = 1000$ (`128x128`). Passing requires centerline RMSE under `0.015` and maximum pointwise deviation under `0.035`. By default, `exclude_known_errata=True` omits the documented original-table typo at $\text{Re} = 400, x = 0.9063$ (`-0.23827`), while preserving the printed value in `ghia_1982.py`.

## Calibration Baseline (2026-12-09)

A reference 2nd-order solver (direct finite-difference Poiseuille, RK2 FFT projection Taylor-Green, coupled vorticity-streamfunction Newton cavity) built in an isolated scratch repository passed all 6 checks in `7.46s`:

- Poiseuille (`ny=33`): relative L2 error `7.68e-16`, `max_divergence = 0.0`.
- Taylor-Green (`32x32` to `64x64`, `t_end=0.5`, `nu=0.05`): `64x64` relative L2 error `4.02e-5`, `max_divergence = 7.22e-16`, observed spatial order `1.9985`.
- Lid-driven cavity vs Ghia (1982): $\text{Re} = 100$ (`64x64`) `u_rmse = 0.00135`, `v_rmse = 0.00278`, $\psi_{\min} = -0.10270$; $\text{Re} = 400$ (`128x128`, 16 `v` points) `u_rmse = 0.00264`, `v_rmse = 0.00226`, $\psi_{\min} = -0.11275$; $\text{Re} = 1000$ (`128x128`) `u_rmse = 0.00827`, `v_rmse = 0.00550`, `max_abs_error = 0.01405`, $\psi_{\min} = -0.11541$.
