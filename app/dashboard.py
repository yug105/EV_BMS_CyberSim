"""Demo dashboard.  Run from the project folder:  .venv/bin/streamlit run app/dashboard.py

Each attack is simulated twice (ordinary BMS and our BMS), then played back on screen:
80 minutes of charging shown in about 12 seconds.
"""
import json
import os
import sys
import time

import numpy as np
import matplotlib.pyplot as plt
import streamlit as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from evbms import params as P                                     # noqa: E402
from evbms.sim import simulate, NO_DEFENCE, DETECTION, FULL        # noqa: E402

st.set_page_config(page_title='EV BMS Attack Demo', layout='wide')
plt.rcParams.update({'font.size': 12, 'axes.spines.top': False, 'axes.spines.right': False})
RED, GREEN, BLUE = '#b03a2e', '#1e7a46', '#1f5f99'

T0_MIN = 15            # attack starts at minute 15
TOTAL_MIN = 80         # length of the charge
FRAME_MIN = 1.0        # simulated minutes per screen update
FRAME_PAUSE = 0.03     # seconds between screen updates

ATTACKS = {
    'none': ('No attack', None,
             'Normal charging, nothing is changed.'),
    'fdi_bias': ('Fake voltage readings', "V' = V - 0.1 V",
                 'The attacker lowers every cell voltage reading by 0.1 V, so the BMS thinks the battery is less '
                 'full than it really is.'),
    'freeze': ('Frozen sensor', 'reading stays fixed',
               'The attacker keeps sending the same old reading, so the BMS thinks the voltage is not rising.'),
    'replay': ('Old data replayed', "reading(t) = reading(t - 2 min)",
               'The attacker records the readings and plays them back 2 minutes late, so the BMS always sees an '
               'older, lower voltage.'),
    'jamming': ('Radio jamming', 'no readings arrive',
                'The wireless link from the sensors is jammed. The ordinary BMS keeps using the last reading '
                'it received.'),
    'tamper': ('Hacked charger software', 'I = 1.5 × I_asked + 0.8 A',
               'A fake software update makes the charger give more current than the BMS asked for, and the '
               'charger lies about it.'),
    'stealth': ('Hidden attack', "z' = z + H·c",
                'An attacker who knows the battery equations changes all readings together, so they still look '
                'physically correct.'),
}
LEVEL = {'replay': 'medium'}

CHECK_TEXT = {
    'kirchhoff': 'pack voltage ≠ sum of the 3 cell voltages',
    'cell_model': 'cell voltage does not match the battery model',
    'charge_balance': 'change in charge does not match the current',
    'command_response': 'current does not match what the BMS asked for',
    'xd_voltage': "charger's own voltage meter disagrees with the BMS",
    'xd_current': "charger's own current meter disagrees with the BMS",
    'thermal': 'temperature does not match the heat produced',
    'stale': 'readings stopped changing',
    'noise': 'sensor noise is not normal',
    'auth': 'message security code is wrong',
    'freshness': 'message counter went backwards',
    'timestamp': 'message time does not match its counter',
    'link_timeout': 'no readings for 1 second',
}


@st.cache_data
def thresholds():
    with open(os.path.join(ROOT, 'results', 'thresholds.json')) as f:
        return json.load(f)


@st.cache_data(show_spinner='Simulating...')
def run(attack, setup):
    d = {'ordinary': NO_DEFENCE, 'ours': DETECTION, 'ours_secure': FULL}[setup]
    o = simulate(seed=42, attack=None if attack == 'none' else attack, level=LEVEL.get(attack, 'medium'),
                 t0=T0_MIN * 60.0, duration=TOTAL_MIN * 60.0, soc0=0.30, t_amb=25.0, i_cc_c=1.0, defences=d,
                 thresholds=thresholds(), respond=True)
    r = o['rec']
    s = slice(None, None, 10)                       # one point per simulated second is enough to draw
    return dict(t=r['t'][s] / 60, v=r['vmax_true'][s], v_bms=r['vmax_bms'][s], temp=r['tmax_true'][s],
                i=r['i'][s], first_alarm=o['first_alarm'], stopped_at=o['stopped_at'],
                stop_reason=o['stop_reason'], events=o['events'])


