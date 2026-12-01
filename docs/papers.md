# How each reference paper did its work

The PDFs and code are in `papers/`. Papers 1–3 were read in full. Papers 4–6 have only been read from their
abstracts so far (IEEE PDFs still to be downloaded through the MNIT login).

## 1. Kumar & Mikkili: "XGBoost-Based Real-Time Intrusion Detection With Blockchain Logging for Secure EV Charging"
IEEE Trans. Industrial Cyber-Physical Systems, vol. 4, pp. 259–268, 2026, DOI 10.1109/TICPS.2026.3682237.
An extended version, "Design and Implementation of XGBoost-Based Cyberattack Detection and Blockchain-Enabled
Charging Station", appeared in IET Digital Twins and Applications, 2026, DOI 10.1049/dgt2.70017.

- **Set-up:** one real 11.1 V, 4400 mAh Li-ion battery (2C) with LV 25-P / LA 25-P sensors, an ESP32 and a Raspberry Pi 4, sampled every 100 ms. Data goes over MQTT. The dataset has 3859 voltage/current samples.
- **Fleet simulation:** 3 EVs in MATLAB/Simulink with on-board chargers: 400 V DC link, 320 V / 32 Ah battery, 230 V grid, 10 kHz, 8.7 mH, 5.5 mH, 5600 µF, 4700 µF. The attack on the battery current controller starts at 0.3 s.
- **Attack model:** normal reading V = V_actual + η; attacked reading V + ΔV and I + ΔI, or I' = m·I. Noise: V + N(0, σ). Sensor spoofing freezes readings. Injected values stay within 9.79–16 V and 0.01–15 A so they look normal. Each sample is labelled 1 (attack) or 0.
- **Detection:** an XGBoost classifier on 2 inputs (V, I), with a 70/15/15 split (the IET version uses 70/30 and 50/50). XGBoost precision is 98.41 % and accuracy 99.83–99.91 %. Random Forest reaches 98.33 % precision and AdaBoost 96.88 %. Prediction takes 53.2 ms on the Raspberry Pi.
- **Logging:** every alarm (EV ID, V, I, SoC, timestamp) goes to Hyperledger Fabric. With SmartBFT, minimum latency is 3.2 ms and peak throughput 312 TPS. MongoDB is kept as a backup, and a response module alerts the operator and stops charging.
- **Used here:** battery size, 10 Hz rate, attack formulas and limits, the controller-tampering attack, stopping the charge on an alarm, and the precision / recall / F1 metrics.

## 2. Murlidharan, Ravulakole, Karnati, Malik: "Battery Management System: Threat Modeling, Vulnerability Analysis, and Cybersecurity Strategy"
IEEE Access, vol. 13, pp. 37198–37220, 2025, DOI 10.1109/ACCESS.2025.3543249.

- **Type:** a review and threat model, with no experiments. It sorts BMS faults into malfunction, hardware and application faults, and threats into communication, physical and software/data threats.
- **Attack vectors:**
  - malware through updates or physical ports, plus MITM on wireless links
  - EMI fault injection (direct power injection or radiated)
  - temperature sensing bias: an offset, or a scaling factor written into the calibration memory
  - an "adversarial" attack that changes current and voltage together to fool the thermal model
  - jamming of wireless BMS
  - IC counterfeiting and tampering (hardware trojans)
  - timestamp attacks, including replay, which make the BMS misjudge SoC
- **Defences recommended:**
  - digital signatures, secure boot and encrypted firmware updates
  - HMAC or digital signatures on timestamps, and authenticated time sync
  - FHSS/DSSS against jamming
  - shielding, filtering and redundant sensing against EMI
  - cross-checking temperature sensors with thermal models
  - IDS, PUFs and TPM/HSM
  - standards: ISO/SAE 21434, ISO 26262, IEC 62443
- **Used here:** the temperature, EMI, jamming, timestamp, replay and firmware attacks; HMAC with counter and timestamp, secure boot and frequency hopping; the thermal-model cross-check.

## 3. Tadese, Chamana, Mohammadpourfard, Adeyanju, Bayne: physics-informed detection of conventional and AI-assisted cyberattacks in power grids with DERs
Code and results: Zenodo record 24358247 (November 2026). The paper itself is not yet published.

- **Test system:** an IEEE 14-bus network with PV plants and two 10 MW / 20 MWh batteries, simulated at 1 s steps. There are ten attack families, among them naive FDI, **stealthy FDI z' = z + Hc**, blind FDI, replay, freeze/DoS, setpoint change, SoC falsification, DER trip and masked setpoint.
- **Detector (PI-OC):** six residual families:
  - R1 Kirchhoff per bus
  - R2 chi-square bad-data test
  - R3 cross-domain balance (network vs DER telemetry vs smart meters)
  - R4 SoC–energy consistency over 60 s
  - R5 command vs response (first-order lag, τ = 2 s)
  - R6 stale data (share of repeated samples in 10 s)

  Thresholds are the 99.9th percentile on benign runs only, and an alarm needs 2 of 3 samples. Each alarm reports the law, the bus and the size of the violation.
- **Key result:** stealthy a = Hc attacks pass the chi-square test (about 0.2 % detected) and a gradient-boosted classifier, but the cross-domain residuals catch all ten families with no false alarms at the chosen operating point.
- **Used here:** the whole detection method, rebuilt for a BMS, and the stealthy attack.

## 4. Kim, Ochoa, Faika, Mantooth, Di, Li: "An Overview of Cyber-Physical Security of Battery Management Systems and Adoption of Blockchain Technology"
IEEE JESTPE, vol. 10, no. 1, pp. 1270–1281, 2022, DOI 10.1109/JESTPE.2020.2968490. *Abstract only so far.*
It reviews BMS vulnerabilities, cyber-physical attacks and defence strategies, and proposes blockchain as a security baseline for BMS.

## 5. Ronanki & Karneddi: "Electric Vehicle Charging Infrastructure: Review, Cyber Security Considerations, Potential Impacts, Countermeasures, and Future Trends"
IEEE JESTPE, vol. 12, no. 1, pp. 242–256, 2024, DOI 10.1109/JESTPE.2023.3336997. *Abstract only so far.*
It reviews charger architectures, control methods, EVSE, charging protocols and communication channels from a
security point of view. Case studies show the impact of sabotage attacks on popular chargers and analyse
hardware- and software-based detection and countermeasures.

## 6. Yang et al.: "Bdes: Blockchain-Empowered Data and Energy Sharing in Internet of Electric Vehicles"
IEEE T-ITS, vol. 27, no. 9, pp. 11294–11310, 2026, DOI 10.1109/TITS.2026.3687226. *Abstract only so far.*
It describes decentralized identifiers, verifiable credentials and smart contracts for trading data and energy
between EVs, and claims resistance to credential theft, inference and MITM. It is entirely blockchain-based, so
it is not used in this project.
