"""BMS: state estimation (extended Kalman filter per cell), thermal observer and CC-CV charge control.

The BMS only knows the nominal cell parameters, not the true (spread) ones of this pack.
"""
import math

from . import params as P
from .battery import ocv, docv, soc_from_ocv


class CellEKF:
    """2-state EKF per cell: x = [SoC, V1], measurement Vt = OCV(SoC) + V1 + R0*I."""
    QN = (1e-10, 1e-6)          # process noise
    RN = 2.5e-5                 # measurement noise variance (sensor noise + model error, about 5 mV)

    def __init__(self, v0):
        self.s, self.v1 = soc_from_ocv(v0), 0.0
        self.p11, self.p12, self.p22 = 1e-3, 0.0, 1e-4
        self.innov, self.S = 0.0, self.RN

    def step(self, i, v_meas, dt):
        tau = P.R1 * P.C1
        a = math.exp(-dt / tau) if dt > 0 else 1.0
        # predict
        self.s += i * dt / (P.Q_AH * 3600.0)
        self.v1 = a * self.v1 + P.R1 * (1 - a) * i
        p11 = self.p11 + self.QN[0]
        p12 = a * self.p12
        p22 = a * a * self.p22 + self.QN[1]
        # update
        h1 = docv(self.s)
        y = ocv(self.s) + self.v1 + P.R0 * i
        self.innov = v_meas - y
        S = h1 * h1 * p11 + 2 * h1 * p12 + p22 + self.RN
        k1 = (h1 * p11 + p12) / S
        k2 = (h1 * p12 + p22) / S
        self.s += k1 * self.innov
        self.v1 += k2 * self.innov
        self.p11 = p11 - k1 * (h1 * p11 + p12)
        self.p12 = p12 - k1 * (h1 * p12 + p22)
        self.p22 = p22 - k2 * (h1 * p12 + p22)
        self.S = S


class BMS:
    def __init__(self, i_cc, first_payload, t_amb):
        n = P.N_CELLS
        self.i_cc = i_cc
        self.ekf = [CellEKF(v) for v in first_payload[:n]]
        self.meas = list(first_payload)          # last accepted measurement (held if a frame is missing)
        self.t_amb = t_amb
        self.t_model = max(first_payload[n + 2:n + 2 + n])
        self.t_pred = self.t_model
        self.i_cv = i_cc                         # integrator of the constant-voltage loop
        self.phase = 'CC'
        self.done = False
        self.contactor = True
        self.stop_reason = None
        self.ramp_from, self.ramp_t = None, None

    # ---------- estimation ----------
    def estimate(self, dt):
        n = P.N_CELLS
        i = self.meas[n + 1]
        for k in range(n):
            self.ekf[k].step(i, self.meas[k], dt)
        # thermal observer: nominal model driven by measured current, slowly corrected by the sensor
        t_meas = max(self.meas[n + 2:n + 2 + n])
        heat = i * i * (P.R0 + P.R1)
        self.t_pred = self.t_model + dt * (heat - P.H_A * (self.t_model - self.t_amb)) / P.M_CP
        self.t_model = self.t_pred + 0.002 * (t_meas - self.t_pred)

    @property
    def soc(self):
        return sum(e.s for e in self.ekf) / len(self.ekf)

    # ---------- basic protection (range check, always on) ----------
    def range_trip(self):
        n = P.N_CELLS
        vmax = max(self.meas[:n])
        tmax = max(self.meas[n + 2:n + 2 + n])
        i = self.meas[n + 1]
        if vmax > P.V_TRIP:
            return f'cell voltage {vmax:.3f} V > {P.V_TRIP} V'
        if tmax > P.T_TRIP:
            return f'temperature {tmax:.1f} C > {P.T_TRIP} C'
        if i > P.C_RATE_MAX * P.Q_AH * 1.05:
            return f'current {i:.2f} A > {P.C_RATE_MAX}C'
        return None

    # ---------- charge control ----------
    def request(self, t, dt):
        """Current the BMS asks the charger for (CC-CV, with temperature derating)."""
        if not self.contactor:
            return 0.0
        if self.ramp_from is not None:                       # safe shutdown: ramp current to zero in 2 s, then open
            r = max(0.0, 1 - (t - self.ramp_t) / 2.0)
            if r == 0.0:
                self.contactor = False
            return self.ramp_from * r
        if self.done:
            return 0.0
        n = P.N_CELLS
        vmax = max(self.meas[:n])
        self.i_cv += P.CV_KI * (P.V_CELL_MAX - vmax) * dt
        self.i_cv = min(max(self.i_cv, 0.0), self.i_cc)
        if self.i_cv < self.i_cc - 1e-6:
            self.phase = 'CV'
        i_req = min(self.i_cc, self.i_cv)
        tmax = max(self.meas[n + 2:n + 2 + n])
        if tmax > P.T_DERATE:
            i_req *= max(0.0, (P.T_TRIP - tmax) / (P.T_TRIP - P.T_DERATE))
        if self.phase == 'CV' and i_req < P.I_CUTOFF_C * P.Q_AH:
            self.done = True                                 # charge complete: request zero current
            return 0.0
        self.last_req = i_req
        return i_req

    def shutdown(self, t, reason):
        """Response: stop charging (ramp down, then open the contactor)."""
        if self.ramp_from is None and self.contactor:
            self.ramp_from = getattr(self, 'last_req', self.i_cc)
            self.ramp_t = t
            self.stop_reason = reason