def status(o, k, attack):
    """Plain status of one BMS at sample k."""
    t = o['t'][k]
    if any('secure boot refused' in e for te, e in o['events'] if te / 60 <= t):
        if o['i'][k] < 0.25 and t > 30:
            return 'green', 'Charge complete (fake update refused)'
        return 'green', 'Charging (fake update refused)'
    if o['stopped_at'] is not None and t >= o['stopped_at'] / 60:
        if o['stop_reason'] and o['stop_reason'].startswith('alarm'):
            return 'green', 'Attack detected, charging stopped'
        if o['stop_reason'] and o['stop_reason'].startswith('range'):
            return 'red', 'Voltage limit tripped, too late'
        return 'green', 'Fake message rejected, charging stopped'
    if o['v'][k] > P.V_CELL_MAX + 0.01:
        return 'red', 'OVERCHARGING'
    if o['i'][k] < 0.25 and t > 30:
        if o['v'][:k + 1].max() > P.V_CELL_MAX + 0.01:
            return 'red', 'Charge complete, but the battery was overcharged'
        return 'green', 'Charge complete'
    if attack != 'none' and t >= T0_MIN:
        return 'blue', 'Charging (under attack)'
    return 'blue', 'Charging'


def final_text(o, attack, ours):
    v = o['v'].max()
    if any('secure boot refused' in e for _, e in o['events']):
        return True, f'The charger refused the fake software update (wrong digital signature). Highest voltage {v:.2f} V.'
    alarms = sorted(o['first_alarm'].items(), key=lambda x: x[1]) if ours else []
    if alarms and attack != 'none':
        law, t = alarms[0]
        delay = t - T0_MIN * 60
        when = f'{delay:.1f} seconds' if delay < 120 else f'{delay / 60:.0f} minutes'
        return True, f'Attack caught {when} after it started: {CHECK_TEXT[law]}. Highest voltage {v:.2f} V.'
    if alarms:
        return False, f'False alarm: {CHECK_TEXT[alarms[0][0]]}.'
    if o['stop_reason'] and o['stop_reason'].startswith('range') and v > P.V_CELL_MAX + 0.01:
        return False, f'Battery overcharged to {v:.2f} V before the voltage limit finally tripped.'
    if v > 4.6:
        return False, 'Battery overcharged above 4.6 V and 100 °C (fire risk). The BMS did not notice.'
    if v > P.V_CELL_MAX + 0.01:
        return False, f'Battery overcharged to {v:.2f} V (limit 4.20 V). The BMS did not notice.'
    return True, f'Charged normally. Highest voltage {v:.2f} V.'


# ---------------- controls ----------------
with st.sidebar:
    st.header('Attack')
    attack = st.radio('Attack', list(ATTACKS), format_func=lambda a: ATTACKS[a][0], label_visibility='collapsed')
    st.header('Our BMS')
    secure = st.checkbox('Add message security', value=False,
                         help='A secret code on every message and signed charger software.')
    st.button('Run again', type='primary', width='stretch')

name, formula, explanation = ATTACKS[attack]
ordinary = run(attack, 'ordinary')
ours = run(attack, 'ours_secure' if secure else 'ours')

# ---------------- page ----------------
st.markdown('## Cyber-Attack on an EV Battery While Charging')
st.write('A 3-cell lithium-ion battery (11.1 V, 4.4 Ah) charging for 80 minutes, played in about 12 seconds. '
         'The same attack runs on an **ordinary BMS** and on **our BMS** at the same time.'
         + (' The attack starts at minute 15.' if attack != 'none' else ''))
line = f'**{name}.** {explanation}'
if formula:
    line += f'  `{formula}`'
st.markdown(line)

graph_col, side_col = st.columns([2.3, 1])
with graph_col:
    plot = st.empty()
with side_col:
    clock = st.empty()
    st.markdown('**Ordinary BMS**  \n<small>checks only the voltage and temperature limits</small>',
                unsafe_allow_html=True)
    box_l = st.empty()
    st.markdown('**Our BMS**  \n<small>physics checks' + (' + message security' if secure else '') + '</small>',
                unsafe_allow_html=True)
    box_r = st.empty()

