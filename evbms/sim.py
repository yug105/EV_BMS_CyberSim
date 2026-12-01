"""Closed-loop simulation of one charging session: charger -> pack -> sensors -> bus -> BMS -> charger.

Defences (each can be switched on or off):
  detection    physics-residual monitor + response (stop charging on a confirmed alarm)
  hmac         message authentication on the sensor bus and on the charging link
  secure_boot  charger only accepts signed firmware
  fhss         frequency hopping on the wireless sensor link
The basic BMS range check (cell voltage, temperature, current limits) is always on, as in a real BMS.
"""
import math

import numpy as np

from . import params as P
from .attacks import Attack
from .battery import Pack
from .bms import BMS
from .charger import Charger
from .detectors import Monitor, ALL
from .security import Manufacturer, make_tag, check_tag, hop_channel, patch_firmware

NO_DEFENCE = dict(detection=False, hmac=False, secure_boot=False, fhss=False)
DETECTION = dict(detection=True, hmac=False, secure_boot=False, fhss=False)
FULL = dict(detection=True, hmac=True, secure_boot=True, fhss=True)

_MAKER = Manufacturer()
_KEY = b'demo-secoc-key16'
_HOP_SEED = b'hop-seed'


def quant(x, step):
    return round(x / step) * step


def simulate(seed=0, attack=None, level='medium', t0=300.0, duration=900.0, soc0=None, t_amb=None,
             i_cc_c=None, defences=None, thresholds=None, respond=True, log=False):
    """Run one session. Returns a dict of time series and events.

    respond=False keeps the monitor running but never stops charging (used to measure detection only).
    """
    rng = np.random.default_rng(seed)
    d = dict(NO_DEFENCE, **(defences or {}))
    soc0 = rng.uniform(0.2, 0.85) if soc0 is None else soc0
    t_amb = rng.uniform(20.0, 35.0) if t_amb is None else t_amb
    i_cc = (rng.uniform(*P.I_CC_RANGE) if i_cc_c is None else i_cc_c) * P.Q_AH
    att = Attack(attack, level, t0, np.random.default_rng(seed + 7919), thresholds) if attack else None

    pack = Pack(rng, soc0, t_amb)
    charger = Charger(_MAKER, d['secure_boot'])
    n = P.N_CELLS
    steps = int(round(duration / P.DT))

    def measure():
        return dict(
            v_cells=[c.vt + rng.normal(0, P.SIG_VCELL) for c in pack.cells],
            v_pack=pack.v_pack + rng.normal(0, P.SIG_VPACK),
            i=charger.i_out + rng.normal(0, P.SIG_I),
            temps=[c.temp + rng.normal(0, P.SIG_T) for c in pack.cells])

    def payload_of(m):
        return ([quant(v, P.ADC_VCELL) for v in m['v_cells']] + [quant(m['v_pack'], P.ADC_VPACK),
                quant(m['i'], P.ADC_I)] + [quant(T, P.ADC_T) for T in m['temps']])

    bms = BMS(i_cc, payload_of(measure()), t_amb)
    mon = Monitor(thresholds, enabled=True)

    rec = {k: np.zeros(steps) for k in ['t', 'i', 'vmax_true', 'vmax_bms', 'soc_true', 'soc_bms', 'tmax_true',
                                         'tmax_bms', 'i_req', 'i_bms', 'contactor']}
    res = {k: np.zeros(steps) for k in ALL}
    events = []
    cmd_at_charger = 0.0
    i_req_prev = 0.0
    rejects_at_charger = 0
    tamper_done = False
    stopped_at = None
    range_at = None

    for k in range(steps):
        t = k * P.DT
        # malicious over-the-air firmware update
        if att and att.firmware_patch() and t >= t0 and not tamper_done:
            tamper_done = True
            g, o = att.firmware_patch()
            bad = patch_firmware(charger.image, g, o)
            charger.ota_update(bad, charger.signature, t)       # attacker cannot re-sign the patched image
            events.extend((tt, 'charger: ' + e) for tt, e in charger.events[-1:])

        # physics
        i_act = charger.step(cmd_at_charger, bms.contactor, P.DT)
        pack.step(i_act, P.DT, t_amb)

        # sensors (attacks before signing act here)
        m = measure()
        if att:
            att.pre_sign(m, t)
        frame = dict(ctr=k, ts=t + rng.uniform(-P.CLOCK_JITTER, P.CLOCK_JITTER), payload=payload_of(m), tag=None)
        if d['hmac']:
            frame['tag'] = make_tag(_KEY, 1, frame['ctr'], frame['ts'], frame['payload'])
        if att:
            frame = att.in_transit(frame, t, [c.soc for c in pack.cells])

        # radio channel
        lost = rng.random() < P.PACKET_LOSS
        share = att.jam_share(t) if att else 0.0
        if share > 0:
            if d['fhss']:
                ch = hop_channel(_HOP_SEED, frame['ctr'])
                lost = lost or ch < round(share * P.FHSS_CHANNELS)
            else:
                lost = True                     # fixed channel: the jammer simply sits on it
        if lost:
            status = 'missing'
        elif d['hmac'] and not check_tag(_KEY, 1, frame['ctr'], frame['ts'], frame['payload'], frame['tag']):
            status = 'auth_fail'                # rejected, treated like a missing frame
        else:
            status = 'ok'

        dt_used = P.DT
        if status == 'ok':
            if mon.last_ts is not None and frame['ctr'] > mon.last_ctr:
                dt_used = (frame['ts'] - mon.last_ts) / (frame['ctr'] - mon.last_ctr)   # BMS integrates over timestamps
            bms.meas = list(frame['payload'])

        chg_v, chg_i = charger.meter(pack.v_pack, cmd_at_charger, rng)
        bms.estimate(max(dt_used, 0.0))
        r = mon.residuals(t, max(dt_used, 0.0), bms, status, frame['ctr'], frame['ts'], chg_v, chg_i, i_req_prev)
        if d['detection']:
            new = mon.check(t, r)
            if new:
                events.append((t, 'ALARM: ' + ', '.join(new)))
                if respond and stopped_at is None:
                    bms.shutdown(t, 'alarm: ' + new[0])
                    stopped_at = t
        for kk in ALL:
            res[kk][k] = r[kk]

        trip = bms.range_trip()
        if trip and range_at is None:
            range_at = t
            events.append((t, 'range check: ' + trip))
            if respond and stopped_at is None:
                bms.shutdown(t, 'range check: ' + trip)
                stopped_at = t

        # control
        i_req = bms.request(t, P.DT)
        sent = att.request(i_req, t) if att else i_req
        if d['hmac'] and sent != i_req:
            rejects_at_charger += 1            # charger rejects the changed command (bad tag)
            if rejects_at_charger >= P.LINK_TIMEOUT and charger.running:
                charger.running = False
                events.append((t, 'charger: rejected unauthenticated commands, stopped'))
                if stopped_at is None:
                    stopped_at = t
        else:
            rejects_at_charger = 0
            cmd_at_charger = sent
        i_req_prev = i_req

        rec['t'][k] = t
        rec['i'][k] = i_act
        rec['vmax_true'][k] = max(c.vt for c in pack.cells)
        rec['vmax_bms'][k] = max(bms.meas[:n])
        rec['soc_true'][k] = sum(c.soc for c in pack.cells) / n
        rec['soc_bms'][k] = bms.soc
        rec['tmax_true'][k] = max(c.temp for c in pack.cells)
        rec['tmax_bms'][k] = max(bms.meas[n + 2:n + 2 + n])
        rec['i_req'][k] = i_req
        rec['i_bms'][k] = bms.meas[n + 1]
        rec['contactor'][k] = 1.0 if bms.contactor else 0.0

    return dict(rec=rec, res=res, events=events, first_alarm=dict(mon.first), stopped_at=stopped_at,
                range_at=range_at, t0=t0 if att else None, attack=attack, level=level, seed=seed,
                soc0=soc0, t_amb=t_amb, i_cc=i_cc, defences=d, stop_reason=bms.stop_reason)
