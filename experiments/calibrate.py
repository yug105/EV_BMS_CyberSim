"""Step 1: learn detection thresholds from attack-free runs only (one-class calibration, Tadese et al.).

150 attack-free runs (random start SoC, ambient temperature, charge current, cell spread) are simulated;
for each physics check the threshold = 99.9th percentile of its residual x safety margin.
40 further attack-free runs, never used for calibration, then check the false-alarm rate.
"""
import json

import numpy as np

from common import THR_FILE, run_many
from evbms import params as P
from evbms.detectors import CONTINUOUS
from evbms.sim import simulate, DETECTION

DUR = 1500.0


def benign(seed):
    o = simulate(seed=seed, duration=DUR, defences=DETECTION, respond=False)
    w = o['rec']['t'] >= P.WARMUP
    return {k: o['res'][k][w] for k in CONTINUOUS}


def check(args):
    seed, thr = args
    o = simulate(seed=seed, duration=DUR, defences=DETECTION, thresholds=thr, respond=False)
    return o['first_alarm'], o['range_at']


if __name__ == '__main__':
    cal = run_many(benign, list(range(1000, 1150)))
    thr = {}
    for k in CONTINUOUS:
        v = np.concatenate([c[k] for c in cal])
        thr[k] = float(np.percentile(v, P.CAL_PERCENTILE) * P.THRESH_MARGIN)
    # Real sensors never repeat a whole frame exactly, so the calibrated stale threshold comes out at 0.
    # Require at least 5 identical frames in the 2 s window (25 %) before calling the data stale.
    thr['stale'] = max(thr['stale'], 0.25)
    with open(THR_FILE, 'w') as f:
        json.dump(thr, f, indent=1)
    print('thresholds:', json.dumps(thr, indent=1))

    out = run_many(check, [(s, thr) for s in range(2000, 2040)])
    fa = [(s, a) for s, (a, _) in zip(range(2000, 2040), out) if a]
    hours = 40 * (DUR - P.WARMUP) / 3600
    print(f'held-out attack-free runs: 40 ({hours:.1f} h of charging); runs with a false alarm: {len(fa)}')
    for s, a in fa:
        print('  seed', s, a)
