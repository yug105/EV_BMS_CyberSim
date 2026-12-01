"""Step 3: what each attack does to the real cell during a full charge, under three defence set-ups.

Basic BMS          range check only (cell voltage, temperature, current limits), as in an ordinary BMS
+ Detection        physics-residual monitor; a confirmed alarm stops charging
+ Prevention       detection + HMAC on every message + secure boot + frequency hopping (full system)

Full charge from 30 % SoC at 1C, 25 C ambient, attack (medium strength) starts at t = 900 s.
"""
import os

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from common import RESULTS, FIGS, load_thresholds, run_many
from evbms.attacks import CATALOG
from evbms.sim import simulate, NO_DEFENCE, DETECTION, FULL

T0, DUR = 900.0, 4800.0
CONFIGS = [('Basic BMS', NO_DEFENCE), ('+ Detection', DETECTION), ('+ Prevention (full)', FULL)]


def job(args):
    attack, level, cname, d, thr = args
    o = simulate(seed=42, attack=attack, level=level, t0=T0, duration=DUR, soc0=0.30, t_amb=25.0, i_cc_c=1.0,
                 defences=d, thresholds=thr, respond=True)
    r = o['rec']
    after = [e for e in o['events'] if e[0] >= T0] if attack else o['events']
    return dict(attack=attack or 'none', level=level, config=cname, vmax=float(r['vmax_true'].max()),
                tmax=float(r['tmax_true'].max()), soc_end=float(r['soc_true'][-1]),
                stopped=o['stopped_at'], reason=o['stop_reason'], first_event=after[0] if after else None,
                t=r['t'][::10], v_true=r['vmax_true'][::10], v_bms=r['vmax_bms'][::10], i=r['i'][::10])


if __name__ == '__main__':
    thr = load_thresholds()
    jobs = [(None, 'medium', c, d, thr) for c, d in CONFIGS[:1]]
    jobs += [(a, 'medium', c, d, thr) for a in CATALOG for c, d in CONFIGS]
    jobs += [('jamming', 'low', c, d, thr) for c, d in CONFIGS]      # partial jamming: where hopping helps
    out = run_many(job, jobs)
    base = out[0]

    def outcome(r):
        if r['stopped'] is not None:
            why = r['reason'] or (r['first_event'][1] if r['first_event'] else '')
            return f"stopped {r['stopped'] - T0:.1f} s after attack ({why})"
        if r['first_event'] and 'secure boot' in r['first_event'][1]:
            return 'secure boot refused the patched firmware; charging went on normally'
        if r['soc_end'] > 1.0 or r['vmax'] > 4.21:
            return 'not stopped: battery overcharged'
        return 'not stopped; charge ended normally'

    def volts(v):
        return '> 4.6 V (thermal runaway)' if v > 4.6 else f'{v:.3f} V'

    def temp(T):
        return '> 100 C' if T > 100 else f'{T:.1f} C'

    with open(os.path.join(RESULTS, 'impact_summary.md'), 'w') as f:
        f.write(f"Attack-free full charge: peak cell {base['vmax']:.3f} V, peak {base['tmax']:.1f} C, "
                f"ends at {base['soc_end']*100:.1f} % SoC.\n\n")
        f.write('| Attack (strength) | Set-up | Peak true cell V | Peak temp | Final true SoC | Outcome |\n')
        f.write('|---|---|---|---|---|---|\n')
        for r in out[1:]:
            soc = '> 150 %' if r['soc_end'] > 1.5 else f"{r['soc_end']*100:.1f} %"
            f.write(f"| {CATALOG[r['attack']][0]} ({r['level']}) | {r['config']} | {volts(r['vmax'])} | "
                    f"{temp(r['tmax'])} | {soc} | {outcome(r)} |\n")
    print(open(os.path.join(RESULTS, 'impact_summary.md')).read())

    # ---- figure: true max cell voltage for each attack and defence set-up ----
    names = list(CATALOG)
    fig, axes = plt.subplots(4, 3, figsize=(15, 13), sharex=True)
    cols = {'Basic BMS': '#c0392b', '+ Detection': '#2471a3', '+ Prevention (full)': '#1e8449'}
    for ax, a in zip(axes.flat, names):
        for r in out:
            if r['attack'] == a and r['level'] == 'medium':
                ax.plot(r['t'] / 60, r['v_true'], color=cols[r['config']], lw=1.4, label=r['config'])
                if r['config'] == 'Basic BMS':
                    ax.plot(r['t'] / 60, r['v_bms'], color=cols[r['config']], lw=0.8, ls=':', label='what basic BMS sees')
        ax.axhline(4.2, color='k', lw=0.6, ls='--')
        ax.axvline(T0 / 60, color='grey', lw=0.6)
        ax.set_title(CATALOG[a][0], fontsize=10)
        ax.set_ylim(3.5, 4.75)
        ax.set_ylabel('max cell V (true)')
    axes.flat[0].legend(fontsize=7, loc='lower right')
    ax = axes.flat[-1]
    ax.plot(base['t'] / 60, base['v_true'], color='k', lw=1.2)
    ax.axhline(4.2, color='k', lw=0.6, ls='--')
    ax.set_title('No attack (reference)', fontsize=10)
    for ax in axes[-1]:
        ax.set_xlabel('time (min)')
    fig.suptitle('True cell voltage during a full charge; attack starts at 15 min (grey line), safe limit 4.2 V',
                 fontsize=12)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, 'impact_all_attacks.png'), dpi=130)