fig, ax = plt.subplots(figsize=(10, 5.2))
l_ord, = ax.plot([], [], color=RED, lw=2.4, label='Real voltage, ordinary BMS')
l_seen, = ax.plot([], [], color=BLUE, lw=1.6, ls='--', label='What the ordinary BMS thinks')
l_ours, = ax.plot([], [], color=GREEN, lw=2.4, label='Real voltage, our BMS')
ax.axhline(P.V_CELL_MAX, color='black', lw=1, ls=':')
ax.text(TOTAL_MIN - 1, P.V_CELL_MAX + 0.015, 'safe limit 4.20 V', ha='right', fontsize=11)
if attack != 'none':
    ax.axvline(T0_MIN, color='#999999', lw=1)
    ax.text(T0_MIN + 0.6, 3.53, 'attack starts', fontsize=11, color='#555555')
ax.set_ylim(3.5, 4.8 if ordinary['v'].max() > 4.45 else 4.45)
ax.set_xlim(0, TOTAL_MIN)
ax.set_xlabel('time (minutes)')
ax.set_ylabel('battery cell voltage (V)')
if attack == 'none':
    l_seen.set_label('_hidden')
ax.legend(loc='upper left', frameon=False, fontsize=11)
fig.tight_layout()


def show_box(box, o, k):
    colour, text = status(o, k, attack)
    v = o['v'][k]
    v_txt = 'above 4.6 V' if v > 4.6 else f'{v:.3f} V'
    T = o['temp'][k]
    T_txt = 'above 100 °C' if T > 100 else f'{T:.1f} °C'
    box.markdown(f"Voltage: **{v_txt}**  \nTemperature: **{T_txt}**  \nCurrent: **{o['i'][k]:.2f} A**  \n"
                 f":{colour}[**{text}**]")


n = len(ordinary['t'])
step = int(FRAME_MIN * 60)                         # samples are 1 s apart
for k in list(range(0, n, step)) + [n - 1]:
    under = attack != 'none' and ordinary['t'][k] >= T0_MIN
    clock.markdown(f'### Time: {ordinary["t"][k]:.0f} min' + ('  \n:red[attack running]' if under else '  \n&nbsp;'),
                   unsafe_allow_html=True)
    l_ord.set_data(ordinary['t'][:k + 1], ordinary['v'][:k + 1])
    if attack != 'none':
        l_seen.set_data(ordinary['t'][:k + 1], ordinary['v_bms'][:k + 1])
    l_ours.set_data(ours['t'][:k + 1], ours['v'][:k + 1])
    show_box(box_l, ordinary, k)
    show_box(box_r, ours, k)
    plot.pyplot(fig, clear_figure=False)
    time.sleep(FRAME_PAUSE)
plt.close(fig)

# ---------------- final result ----------------
st.subheader('Result')
c1, c2 = st.columns(2)
for col, o, is_ours, title in [(c1, ordinary, False, 'Ordinary BMS'), (c2, ours, True, 'Our BMS')]:
    ok, text = final_text(o, attack, is_ours)
    with col:
        if ok:
            st.success(f'**{title}:** {text}')
        else:
            st.error(f'**{title}:** {text}')

with st.expander('What does our BMS check?'):
    st.markdown(
        'Every 0.1 seconds our BMS checks that the readings obey physics. An attacker can change numbers, but '
        'not the laws of physics.\n\n'
        '1. Pack voltage = sum of the 3 cell voltages (Kirchhoff)\n'
        '2. Each cell voltage matches the battery model (Kalman filter)\n'
        '3. Change in charge = current × time\n'
        '4. The current the charger gives = the current the BMS asked for\n'
        "5. The charger's own meter agrees with the BMS\n"
        '6. Temperature matches the heat produced by the current\n'
        '7. Readings keep changing slightly, and arrive every 0.1 s\n\n'
        'The limit for each check comes from 150 normal charges with no attack. If a check fails 2 times in 3 '
        'readings, the BMS stops charging.')
