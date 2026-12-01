"""Attack library. Each attack uses the formula from the paper it is taken from.

Where an attack acts:
  sensor   before the sensor front end signs the frame (physical / analog / calibration memory)
  bus      on the sensor bus between front end and BMS (in transit, after signing)
  link     on the charger <-> BMS charging link
  charger  inside the charger (firmware)
  radio    on the wireless channel (jamming)
"""
from . import params as P
from .battery import ocv

# name: (label, source paper and formula, where it acts, 3 strength levels low/medium/high)
CATALOG = {
    'fdi_bias': ('False data injection, offset', "Kumar & Mikkili: V' = V + dV",
                 'bus', [-0.05, -0.10, -0.20]),                       # dV per cell (V), hides a high voltage
    'fdi_scale': ('False data injection, scaling', "Kumar & Mikkili: I' = m x I",
                  'bus', [0.90, 0.75, 0.50]),                        # m
    'freeze': ('Sensor spoofing, frozen values', 'Kumar & Mikkili: sensor readings frozen',
               'bus', [1, 1, 1]),
    'emi_noise': ('Noise injection / EMI', "Kumar & Mikkili: V' = V + N(0, s); Murlidharan: EMI fault injection",
                  'sensor', [0.010, 0.025, 0.050]),                  # s (V)
    'temp_bias': ('Temperature sensor biasing', 'Murlidharan: offset bias or changed calibration factor',
                  'sensor', [('bias', -3.0), ('bias', -8.0), ('scale', 0.6)]),
    'tamper': ('Charger firmware tampering', 'Kumar & Mikkili: current reference of the charger controller changed',
               'charger', [(1.2, 0.3), (1.5, 0.8), (2.0, 1.5)]),     # (gain, offset A) in the patched firmware
    'mitm_request': ('Man-in-the-middle on charging link', 'Kumar & Mikkili / Murlidharan: messages changed in transit',
                     'link', [1.3, 1.6, 2.0]),                       # current request multiplied by this
    'replay': ('Replay of old messages', 'Murlidharan / Tadese: recorded frames re-sent as new',
               'bus', [60.0, 120.0, 180.0]),                         # age of the replayed data (s)
    'timestamp': ('Timestamp manipulation', 'Murlidharan: timestamps altered, data unchanged',
                  'bus', [0.9, 0.7, 0.5]),                           # clock rate seen by the BMS
    'jamming': ('Jamming of wireless sensor link', 'Murlidharan: jamming attack on wireless BMS',
                'radio', [0.3, 0.7, 1.0]),                           # share of the band the jammer covers
    'stealth': ('Stealthy model-consistent FDI', 'Tadese: z\' = z + Hc, consistent with the model',
                'bus', [0.02, 0.05, 0.10]),                          # SoC shift c the attacker builds up
}

LEVELS = ['low', 'medium', 'high']


class Attack:
    """One attack instance. The simulator calls the hook that matches where the attack acts."""

    def __init__(self, name, level, t0, rng, thresholds=None):
        self.name, self.level, self.t0, self.rng = name, level, t0, rng
        self.label, self.source, self.where, levels = CATALOG[name]
        self.param = levels[LEVELS.index(level) if isinstance(level, str) else level]
        self.frozen = None
        self.history = []          # (t, payload) recorded by the attacker for the replay attack
        # Stealth attacker knows the BMS thresholds (fully informed adversary, Tadese level L4) and ramps the
        # SoC shift just slowly enough that the SoC-vs-charge check stays at half its threshold.
        thr = (thresholds or {}).get('charge_balance')
        self.stealth_rate = (0.5 * thr / (P.Q_AH * 3600.0 * P.WIN_CHARGE)) if thr else 0.05 / 1800.0

    def active(self, t):
        return t >= self.t0

    # ---- before signing: analog / calibration attacks ----
    def pre_sign(self, meas, t):
        if not self.active(t):
            return
        if self.name == 'emi_noise':
            s = self.param
            meas['v_cells'] = [v + self.rng.normal(0, s) for v in meas['v_cells']]
            meas['v_pack'] += self.rng.normal(0, s * 3 ** 0.5)
        elif self.name == 'temp_bias':
            kind, x = self.param
            if kind == 'bias':
                meas['temps'] = [T + x for T in meas['temps']]
            else:
                meas['temps'] = [T * x for T in meas['temps']]

    # ---- in transit on the sensor bus ----
    def in_transit(self, frame, t, true_socs):
        """frame = dict(ctr, ts, payload=[v1, v2, v3, vpack, i, T1, T2, T3], tag). Returns the frame the BMS gets."""
        if self.name == 'replay':
            self.history.append((t, frame['payload']))
        if not self.active(t) or self.where != 'bus':
            return frame
        p = list(frame['payload'])
        n = P.N_CELLS
        if self.name == 'fdi_bias':
            dv = self.param
            for k in range(n):
                p[k] += dv
            lo, hi = P.ATTACK_PACK_V          # keep the injected values inside Kumar & Mikkili's limits
            p[:n] = [min(max(v, lo / n), hi / n) for v in p[:n]]
        elif self.name == 'fdi_scale':
            p[n + 1] = min(max(p[n + 1] * self.param, P.ATTACK_I[0]), P.ATTACK_I[1])
        elif self.name == 'freeze':
            if self.frozen is None:
                self.frozen = list(p)
            p = list(self.frozen)
        elif self.name == 'replay':
            target = t - self.param
            i = int(round(target / P.DT))
            if 0 <= i < len(self.history):
                p = list(self.history[i][1])
        elif self.name == 'timestamp':
            frame = dict(frame, ts=self.t0 + (frame['ts'] - self.t0) * self.param)
        elif self.name == 'stealth':
            c = min(self.param, self.stealth_rate * (t - self.t0))      # SoC shift built up so far
            dv_sum = 0.0
            for k in range(n):
                dv = ocv(true_socs[k] - c) - ocv(true_socs[k])          # a = H c: what a cell at SoC - c would read
                p[k] += dv
                dv_sum += dv
            p[n] += dv_sum                                              # pack sensor kept consistent too
        # The attacker has no key, so the tag it forwards is the original one (now wrong if anything changed).
        return dict(frame, payload=p)

    # ---- on the charging link ----
    def request(self, i_req, t):
        if self.name == 'mitm_request' and self.active(t):
            return min(i_req * self.param, P.ATTACK_I[1])
        return i_req

    # ---- radio ----
    def jam_share(self, t):
        return self.param if (self.name == 'jamming' and self.active(t)) else 0.0

    # ---- charger firmware (malicious over-the-air update at t0) ----
    def firmware_patch(self):
        return self.param if self.name == 'tamper' else None
