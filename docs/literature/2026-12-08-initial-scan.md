# Initial Literature Scan

- **Date:** 2026-12-08
- **Scope:** Multi-agent coding swarm concurrency and scaling (2025-2026), queueing and continuum flow models of software throughput, and 2D incompressible CFD solver benchmarks.
- **Verification boundary:** Entries below were initially compiled from web search indexes and later cross-checked against primary arXiv Atom API and Crossref DOI records in [2026-12-08-primary-audit.md](2026-12-08-primary-audit.md). Full PDF body text and the paywalled scanned PDF of Ghia et al. (1982) remain unchecked directly; figures marked as search-summary only must be verified in the full PDF before citation in `papers/`.

## 1. Multi-Agent Coding Swarms, Concurrency, and Scaling Limits

Adding more coding agents does not scale linearly. Across 2025-2026 preprints, throughput hits a ceiling and then turns down as coordination overhead, merge friction, and premature convergence take over.

- **Towards a Science of Scaling Agent Systems** (Kim et al., `arXiv:2512.08296v3`): Evaluates 260 configurations across 6 benchmarks, 5 canonical architectures, and 3 LLM families under standardized compute budgets. Primary abstract results span `+80.8%` on decomposable financial reasoning to `-70.0%` on sequential planning, with cross-validated $R^2 = 0.373$ ($0.413$ task-grounded) and `87%` held-out architecture selection. Search summaries also mention a "~45%" single-agent threshold. That figure is absent from the abstract and awaits full-PDF verification.
- **Scaling Behavior of Single LLM-Driven Multi-Agent Systems** (`arXiv:2606.00655`): Reports non-monotonic scaling with agent count as coordination cost overtakes parallel work.
- **AgenticFlict: A Large-Scale Dataset of Merge Conflicts in AI Coding Agent Pull Requests on GitHub** (`arXiv:2604.03551`): Measures integration friction in AI-authored pull requests. Textual merge conflicts appear in roughly 27.6% of evaluated PRs, often spanning multiple files.
- **Effective Strategies for Asynchronous Software Engineering Agents (CAID)** (`arXiv:2603.21489`): Introduces Centralized Asynchronous Isolated Delegation using task dependency graphs, isolated `git worktree` workspaces, and test-gated merges back to a main branch.
- **CodeCRDT: Observation-Driven Coordination for Multi-Agent LLM Code Generation** (Pugachev, Oct 2025, arXiv preprint): Replaces explicit message passing with CRDT shared state across 600 trials. Textual merge conflicts drop to zero, yet a reported 5% to 10% semantic conflict rate remains when syntactically clean merges break cross-file invariants. Code volume also inflates, and wall-clock outcomes range from a 21.1% speedup to a 39.4% slowdown depending on task coupling.
- **SPOQ: Specialist Orchestrated Queuing for Multi-Agent Software Engineering** (`arXiv:2606.03115`): Applies queueing and topological task dispatch to multi-agent coding workloads and measures throughput speedups.
- **Scaling Discovery Requires Forgetting** (`arXiv:2610.20563`): Long-horizon coding and optimization agents plateau through anchoring bias. Periodically discarding history and restarting from the best candidate restores scaling.

## 2. Queueing Models, Universal Scalability, and Continuum Flow Analogies

Software throughput and congestion modelling spans three distinct families, and choosing the wrong baseline would make Track B too easy or too narrow to interpret.

- **Closed queueing bounds and Little's Law:** Little's Law ($L = \lambda W$) and closed network bounds ($X(N) = N / (D_{\max} N + Z)$) link concurrency to throughput and wait time, and capture saturation smoothly. Because standard closed queueing bounds are monotonically non-decreasing in concurrency $N$, they cannot on their own predict retrograde throughput collapse when agents thrash.
- **Universal Scalability Law (USL):** Neil Gunther's USL, $X(N) = N / (1 + \alpha(N - 1) + \beta N(N - 1))$, extends Amdahl's Law with a linear contention term ($\alpha$) and a quadratic coherency or crosstalk term ($\beta$). Crucially, USL can be derived from a state-dependent machine-repairman queueing model and *does* predict retrograde collapse past an optimal concurrency $N^*$.
- **Macroscopic continuum traffic-flow models:** First-order Lighthill-Whitham-Richards (LWR) conservation models couple density $\rho$ and flux $q = \rho v(\rho)$ through a fundamental diagram with free-flow, critical-density ($\rho_{\text{crit}}$), and congested regimes where backward-travelling shockwaves form. Second-order models add an explicit pressure or anticipation term so flux responds to spatial contention gradients as well as density.
- **Fluid limits in queueing and robotics:** Recent work applies fluid limits to time-varying many-server queues (`arXiv:2511.06548`), LLM multi-turn scheduling (`Continnum`, `arXiv:2511.02230`), and multi-agent spatial navigation (`arXiv:2401.03960`, `arXiv:2606.11274`).

