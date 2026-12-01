"""Battery pack: 3 cells in series, each a Thevenin equivalent circuit with a lumped thermal model.

Current I is positive when charging.
"""
import math
from bisect import bisect_right

from . import params as P


def ocv(s):
    """Open-circuit voltage of one cell at state of charge s (0..1, can exceed 1 when overcharged)."""
    if s >= 1.0:
        return P.OCV_V[-1] + P.OCV_OVERCHARGE_SLOPE * (s - 1.0)
    if s <= 0.0:
        return P.OCV_V[0] + (P.OCV_V[1] - P.OCV_V[0]) / P.OCV_SOC[1] * s
    i = bisect_right(P.OCV_SOC, s) - 1
    x0, x1 = P.OCV_SOC[i], P.OCV_SOC[i + 1]
    y0, y1 = P.OCV_V[i], P.OCV_V[i + 1]
    return y0 + (y1 - y0) * (s - x0) / (x1 - x0)


def docv(s):
    """Slope dOCV/dSoC (V per unit SoC)."""
    if s >= 1.0:
        return P.OCV_OVERCHARGE_SLOPE
    if s <= 0.0:
        return (P.OCV_V[1] - P.OCV_V[0]) / P.OCV_SOC[1]
    i = bisect_right(P.OCV_SOC, s) - 1
    return (P.OCV_V[i + 1] - P.OCV_V[i]) / (P.OCV_SOC[i + 1] - P.OCV_SOC[i])


def soc_from_ocv(v):
    """Inverse of ocv() inside 0..1 (used once at BMS start-up, when the pack is at rest)."""
    if v <= P.OCV_V[0]:
        return 0.0
    if v >= P.OCV_V[-1]:
        return 1.0
    i = bisect_right(P.OCV_V, v) - 1
    return P.OCV_SOC[i] + (P.OCV_SOC[i + 1] - P.OCV_SOC[i]) * (v - P.OCV_V[i]) / (P.OCV_V[i + 1] - P.OCV_V[i])


class Cell:
    def __init__(self, soc, temp, q_ah, r0, r1, c1, ha):
        self.soc, self.v1, self.temp = soc, 0.0, temp
        self.q_as = q_ah * 3600.0
        self.r0, self.r1, self.ha = r0, r1, ha
        self.tau = r1 * c1
        self.vt = ocv(soc)

    def step(self, current, dt, t_amb):
        a = math.exp(-dt / self.tau)
        self.v1 = a * self.v1 + self.r1 * (1.0 - a) * current
        self.soc += current * dt / self.q_as
        e = ocv(self.soc)
        self.vt = e + self.v1 + self.r0 * current
        q_side = P.K_SIDE * max(current, 0.0) * max(e - P.V_CELL_MAX, 0.0)   # overcharge side reactions
        heat = current * current * self.r0 + self.v1 * self.v1 / self.r1 + q_side
        self.temp += dt * (heat - self.ha * (self.temp - t_amb)) / P.M_CP


class Pack:
    """3S pack. Cell parameters vary randomly around the nominal values (manufacturing spread)."""

    def __init__(self, rng, soc0, t_amb):
        s = P.SPREAD
        self.cells = []
        for _ in range(P.N_CELLS):
            self.cells.append(Cell(
                soc=soc0 + rng.normal(0, 0.005), temp=t_amb,
                q_ah=P.Q_AH * (1 + rng.uniform(-s['Q'], s['Q'])),
                r0=P.R0 * (1 + rng.uniform(-s['R0'], s['R0'])),
                r1=P.R1 * (1 + rng.uniform(-s['R1'], s['R1'])),
                c1=P.C1,
                ha=P.H_A * (1 + rng.uniform(-s['hA'], s['hA']))))

    def step(self, current, dt, t_amb):
        for c in self.cells:
            c.step(current, dt, t_amb)

    @property
    def v_cells(self):
        return [c.vt for c in self.cells]

    @property
    def v_pack(self):
        return sum(c.vt for c in self.cells)
