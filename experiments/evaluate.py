"""Step 2: detection performance (monitor only, charging is never stopped, so every check gets its chance).

11 attacks x 3 strengths x 8 random sessions, plus 40 held-out attack-free sessions.
Run-level metrics follow Tadese et al. (detection rate, delay, false alarms per hour); sample-level metrics follow
Kumar & Mikkili (accuracy, precision, recall, F1 with attack samples labelled 1), so the physics detector can be
compared with their XGBoost numbers.
"""
import csv
import os

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from common import RESULTS, FIGS, load_thresholds, run_many
from evbms import params as P
from evbms.attacks import CATALOG, LEVELS
from evbms.detectors import ALL, LAWS
from evbms.sim import simulate, DETECTION

DUR = 1500.0
DUR_STEALTH = 3600.0   # the stealth attack builds up slowly, so it gets a full hour
SEEDS = 8


def job(args):
    attack, level, seed, thr = args
    rng = np.random.default_rng(seed + 31337)
    t0 = float(rng.uniform(400, 700)) if attack else None
    dur = DUR_STEALTH if attack == 'stealth' else DUR
    o = simulate(seed=seed, attack=attack, level=level, t0=t0 or 0.0, duration=dur, defences=DETECTION,
                 thresholds=thr, respond=False)
    t = o['rec']['t']
    fa = o['first_alarm']
    first = min(fa.values()) if fa else None
    w = t >= P.WARMUP
    label = (t >= t0) if attack else np.zeros_like(t, bool)
    pred = (t >= first) if first is not None else np.zeros_like(t, bool)
    pred_range = (t >= o['range_at']) if o['range_at'] is not None else np.zeros_like(t, bool)

    def conf(p):
        l, p = label[w], p[w]
        return [int((l & p).sum()), int((~l & p).sum()), int((l & ~p).sum()), int((~l & ~p).sum())]  # TP FP FN TN
    false_alarm = first is not None and (attack is None or first < t0)
    return dict(attack=attack or 'none', level=level or '-', seed=seed, t0=t0,
                detected=bool(attack) and first is not None and first >= t0,
                false_alarm=false_alarm,
                delay=(first - t0) if (attack and first is not None and first >= t0) else None,
                first_law=min(fa, key=fa.get) if fa else None,
                laws=sorted(fa, key=fa.get),
                range_delay=(o['range_at'] - t0) if (attack and o['range_at'] is not None and o['range_at'] >= t0) else None,
                conf=conf(pred), conf_range=conf(pred_range))


def prf(c):
    tp, fp, fn, tn = c
    acc = (tp + tn) / max(tp + fp + fn + tn, 1)
    pre = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    f1 = 2 * pre * rec / max(pre + rec, 1e-12)
    return acc, pre, rec, f1