## 3. Automated CFD Benchmarks and Canonical 2D Incompressible Checks

Recent LLM-for-CFD benchmarks split into workflow configuration (typically OpenFOAM) and writing PDE solvers from scratch.

- **CFDLLMBench** (Somasekharan et al., `arXiv:2509.20374v3`, *Journal of Data-Centric Machine Learning Research*, 2026): Evaluates LLMs on theory (`CFDQuery`), writing PDE solvers from scratch (`CFDCodeBench`), and configuring OpenFOAM workflows (`FoamBench`), scoring executability, solution accuracy, and numerical convergence (code at `NREL-Theseus/cfdllmbench`). Search summaries cite a "92% vs 14-34%" drop. Those numbers await full-PDF verification.
- **CFDAgent** (Xu et al., `arXiv:2507.23693v1`, *Physics of Fluids* 37(11), DOI `10.1063/5.0294696`): Automates Point-E 3D meshing, an immersed boundary flow solver, and post-processing, validated on 3D sphere flows at $\text{Re} = 100$ and $300$. **OpenFOAMGPT** (Pandey et al., 2025) and **MetaOpenFOAM** (Chen et al., 2024-2025) target OpenFOAM case automation (primary PDFs not yet audited).
- **Canonical 2D incompressible references for `targets/cfd-solver/staff/`:**
  - **Plane Poiseuille flow:** Analytical steady parabolic velocity profile between parallel no-slip walls driven by a constant pressure gradient; isolates viscous diffusion and wall boundary conditions without corner singularities.
  - **2D Taylor-Green vortex:** Analytical time-dependent solution on periodic $[0, 2\pi]^2$, $u = -V_0\cos(x)\sin(y)e^{-2\nu t}$, $v = V_0\sin(x)\cos(y)e^{-2\nu t}$, $p = -\frac{\rho V_0^2}{4}(\cos(2x) + \cos(2y))e^{-4\nu t}$; verifies nonlinear advection, pressure projection, temporal decay, and spatial convergence order on a smooth periodic domain.
  - **2D lid-driven cavity (Ghia, Ghia, and Shin, 1982, *J. Comput. Phys.* 48(3), 387-411):** Unit square $[0,1]^2$ with unit top-lid velocity ($U = 1$) and three stationary no-slip walls. The paper tabulates 17 centerline velocity points each along $x = 0.5$ and $y = 0.5$, plus stream-function minima ($\psi_{\min} \approx -0.10342$ at $\text{Re} = 100$ and $-0.11793$ at $\text{Re} = 1000$). Published finite-difference checks typically use $64\times 64$ grids at $\text{Re} = 100$ and at least $128\times 128$ at $\text{Re} = 1000$, targeting under 1% interior centerline deviation while accounting for upper-corner singularities.

## 4. Gap Confirmed and Implications for `starling`

No paper located in this scan pairs a multi-agent coding swarm building a verified 2D incompressible CFD solver from scratch with a pre-registered comparison of macroscopic continuum flow models against queueing baselines on that swarm's git, worktree, session, and test telemetry.

Four concrete design changes follow from this scan before locking `targets/cfd-solver/` or `docs/hypotheses/H-001.md`:

1. **Add Gunther's USL alongside the monotonic closed-queueing baseline in Track B.** Because a plain 2-parameter closed queueing curve cannot turn downward at high concurrency, beating it alone would not show that shared-file pressure adds predictive power beyond density-driven crosstalk. Comparing the flow model against both plain closed queueing and USL tests whether file-level pressure beats a retrograde queueing model that uses concurrency alone.
2. **Keep textual merge conflicts and test-detected semantic rework separate in telemetry.** Findings from `AgenticFlict` and `CodeCRDT` show that worktree or CRDT isolation reduces textual conflicts while leaving semantic integration failures intact. Keeping `merge_conflict` and `rework` countable separately inside `turbulence` prevents hiding semantic breakdown under clean git merges.
3. **Score Track A on numerical error norms and convergence order, not pass/fail alone.** Following `CFDCodeBench` and classical verification practice, `targets/cfd-solver/staff/` should check L2 or relative centerline error against Poiseuille, Taylor-Green, and verified Ghia et al. (1982) tables, plus grid-refinement convergence on Taylor-Green.
4. **Verify primary PDFs before citing exact external numbers.** Before writing `docs/hypotheses/H-001.md`, encoding Ghia's 17-point tables in `staff/`, or drafting `papers/`, download and confirm the primary figures from Ghia et al. (1982) and the arXiv PDFs (`2512.08296`, `2509.20374`, `2604.03551`, `2603.21489`, `2606.03115`).
