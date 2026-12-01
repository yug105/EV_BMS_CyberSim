# Demo script (about 6 minutes)

## Before the professors come

1. Connect the T7 drive.
2. Open Terminal and run:
   ```
   cd /Volumes/T7/EV_BMS_CyberSim
   .venv/bin/streamlit run app/dashboard.py
   ```
3. Open http://localhost:8501 and make the browser full screen.
4. Click each attack once so everything is ready.

## What happens on the screen

When you click an attack, the charging **plays live**: 80 minutes of charging in about 12 seconds. The same
attack runs on two BMSs at the same time.

- **Graph (left):**
  - **Red line:** the real battery voltage with an ordinary BMS.
  - **Blue dashed line:** what the ordinary BMS *thinks* the voltage is. When red and blue split apart, the attacker has fooled it.
  - **Green line:** the real battery voltage with our BMS. A sudden drop means our BMS caught the attack and stopped charging.
  - **Dotted line at 4.2 V:** the safe limit.
- **Right side:** the clock, then the live voltage, temperature, current and status of each BMS.
- **Bottom:** when the playback ends, one result line for each BMS.

To play the same attack again, press **Run again**.

## What to click and what to say

**1. No attack**
> "The BMS is the controller of the battery. Every 0.1 seconds it reads the voltage, current and temperature
> and tells the charger how much current to give. These readings travel over wires or radio, so a hacker can
> change them. Here is a normal charge: the voltage rises to 4.2 V, the current reduces, and the charge completes."

**2. Fake voltage readings**
> "Now the attacker lowers the readings by 0.1 V. The ordinary BMS thinks the battery is at 4.2 V (blue), but the
> real battery goes to 4.3 V (red). It is overcharged.
> Our BMS has a separate sensor across the whole pack. By Kirchhoff's law, the pack voltage must equal the sum of
> the three cells. The attacker changed the cells but not the pack sensor, so our BMS stops charging in 0.1
> seconds (green)."

**3. Frozen sensor**
> "The attacker keeps sending the same old reading. The ordinary BMS thinks the battery is not filling up and
> never stops: the voltage goes above 4.6 V and the temperature above 100 °C, which is a fire risk.
> A real sensor always has a little noise, so its reading is never exactly the same. Our BMS sees the reading
> has frozen and stops in under 1 second."

**4. Old data replayed**
> "The attacker records the readings and plays them back 2 minutes late. The ordinary BMS always sees an older,
> lower voltage, so it overshoots the limit. Our BMS compares every reading with its battery model, sees the jump,
> and stops."

**5. Radio jamming**
> "The radio link from the sensors is jammed, so no readings arrive. The ordinary BMS keeps using the last value
> and keeps charging into thermal runaway. Our BMS treats 1 second with no data as an attack and stops. When data
> is missing, the safe action is to stop."

**6. Hacked charger software**
> "A fake software update makes the charger give more current than asked, and the charger lies about it. The
> ordinary BMS keeps charging past 4.2 V until its voltage limit finally trips 38 minutes later. Our BMS measures
> the current itself, sees it does not match what it asked for, and stops in 0.1 seconds."

Tick **Add message security**.
> "With message security, the charger only accepts software signed by the manufacturer. The fake update has the
> wrong signature, so it is refused and the battery charges normally."

**7. Hidden attack** (untick message security first)
> "This is the hardest attack. The attacker knows the battery equations and changes all readings together, so
> they still look correct. Most of our checks are fooled. Only one catches it: the charger has its own voltage
> meter, which the attacker cannot reach. After 14 minutes the two meters disagree and our BMS stops, at 4.14 V,
> still below the limit."

Tick **Add message security**.
> "Now every message carries a secret code. The attacker does not know the key, so the changed messages are
> rejected in 0.2 seconds."

**Close**
> "So a BMS needs two layers: physics checks catch attacks that change the data, and message security stops the
> data being changed at all. We tested over 300 charging runs: every type of attack was detected, with one false
> alarm in about 53 hours of normal charging."

## If they ask

- **"Why simulation, not hardware?"** Overcharging a real cell above 4.6 V is dangerous, and simulation lets us
  test hundreds of charges under different conditions.
- **"Is this a video?"** No. Each attack is calculated by our program in 0.1-second steps, about 48,000 steps for
  80 minutes, and then played back fast so it fits on screen.
- **"Where do the numbers come from?"** The battery (11.1 V, 4.4 Ah), the 0.1 s data rate and the attack
  equations come from Kumar & Mikkili (IEEE, 2026). The cell resistances are typical values for this kind of cell.
  All of them are in `evbms/params.py`.
- **"How did you choose the check limits?"** We ran 150 normal charges with no attack. For each check, the limit
  is the value that only 1 in 1000 normal readings goes above, plus a 50 % margin. This method comes from
  Tadese et al. (2026).
- **"What is the Kalman filter?"** The BMS runs the same battery equations and predicts the next voltage. If the
  measured voltage is far from the prediction, the reading is suspicious.

More detail: `docs/HOW_IT_WORKS.md`.