if __name__ == '__main__':
    thr = load_thresholds()
    jobs = [(a, lv, 100 * i + s, thr) for i, a in enumerate(CATALOG) for lv in LEVELS for s in range(SEEDS)]
    jobs += [(None, None, s, thr) for s in range(2000, 2040)]
    out = run_many(job, jobs)

    # ---- per-run table ----
    with open(os.path.join(RESULTS, 'detection_runs.csv'), 'w', newline='') as f:
        wr = csv.writer(f)
        wr.writerow(['attack', 'level', 'seed', 't0_s', 'detected', 'false_alarm', 'delay_s', 'first_law',
                     'laws_fired', 'range_check_delay_s'])
        for r in out:
            wr.writerow([r['attack'], r['level'], r['seed'], r['t0'] and round(r['t0'], 1), r['detected'],
                         r['false_alarm'], r['delay'] is not None and round(r['delay'], 1), r['first_law'],
                         ' '.join(r['laws']), r['range_delay'] is not None and round(r['range_delay'], 1)])

    # ---- summary per attack ----
    rows = []
    for a, (label, src, where, _) in CATALOG.items():
        rs = [r for r in out if r['attack'] == a]
        det = [r for r in rs if r['detected']]
        d = [r['delay'] for r in det]
        rng_d = [r['range_delay'] for r in rs if r['range_delay'] is not None]
        laws = {}
        for r in det:
            laws[r['first_law']] = laws.get(r['first_law'], 0) + 1
        rows.append(dict(attack=a, label=label, where=where, runs=len(rs), rate=len(det) / len(rs),
                         median_delay=float(np.median(d)) if d else None, max_delay=max(d) if d else None,
                         first_law=max(laws, key=laws.get) if laws else '-',
                         range_rate=len(rng_d) / len(rs)))
    ben = [r for r in out if r['attack'] == 'none']
    hours = len(ben) * (DUR - P.WARMUP) / 3600
    n_fa = sum(r['false_alarm'] for r in ben)
    pre = [r for r in out if r['attack'] != 'none']
    pre_hours = sum(r['t0'] - P.WARMUP for r in pre) / 3600
    pre_fa = sorted({r['seed'] for r in pre if r['false_alarm']})
    tot = np.sum([r['conf'] for r in out], axis=0)
    tot_r = np.sum([r['conf_range'] for r in out], axis=0)

    with open(os.path.join(RESULTS, 'detection_summary.md'), 'w') as f:
        f.write('| Attack | Acts on | Detected | Median delay | Worst delay | Caught first by | Range check alone |\n')
        f.write('|---|---|---|---|---|---|---|\n')
        for r in rows:
            md = f"{r['median_delay']:.1f} s" if r['median_delay'] is not None else '-'
            mx = f"{r['max_delay']:.1f} s" if r['max_delay'] is not None else '-'
            f.write(f"| {r['label']} | {r['where']} | {r['rate']*100:.0f} % ({r['runs']} runs) | {md} | {mx} | "
                    f"{LAWS[r['first_law']][0] if r['first_law'] != '-' else '-'} | {r['range_rate']*100:.0f} % |\n")
        f.write(f"\nAttack-free: {len(ben)} held-out sessions, {hours:.1f} h of charging, {n_fa} false alarms. "
                f"Before the attack starts in the {len(pre)} attack sessions ({pre_hours:.1f} h more): false alarms in "
                f"{len(pre_fa)} session(s){' (seed ' + ', '.join(map(str, pre_fa)) + ')' if pre_fa else ''}.\n\n")
        f.write('Sample-level (Kumar & Mikkili metrics, attack samples = positive class):\n\n')
        f.write('| Detector | Accuracy | Precision | Recall | F1 |\n|---|---|---|---|---|\n')
        for name, c in [('Physics residuals (this work)', tot), ('Range check alone', tot_r)]:
            acc, pre, rec, f1 = prf(c)
            f.write(f'| {name} | {acc*100:.2f} % | {pre*100:.2f} % | {rec*100:.2f} % | {f1*100:.2f} % |\n')
        f.write('| XGBoost, Kumar & Mikkili (reported on their own data, 30 % test split) '
                '| 99.91 % | 98.41 % | 100 % | 99.20 % |\n')
        st = [r for r in out if r['attack'] == 'stealth']
        inside = sum(any(l not in ('xd_voltage', 'xd_current') for l in r['laws']) for r in st)
        f.write(f"\nStealth attack: {inside} of {len(st)} runs raised any check inside the BMS; "
                f"{sum(r['detected'] for r in st)} of {len(st)} were caught by the charger-vs-BMS (cross-domain) check.\n")
    print(open(os.path.join(RESULTS, 'detection_summary.md')).read())

    # ---- heatmap: share of runs in which each law fired ----
    laws = [l for l in ALL if any(l in r['laws'] for r in out)]
    M = np.array([[np.mean([l in r['laws'] for r in out if r['attack'] == a]) for l in laws] for a in CATALOG])
    fig, ax = plt.subplots(figsize=(11, 6))
    im = ax.imshow(M, cmap='Blues', vmin=0, vmax=1)
    ax.set_xticks(range(len(laws)), [LAWS[l][0] for l in laws], rotation=40, ha='right', fontsize=8)
    ax.set_yticks(range(len(CATALOG)), [v[0] for v in CATALOG.values()], fontsize=9)
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            if M[i, j] > 0:
                ax.text(j, i, f'{M[i, j]*100:.0f}', ha='center', va='center', fontsize=7,
                        color='white' if M[i, j] > 0.6 else 'black')
    fig.colorbar(im, ax=ax, label='share of runs where the check fired')
    ax.set_title('Which physical law catches which attack (24 runs per attack)')
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, 'law_vs_attack.png'), dpi=150)
