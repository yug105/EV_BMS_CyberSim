"""Every number the simulator uses, with where it comes from.

[K]  Kumar & Mikkili, IEEE TICPS 2026 / IET DTA 2026 (test battery, sampling, attack formulas and limits)
[M]  Murlidharan et al., IEEE Access 2025 (attack vectors and recommended defences)
[T]  Tadese et al., 2026 (physics-residual detection, one-class thresholds, stealthy a = Hc attack)
[A]  Assumed typical value. The papers do not give it, so a normal value for an 18650-type NMC cell is used.
"""

# ---------------- timing ----------------
DT = 0.1                 # s. BMS data every 100 ms (10 Hz) [K]
CLOCK_JITTER = 0.001     # s. +-1 ms timestamp jitter of the sensor front end [A]

# ---------------- battery pack ----------------
N_CELLS = 3              # 11.1 V nominal = 3 cells in series (3 x 3.7 V) [K]
Q_AH = 4.4               # Ah, pack capacity 4400 mAh [K]
C_RATE_MAX = 2.0         # battery rated at 2C [K]
V_CELL_MAX = 4.20        # V, end-of-charge voltage per cell [A]
V_CELL_MIN = 3.00        # V [A]

# Thevenin equivalent circuit per cell: Vt = OCV(SoC) + V1 + R0*I [A]
R0 = 0.025               # ohm (one 4.4 Ah cell = two 2.2 Ah 18650 cells in parallel)
R1 = 0.015               # ohm
C1 = 2000.0              # F  -> tau = R1*C1 = 30 s

# OCV-SoC curve of an NMC cell [A]
OCV_SOC = [0.00, 0.05, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 1.00]
OCV_V = [3.00, 3.30, 3.45, 3.56, 3.62, 3.67, 3.72, 3.80, 3.88, 3.97, 4.07, 4.20]
OCV_OVERCHARGE_SLOPE = 2.0   # V per unit SoC above 100 % (steep rise when overcharged) [A]

# Lumped thermal model per cell: m*cp*dT/dt = I^2*R0 + V1^2/R1 + Q_side - hA*(T - Tamb) [A]
M_CP = 90.0              # J/K (two 45 g cells)
H_A = 0.12               # W/K  -> thermal time constant 750 s
K_SIDE = 3.0             # W/(A*V) side-reaction heat when OCV > 4.2 V (overcharge)

# Spread between cells and between runs (manufacturing and ageing differences) [A]
SPREAD = dict(Q=0.03, R0=0.10, R1=0.10, hA=0.10)

# ---------------- charger ----------------
I_CC_RANGE = (0.5, 1.0)  # charge current in C (CC phase), drawn per run [A]
TAU_CHARGER = 1.0        # s, charger output current follows its reference with a first-order lag [A]
R_CABLE = 0.02           # ohm between charger meter and pack terminals [A]
I_CUTOFF_C = 0.05        # end of charge when current falls below C/20 in CV [A]
CV_KI = 2.0              # A/(V*s), integral gain of the BMS constant-voltage loop [A]

# ---------------- sensors (noise sigma and ADC step) [A] ----------------
SIG_VCELL, ADC_VCELL = 0.002, 0.001      # V
SIG_VPACK, ADC_VPACK = 0.010, 0.001      # V (separate pack-voltage sensor)
SIG_I, ADC_I = 0.020, 0.001              # A
SIG_T, ADC_T = 0.10, 0.1                 # deg C
SIG_CHG_V, SIG_CHG_I = 0.010, 0.020      # charger's own output meter
PACKET_LOSS = 0.001                      # benign frame loss probability [A]

# ---------------- basic BMS protection (always on, the "range check") ----------------
V_TRIP = 4.25            # V per cell
T_TRIP = 50.0            # deg C
T_DERATE = 45.0          # deg C, current reduced linearly from here to T_TRIP

# ---------------- attack limits ----------------
ATTACK_PACK_V = (9.79, 16.0)   # injected pack voltage stays inside these limits [K, eq. 3]
ATTACK_I = (0.01, 15.0)        # injected current stays inside these limits [K, eq. 3]

# ---------------- detection [T] ----------------
CAL_PERCENTILE = 99.9    # threshold = this percentile of the residual over attack-free runs [T]
THRESH_MARGIN = 1.5      # safety factor on top of the percentile (chosen so held-out attack-free runs give no alarm)
PERSIST_K, PERSIST_W = 2, 3   # alarm when 2 of the last 3 samples exceed the threshold [T]
WARMUP = 60.0            # s, residuals are ignored for the first 60 s after start-up [T]
WIN_CHARGE = 60.0        # s, window of the SoC-vs-charge check [T: 60 s SOC-energy window]
SETTLE_CHARGE = 300.0    # s, the SoC-vs-charge check starts once the Kalman filter has settled after start-up
WIN_STALE = 2.0          # s, window of the stale-data check (20 samples) [T: R6]
TS_TOL = 0.005           # s, allowed timestamp error per message
LINK_TIMEOUT = 10        # consecutive missing frames (1 s) that mean the link is jammed

# ---------------- prevention [M] ----------------
HMAC_TAG_BYTES = 8       # truncated 64-bit HMAC-SHA256 tag, like AUTOSAR SecOC
FHSS_CHANNELS = 16       # frequency-hopping channels of the wireless sensor link
