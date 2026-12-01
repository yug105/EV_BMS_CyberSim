# How the project works (read this before the demo)

## 1. The idea in one paragraph

When an EV charges, the Battery Management System (BMS) reads the cell voltages, the current and the
temperature, and tells the charger how much current to give. These readings and commands travel over wires or
radio. If an attacker changes them, the BMS makes wrong decisions. For example, it keeps charging a cell that is
already full, which overcharges it and can start a fire. We simulate this on a computer, show the damage, and
show how the BMS can catch the attack. **The key idea: a hacker can change numbers, but cannot change physics.**
If the readings break a law of physics, something is wrong.

## 2. The system that is simulated

```
            current
 CHARGER ------------> BATTERY PACK (3 cells)
    ^                        |
    |                        | sensors measure V, I, T
    | "give me X amp"        v
    +------------------- BMS <---- readings (every 0.1 s)
                              ^
                        ATTACKER sits here
                  (changes readings or commands)
```

- **Battery pack:** 3 lithium-ion cells in series, 11.1 V, 4.4 Ah. This is the battery used in the reference
  paper by Kumar & Mikkili.
- **Each cell** is modelled by its standard equivalent circuit:
  - terminal voltage `Vt = OCV(SoC) + V1 + R0 × I`
  - `OCV(SoC)`: open-circuit voltage, which rises as the cell fills (3.0 V empty, 4.2 V full)
  - `R0 = 25 mΩ`: instant voltage drop
  - `R1 = 15 mΩ`, `C1 = 2000 F`: slow voltage drop (time constant 30 s)
  - `SoC` goes up by `I × dt / capacity`
  - temperature rises with `I²R` heating and cools to the room
- **Charger:** constant current (CC) until a cell reaches 4.2 V, then constant voltage (CV), the normal
  lithium-ion charging method.
- **BMS:** reads the data every 0.1 s (10 Hz, as in the reference paper) and decides the current.

The program steps through time in 0.1 s steps for 80 minutes. That is 48,000 steps, and it takes about 1 second.

## 3. The attacks

| Attack | What the attacker does | Equation |
|---|---|---|
| Fake voltage readings | lowers every cell reading | V' = V + ΔV (ΔV negative) |
| Fake current reading | scales the current reading | I' = m × I |
| Frozen sensor | sends the same reading again and again | |
| Electrical noise | adds noise on the sensor wires | V' = V + random noise |
| Fake temperature | sensor reads lower than the truth | T' = T - 8 °C |
| Hacked charger software | a fake update makes the charger give more current than asked | I = g × I_asked + offset |
| Changed charging command | increases the current the BMS asks for | I_asked × 1.6 |
| Old data replayed | records readings and plays them back later | |
| Wrong timestamps | data is right but the time stamps are wrong | |
| Radio jamming | readings stop arriving | |
| Hidden attack | changes all readings together so they still obey the battery equations | z' = z + H·c |

The first two equations are exactly the ones in the Kumar & Mikkili paper. The fake values are kept inside the
same limits they used (pack 9.79 to 16 V, current 0.01 to 15 A) so that they look normal.

## 4. How the BMS catches the attacks: physics checks

Every 0.1 s the BMS asks simple questions. Each one is a law of physics:

| Check | Why it must be true | Catches |
|---|---|---|
| Pack voltage = sum of the 3 cell voltages | Kirchhoff's voltage law (there is a separate sensor across the whole pack) | fake voltage readings |
| Each cell voltage matches the battery model | the BMS runs the same cell equations (a Kalman filter) and predicts the voltage | fake readings, noise, replay |
| Change in charge = current × time | charge conservation | wrong current or timestamps |
| Real current = current the BMS asked for | the charger must obey the command | hacked charger, changed command |
| Charger's own meter = BMS reading | two independent meters must agree | the hidden attack |
| Temperature matches the heating | heat balance (I²R heating minus cooling) | fake temperature |
| Readings keep changing slightly | real sensors always have a little noise | frozen sensor |
| Readings arrive every 0.1 s, time stamps fit | timing | jamming, timestamp attack |

**How the limits were set:** we ran 150 normal charges with no attack, with different starting charge, current,
room temperature and slightly different cells. For each check we took the value that only 1 in 1000 normal
readings goes above, and added a 50 % margin. An alarm is raised only if a check fails 2 times in 3 readings,
so one noisy reading cannot cause an alarm. When the alarm is raised, the BMS stops charging: it ramps the
current to zero in 2 s and opens the contactor.

