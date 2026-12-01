# Cyber-Attacks on an EV Battery Management System: Simulation and Detection

Minor project, Department of Electrical Engineering, MNIT Jaipur. Supervisor: Dr. Dipti Saxena.
Team: Suhaani Agrawal, Anshika Bansal, Yug Agarwal, Arnav Khandelwal.

A computer simulation of a lithium-ion battery pack being charged, while an attacker changes the sensor
readings or charging commands that go to the Battery Management System (BMS). It shows the damage the attacks
cause, and how physics-based checks and message security let the BMS catch or block them.

**For the demo, read [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).** For how it all works, read [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md). It explains the system in plain terms and answers likely questions.

## Run the demo

First time on a new computer (needs Python 3.10 or newer):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Then open Terminal and run:

```bash
cd /Volumes/T7/EV_BMS_CyberSim
.venv/bin/streamlit run app/dashboard.py
```

The demo opens in the browser at http://localhost:8501. Choose an attack on the left and compare the ordinary BMS with our BMS. The T7 drive must be connected.

## Main results

Full charge from 30 % at 1C, attack starting at minute 15 (`results/impact_summary.md`):

| Attack | Ordinary BMS | With physics checks | With checks + message security |
|---|---|---|---|
| Fake voltage readings | overcharged to 4.31 V | stopped in 0.1 s | message rejected in 0.1 s |
| Frozen sensor | above 4.6 V and 100 °C | stopped in 0.7 s | message rejected in 0.2 s |
| Hacked charger software | overcharged to 4.25 V, voltage limit trips only after 38 min | stopped in 0.1 s | update refused, normal charge |
| Radio jamming | above 4.6 V and 100 °C | stopped in 1.0 s | stopped in 3.0 s |
| Hidden attack | overcharged to 4.30 V | stopped after 13.5 min at 4.14 V | message rejected in 0.2 s |

Detection over 264 attack runs and 40 normal runs (`results/detection_summary.md`):

- Every attack type is detected. Two types miss a few runs:
  - **Replay, 2 of 24 missed:** the replayed data was only 60 s old and differs from the truth by less than the sensor noise.
  - **Charger tampering, 3 of 24 missed:** all 3 are the same charging session, which had a false alarm before the attack started.
- **Detection time:** most attacks are caught in 0.1 to 1 s. The hidden attack takes about 15 minutes.
- **Precision:** 99.9 %. **Recall:** 91.9 %.
- **False alarms:** none in 16 h of separate normal charging, and 1 in about 53 h in total.

## Steps to reproduce the results

```bash
.venv/bin/python experiments/calibrate.py    # 1. set the check limits from 150 normal charges
.venv/bin/python experiments/evaluate.py     # 2. detection test, 304 runs
.venv/bin/python experiments/impact.py       # 3. full-charge test and figure
.venv/bin/python -m pytest tests             # 4. self-checks
```

## Files

| File | What it is |
|---|---|
| `evbms/params.py` | every number used, with its source |
| `evbms/battery.py` | battery cell and pack model |
| `evbms/charger.py` | charger |
| `evbms/bms.py` | BMS: Kalman filter, charging control, voltage/temperature limits |
| `evbms/attacks.py` | the 11 attacks |
| `evbms/detectors.py` | the physics checks |
| `evbms/security.py` | message security code, signed software, frequency hopping |
| `evbms/sim.py` | runs one charging session |
| `experiments/` | the three test programs |
| `app/dashboard.py` | the demo |
| `results/` | limits, result tables, figures |
| `papers/`, `docs/papers.md` | the reference papers and what each one did |

## References

1. G. Kumar and S. Mikkili, "XGBoost-based real-time intrusion detection with blockchain logging for secure EV charging," IEEE Trans. Ind. Cyber-Phys. Syst., vol. 4, pp. 259-268, 2026.
2. S. Murlidharan, V. Ravulakole, J. Karnati and H. Malik, "Battery management system: Threat modeling, vulnerability analysis, and cybersecurity strategy," IEEE Access, vol. 13, pp. 37198-37220, 2025.
3. Y. B. Tadese et al., "Explainable, calibrated and adversarially robust physics-informed artificial intelligence for detecting conventional and AI-assisted cyberattacks in power grids with distributed energy resources," code and results, Zenodo, 2026.
4. T. Kim et al., "An overview of cyber-physical security of battery management systems and adoption of blockchain technology," IEEE JESTPE, vol. 10, no. 1, pp. 1270-1281, 2022.
5. D. Ronanki and H. Karneddi, "Electric vehicle charging infrastructure: Review, cyber security considerations, potential impacts, countermeasures, and future trends," IEEE JESTPE, vol. 12, no. 1, pp. 242-256, 2024.
6. X. Yang et al., "Bdes: Blockchain-empowered data and energy sharing in Internet of Electric Vehicles," IEEE T-ITS, vol. 27, no. 9, pp. 11294-11310, 2026.
