"""Published 2D lid-driven cavity reference data from Ghia, Ghia, and Shin (1982).

Reference:
    U. Ghia, K. N. Ghia, and C. T. Shin (1982), "High-Re solutions for
    incompressible flow using the Navier-Stokes equations and a multigrid
    method", Journal of Computational Physics, 48(3), 387-411.

Table I lists u-velocity along the vertical geometric centerline (x = 0.5) at
17 y-locations on the 129x129 grid. Table II lists v-velocity along the
horizontal geometric centerline (y = 0.5) at 17 x-locations.

Erratum note:
    The originally printed Table II value at Re = 400, x = 0.9063 (-0.23827) is
    a documented typographical error in the 1982 paper. The printed value is
    retained here verbatim and flagged in `KNOWN_ERRATA` so benchmark checks
    exclude it by default while keeping the raw transcription faithful.
"""

from __future__ import annotations

# 17 y-coordinates along x = 0.5 (ordered from bottom wall y=0 to moving lid y=1)
GHIA_Y: tuple[float, ...] = (
    0.0000,
    0.0547,
    0.0625,
    0.0703,
    0.1016,
    0.1719,
    0.2813,
    0.4531,
    0.5000,
    0.6172,
    0.7344,
    0.8516,
    0.9531,
    0.9609,
    0.9688,
    0.9766,
    1.0000,
)

# Table I: u(0.5, y) for Re = 100, 400, 1000
GHIA_U: dict[int, tuple[float, ...]] = {
    100: (
        0.00000,
        -0.03717,
        -0.04192,
        -0.04775,
        -0.06434,
        -0.10150,
        -0.15662,
        -0.21090,
        -0.20581,
        -0.13641,
        0.00332,
        0.23151,
        0.68717,
        0.73722,
        0.78871,
        0.84123,
        1.00000,
    ),
    400: (
        0.00000,
        -0.08186,
        -0.09266,
        -0.10338,
        -0.14612,
        -0.24299,
        -0.32726,
        -0.17119,
        -0.11477,
        0.02135,
        0.16256,
        0.29093,
        0.55892,
        0.61756,
        0.68439,
        0.75837,
        1.00000,
    ),
    1000: (
        0.00000,
        -0.18109,
        -0.20196,
        -0.22220,
        -0.29730,
        -0.38289,
        -0.27805,
        -0.10648,
        -0.06080,
        0.05702,
        0.18719,
        0.33304,
        0.46604,
        0.51117,
        0.57492,
        0.65928,
        1.00000,
    ),
}

# 17 x-coordinates along y = 0.5 (ordered from left wall x=0 to right wall x=1)
GHIA_X: tuple[float, ...] = (
    0.0000,
    0.0625,
    0.0703,
    0.0781,
    0.0938,
    0.1563,
    0.2266,
    0.2344,
    0.5000,
    0.8047,
    0.8594,
    0.9063,
    0.9453,
    0.9531,
    0.9609,
    0.9688,
    1.0000,
)

# Table II: v(x, 0.5) for Re = 100, 400, 1000
GHIA_V: dict[int, tuple[float, ...]] = {
    100: (
        0.00000,
        0.09233,
        0.10091,
        0.10890,
        0.12317,
        0.16077,
        0.17507,
        0.17527,
        0.05454,
        -0.24533,
        -0.22445,
        -0.16914,
        -0.10313,
        -0.08864,
        -0.07391,
        -0.05906,
        0.00000,
    ),
    400: (
        0.00000,
        0.18360,
        0.19713,
        0.20920,
        0.22965,
        0.28124,
        0.30203,
        0.30174,
        0.05186,
        -0.38598,
        -0.44993,
        -0.23827,  # Known original-paper typo; flagged in KNOWN_ERRATA
        -0.22847,
        -0.19254,
        -0.15663,
        -0.12146,
        0.00000,
    ),
    1000: (
        0.00000,
        0.27485,
        0.29012,
        0.30353,
        0.32627,
        0.37095,
        0.33075,
        0.32235,
        0.02526,
        -0.31966,
        -0.42665,
        -0.51500,
        -0.39188,
        -0.33714,
        -0.27669,
        -0.21388,
        0.00000,
    ),
}

# Primary-vortex stream-function minima reported in Ghia et al. (1982)
GHIA_PSI_MIN: dict[int, float] = {
    100: -0.10342,
    400: -0.11391,
    1000: -0.11793,
}

# Tuple of (reynolds_number, component, coordinate) entries with documented source errata
KNOWN_ERRATA: frozenset[tuple[int, str, float]] = frozenset({(400, "v", 0.9063)})
