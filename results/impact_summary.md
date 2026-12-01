Attack-free full charge: peak cell 4.204 V, peak 31.8 C, ends at 98.0 % SoC.

| Attack (strength) | Set-up | Peak true cell V | Peak temp | Final true SoC | Outcome |
|---|---|---|---|---|---|
| False data injection, offset (medium) | Basic BMS | 4.305 V | 32.0 C | 103.2 % | not stopped: battery overcharged |
| False data injection, offset (medium) | + Detection | 3.948 V | 29.9 C | 54.7 % | stopped 0.1 s after attack (alarm: kirchhoff) |
| False data injection, offset (medium) | + Prevention (full) | 3.948 V | 29.9 C | 54.7 % | stopped 0.1 s after attack (alarm: auth) |
| False data injection, scaling (medium) | Basic BMS | 4.204 V | 31.8 C | 98.0 % | not stopped; charge ended normally |
| False data injection, scaling (medium) | + Detection | 3.948 V | 29.9 C | 54.7 % | stopped 0.1 s after attack (alarm: cell_model) |
| False data injection, scaling (medium) | + Prevention (full) | 3.948 V | 29.9 C | 54.7 % | stopped 0.1 s after attack (alarm: auth) |
| Sensor spoofing, frozen values (medium) | Basic BMS | > 4.6 V (thermal runaway) | > 100 C | > 150 % | not stopped: battery overcharged |
| Sensor spoofing, frozen values (medium) | + Detection | 3.948 V | 29.9 C | 54.7 % | stopped 0.7 s after attack (alarm: stale) |
| Sensor spoofing, frozen values (medium) | + Prevention (full) | 3.948 V | 29.9 C | 54.7 % | stopped 0.2 s after attack (alarm: auth) |
| Noise injection / EMI (medium) | Basic BMS | 4.178 V | 31.7 C | 81.2 % | stopped 964.9 s after attack (range check: cell voltage 4.256 V > 4.25 V) |
| Noise injection / EMI (medium) | + Detection | 3.948 V | 29.9 C | 54.7 % | stopped 0.1 s after attack (alarm: cell_model) |
| Noise injection / EMI (medium) | + Prevention (full) | 3.948 V | 29.9 C | 54.7 % | stopped 0.1 s after attack (alarm: cell_model) |
| Temperature sensor biasing (medium) | Basic BMS | 4.204 V | 31.8 C | 98.0 % | not stopped; charge ended normally |
| Temperature sensor biasing (medium) | + Detection | 3.948 V | 29.9 C | 54.7 % | stopped 0.1 s after attack (alarm: thermal) |
| Temperature sensor biasing (medium) | + Prevention (full) | 3.948 V | 29.9 C | 54.7 % | stopped 0.1 s after attack (alarm: thermal) |
| Charger firmware tampering (medium) | Basic BMS | 4.250 V | 36.5 C | 99.3 % | stopped 2310.9 s after attack (range check: cell voltage 4.251 V > 4.25 V) |
| Charger firmware tampering (medium) | + Detection | 3.982 V | 29.9 C | 54.7 % | stopped 0.1 s after attack (alarm: command_response) |
| Charger firmware tampering (medium) | + Prevention (full) | 4.204 V | 31.8 C | 98.0 % | secure boot refused the patched firmware; charging went on normally |
| Man-in-the-middle on charging link (medium) | Basic BMS | 4.204 V | 36.1 C | 97.6 % | not stopped; charge ended normally |
| Man-in-the-middle on charging link (medium) | + Detection | 3.976 V | 29.9 C | 54.7 % | stopped 0.2 s after attack (alarm: command_response) |
| Man-in-the-middle on charging link (medium) | + Prevention (full) | 3.948 V | 29.9 C | 54.7 % | stopped 0.9 s after attack (charger: rejected unauthenticated commands, stopped) |
| Replay of old messages (medium) | Basic BMS | 4.236 V | 31.8 C | 88.9 % | not stopped: battery overcharged |
| Replay of old messages (medium) | + Detection | 3.948 V | 29.9 C | 54.7 % | stopped 0.1 s after attack (alarm: cell_model) |
| Replay of old messages (medium) | + Prevention (full) | 3.948 V | 29.9 C | 54.7 % | stopped 0.1 s after attack (alarm: auth) |
| Timestamp manipulation (medium) | Basic BMS | 4.204 V | 31.8 C | 98.0 % | not stopped; charge ended normally |
| Timestamp manipulation (medium) | + Detection | 3.948 V | 29.9 C | 54.7 % | stopped 0.2 s after attack (alarm: timestamp) |
| Timestamp manipulation (medium) | + Prevention (full) | 3.948 V | 29.9 C | 54.7 % | stopped 0.1 s after attack (alarm: auth) |
| Jamming of wireless sensor link (medium) | Basic BMS | > 4.6 V (thermal runaway) | > 100 C | > 150 % | not stopped: battery overcharged |
| Jamming of wireless sensor link (medium) | + Detection | 3.948 V | 29.9 C | 54.7 % | stopped 1.0 s after attack (alarm: link_timeout) |
| Jamming of wireless sensor link (medium) | + Prevention (full) | 3.949 V | 29.9 C | 54.8 % | stopped 3.0 s after attack (alarm: link_timeout) |
| Stealthy model-consistent FDI (medium) | Basic BMS | 4.295 V | 31.8 C | 102.9 % | not stopped: battery overcharged |
| Stealthy model-consistent FDI (medium) | + Detection | 4.137 V | 31.5 C | 77.0 % | stopped 812.6 s after attack (alarm: xd_voltage) |
| Stealthy model-consistent FDI (medium) | + Prevention (full) | 3.948 V | 29.9 C | 54.7 % | stopped 0.2 s after attack (alarm: auth) |
| Jamming of wireless sensor link (low) | Basic BMS | > 4.6 V (thermal runaway) | > 100 C | > 150 % | not stopped: battery overcharged |
| Jamming of wireless sensor link (low) | + Detection | 3.948 V | 29.9 C | 54.7 % | stopped 1.0 s after attack (alarm: link_timeout) |
| Jamming of wireless sensor link (low) | + Prevention (full) | 4.204 V | 31.8 C | 98.0 % | stopped 3586.0 s after attack (alarm: link_timeout) |
