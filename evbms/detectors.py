"""Physics-residual detection (method of Tadese et al. 2026, rebuilt for a BMS).

Each check measures how far the data breaks one physical law. Thresholds are learned only from attack-free
runs (99.9th percentile x margin), so no attack examples are needed. An alarm needs 2 of the last 3 samples
over the threshold, and every alarm names the law that was broken.
"""
import math
from collections import deque

from . import params as P

# law id: (what it checks, physical law behind it, source)
LAWS = {
    'kirchhoff': ('Pack sensor = sum of cell voltages', 'Kirchhoff voltage law', 'Tadese R1'),
    'cell_model': ('Cell voltage matches Kalman prediction (chi-square)', 'Cell equivalent circuit', 'Tadese R2'),
    'charge_balance': ('SoC change matches charge counted (60 s)', 'Charge conservation', 'Tadese R4'),
    'command_response': ('Measured current follows the BMS request', 'Charger dynamics', 'Tadese R5'),
    'xd_voltage': ('Charger meter voltage = BMS pack voltage', 'Cross-domain check', 'Tadese R3'),
    'xd_current': ('Charger meter current = BMS current', 'Cross-domain check', 'Tadese R3'),
    'thermal': ('Temperature matches heat balance', 'Heat balance (thermal model)', 'Murlidharan'),
    'stale': ('Readings keep changing (2 s window)', 'Real sensors are never perfectly still', 'Tadese R6'),
    'noise': ('Sensor noise stays at its normal level', 'Sensor noise band', 'Kumar & Mikkili'),
    'auth': ('Message tag is valid (HMAC)', 'Message authentication', 'Murlidharan'),
    'freshness': ('Message counter always increases', 'Freshness', 'Murlidharan'),
    'timestamp': ('Timestamp matches the counter', 'Clock consistency', 'Murlidharan'),
    'link_timeout': ('No 1 s gap in the data (10 frames)', 'Link availability', 'Murlidharan'),
}
CONTINUOUS = ['kirchhoff', 'cell_model', 'charge_balance', 'command_response', 'xd_voltage', 'xd_current',
              'thermal', 'stale', 'noise']
BINARY = ['auth', 'freshness', 'timestamp', 'link_timeout']
PHYSICS = CONTINUOUS           # needs calibration
ALL = CONTINUOUS + BINARY


class Monitor:
    """Computes all residuals every sample and turns them into confirmed alarms."""

    def __init__(self, thresholds=None, enabled=True):
        self.thr = thresholds or {}
        self.enabled = enabled
        nwin = int(round(P.WIN_CHARGE / P.DT))
        nst = int(round(P.WIN_STALE / P.DT))
        self.soc_buf = deque(maxlen=nwin + 1)
        self.q_buf = deque(maxlen=nwin + 1)
        self.qcum = 0.0
        self.i_model = 0.0
        self.prev_payload = None
        self.rep_buf = deque(maxlen=nst)
        self.d2_buf = deque(maxlen=nst)
        self.last_ctr, self.last_ts = None, None
        self.missing = 0
        self.flags = {k: deque(maxlen=P.PERSIST_W) for k in ALL}
        self.first = {}                     # law -> time of first confirmed alarm

    def residuals(self, t, dt_used, bms, status, ctr, ts, chg_v, chg_i, i_req_prev):
        n = P.N_CELLS
        m = bms.meas
        r = {}
        r['kirchhoff'] = abs(m[n] - sum(m[:n]))
        r['cell_model'] = sum(e.innov * e.innov / e.S for e in bms.ekf)
        # charge conservation over 60 s
        self.qcum += m[n + 1] * dt_used
        self.soc_buf.append(bms.soc)
        self.q_buf.append(self.qcum)
        if len(self.soc_buf) == self.soc_buf.maxlen and t >= P.SETTLE_CHARGE:   # estimator settled
            dq_soc = (self.soc_buf[-1] - self.soc_buf[0]) * P.Q_AH * 3600.0
            r['charge_balance'] = abs(dq_soc - (self.q_buf[-1] - self.q_buf[0]))
        else:
            r['charge_balance'] = 0.0
        # the charger should follow the request with its first-order lag
        a = 1.0 - math.exp(-P.DT / P.TAU_CHARGER)
        self.i_model += a * (i_req_prev - self.i_model)
        if not bms.contactor:
            self.i_model = 0.0
        r['command_response'] = abs(m[n + 1] - self.i_model)
        r['xd_voltage'] = abs(chg_v - (m[n] + m[n + 1] * P.R_CABLE))
        r['xd_current'] = abs(chg_i - m[n + 1])
        r['thermal'] = abs(max(m[n + 2:n + 2 + n]) - bms.t_pred)
        # signal plausibility, on received frames only (missing frames are the link-timeout check's job)
        if status == 'ok':
            if self.prev_payload is not None:
                self.rep_buf.append(1.0 if m == self.prev_payload else 0.0)
                self.d2_buf.append(sum((m[k] - self.prev_payload[k]) ** 2 for k in range(n)) / n)
            self.prev_payload = list(m)
        r['stale'] = sum(self.rep_buf) / len(self.rep_buf) if self.rep_buf else 0.0
        r['noise'] = math.sqrt(sum(self.d2_buf) / len(self.d2_buf)) if self.d2_buf else 0.0
        # message timing
        r['auth'] = 1.0 if status == 'auth_fail' else 0.0
        if status == 'missing' or status == 'auth_fail':
            self.missing += 1
            r['freshness'] = r['timestamp'] = 0.0
        else:
            self.missing = 0
            r['freshness'] = 1.0 if (self.last_ctr is not None and ctr <= self.last_ctr) else 0.0
            if self.last_ts is not None:
                err = abs((ts - self.last_ts) - (ctr - self.last_ctr) * P.DT)
                r['timestamp'] = 1.0 if err > P.TS_TOL else 0.0
            else:
                r['timestamp'] = 0.0
            self.last_ctr, self.last_ts = ctr, ts
        r['link_timeout'] = 1.0 if self.missing >= P.LINK_TIMEOUT else 0.0
        return r

    def check(self, t, r):
        """Returns the list of laws confirmed for the first time at this sample."""
        new = []
        if not self.enabled or t < P.WARMUP:
            return new
        for k in ALL:
            if k in BINARY:
                over = r[k] > 0.5
            else:
                th = self.thr.get(k)
                over = th is not None and r[k] > th
            f = self.flags[k]
            f.append(over)
            if sum(f) >= P.PERSIST_K and k not in self.first:
                self.first[k] = t
                new.append(k)
        return new