This method comes from Tadese et al. (2026), who used it on a power grid. We rebuilt it for a battery.

## 5. Message security (stops attacks before they happen)

- **Security code on every message (HMAC):** the sensor board and the BMS share a secret key. Each message gets
  a short code computed from the key, the message number, the time and the readings. The attacker does not have
  the key, so a changed or replayed message has the wrong code and is thrown away. It works like a wax seal on
  a letter.
- **Signed charger software (secure boot):** the charger only runs software signed by the manufacturer. A
  changed program has a wrong signature and is refused.
- **Frequency hopping:** the radio changes channel in a secret order, so a jammer that covers part of the band
  only blocks part of the messages.

These are the defences recommended by Murlidharan et al. (2025).

## 6. Results to quote

- **Ordinary BMS** (only checks 4.25 V and 50 °C): fake voltage readings overcharge the cell to **4.31 V**.
  A frozen sensor or jamming lets it go above **4.6 V and 100 °C (thermal runaway)**, because the BMS keeps
  using the last value it received.
- **With physics checks (full-charge test):** 10 of the 11 attacks are caught within about **1 second**, before any damage. The
  hidden attack is caught after about **13 minutes** by the charger-meter check, at 4.14 V, still below 4.2 V.
- **With message security added:** changed or replayed messages are rejected at once (0.1 to 0.2 s), and the
  hacked software update is refused.
- **False alarms:** none in 16 hours of separate normal charging; 1 in about 53 hours in total.
- **Over 264 test runs** (11 attacks × 3 strengths × 8 random charges): precision 99.9 %, recall 91.9 %.

The full tables are in `results/detection_summary.md` and `results/impact_summary.md`.

## 7. Demo script

See [DEMO_SCRIPT.md](DEMO_SCRIPT.md): what to click and what to say, step by step.

## 8. Questions the professors may ask

**Why simulation and not hardware?** The attacks cause overcharge and overheating, which is dangerous to do on a
real cell. Simulation also lets us run hundreds of charges with random conditions, which would take weeks on a bench.

**Where do the battery values come from?** The pack size, the 0.1 s data rate and the attack equations come from
Kumar & Mikkili. The papers do not give the cell resistances or the voltage curve, so we used typical values for
an 18650 NMC cell. All values are in `evbms/params.py` and can be changed.

**What is the Kalman filter doing?** It runs the same cell equations inside the BMS. It predicts the next
voltage from the current, compares it with the measured voltage, and corrects its estimate of the charge level.
If the measured voltage is very different from the prediction, the readings are suspicious.

**Why not use machine learning like the reference paper?** A trained model needs many examples of each attack,
and it cannot explain why it raised an alarm. Physics checks need only normal data, and every alarm names the
law that was broken. On our data they reach 99.9 % precision. The paper reports 98.4 % with XGBoost on its own
data. Those are different data sets, so we do not claim one beats the other.

**Can the hidden attack beat everything?** If the attacker also controls the charger's own meter, the physics
checks cannot see it. That is why message security is needed as well: without the key, the attacker cannot
change any message at all.

**What about false alarms?** In 16 hours of normal charging that were never used to set the limits there were
none. Across all runs (about 53 hours) there was one.

**Why is 4.2 V the limit?** Above about 4.2 V a lithium-ion cell starts to break down inside and heat up. A real
BMS trips at a slightly higher value (we use 4.25 V) to avoid tripping on noise.

## 9. Where each part comes from

| Part | Paper |
|---|---|
| Battery size, 10 Hz data, attack equations and limits, charger tampering | Kumar & Mikkili, IEEE TICPS 2026 |
| Temperature, EMI, jamming, timestamp attacks; message codes, secure boot, frequency hopping | Murlidharan et al., IEEE Access 2025 |
| Physics checks, how the limits are set, the hidden attack z' = z + H·c | Tadese et al., 2026 |

## 10. Honest limits

- Cell values are typical, not measured on a real cell.
- Simulated data is cleaner than real data from a car.
- The hidden attack is caught only because the charger's meter is assumed to be honest.
- The BMS needs about 5 minutes after start-up before the charge check is active.
