| Attack | Acts on | Detected | Median delay | Worst delay | Caught first by | Range check alone |
|---|---|---|---|---|---|---|
| False data injection, offset | bus | 100 % (24 runs) | 0.1 s | 0.2 s | Pack sensor = sum of cell voltages | 0 % |
| False data injection, scaling | bus | 100 % (24 runs) | 0.1 s | 0.2 s | Cell voltage matches Kalman prediction (chi-square) | 0 % |
| Sensor spoofing, frozen values | bus | 100 % (24 runs) | 0.8 s | 0.9 s | Readings keep changing (2 s window) | 0 % |
| Noise injection / EMI | sensor | 100 % (24 runs) | 0.1 s | 0.6 s | Cell voltage matches Kalman prediction (chi-square) | 38 % |
| Temperature sensor biasing | sensor | 100 % (24 runs) | 0.2 s | 0.2 s | Temperature matches heat balance | 0 % |
| Charger firmware tampering | charger | 88 % (24 runs) | 0.2 s | 0.4 s | Measured current follows the BMS request | 12 % |
| Man-in-the-middle on charging link | link | 100 % (24 runs) | 0.2 s | 0.3 s | Measured current follows the BMS request | 8 % |
| Replay of old messages | bus | 92 % (24 runs) | 0.1 s | 0.2 s | Cell voltage matches Kalman prediction (chi-square) | 12 % |
| Timestamp manipulation | bus | 100 % (24 runs) | 0.2 s | 0.2 s | Timestamp matches the counter | 0 % |
| Jamming of wireless sensor link | radio | 100 % (24 runs) | 1.0 s | 1.1 s | No 1 s gap in the data (10 frames) | 0 % |
| Stealthy model-consistent FDI | bus | 100 % (24 runs) | 885.3 s | 1424.2 s | Charger meter voltage = BMS pack voltage | 0 % |

Attack-free: 40 held-out sessions, 16.0 h of charging, 0 false alarms. Before the attack starts in the 264 attack sessions (36.9 h more): false alarms in 1 session(s) (seed 506).

Sample-level (Kumar & Mikkili metrics, attack samples = positive class):

| Detector | Accuracy | Precision | Recall | F1 |
|---|---|---|---|---|
| Physics residuals (this work) | 95.01 % | 99.93 % | 91.89 % | 95.74 % |
| Range check alone | 41.50 % | 100.00 % | 4.09 % | 7.85 % |
| XGBoost, Kumar & Mikkili (reported on their own data, 30 % test split) | 99.91 % | 98.41 % | 100 % | 99.20 % |

Stealth attack: 0 of 24 runs raised any check inside the BMS; 24 of 24 were caught by the charger-vs-BMS (cross-domain) check.
