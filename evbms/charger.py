"""Charger (EVSE / on-board charger). It follows the BMS current request and has its own output meter.

The control constants (gain, offset) come from its firmware image. Normal firmware: gain 1, offset 0.
"""
import math

from . import params as P
from .security import build_firmware, read_constants, secure_boot


class Charger:
    def __init__(self, maker, secure_boot_on):
        self.maker = maker
        self.secure_boot_on = secure_boot_on
        self.image = build_firmware()
        self.signature = maker.sign(self.image)
        self.gain, self.offset = read_constants(self.image)
        self.honest_meter = True
        self.running = True
        self.i_out = 0.0
        self.events = []

    def ota_update(self, image, signature, t):
        """New firmware arrives over the air; the charger reboots into it."""
        if self.secure_boot_on and not secure_boot(self.maker.public_key, image, signature):
            self.events.append((t, 'secure boot refused the update: signature does not match the image'))
            return False                       # keeps running the old, signed firmware
        self.image, self.signature = image, signature
        self.gain, self.offset = read_constants(image)
        if (self.gain, self.offset) != (1.0, 0.0):
            self.honest_meter = False          # tampered firmware also reports the commanded current
        self.events.append((t, f'running new firmware (gain {self.gain}, offset {self.offset} A)'))
        return True

    def step(self, i_cmd, contactor_closed, dt):
        target = self.gain * i_cmd + self.offset if self.running else 0.0
        target = min(max(target, 0.0), P.ATTACK_I[1])
        if not contactor_closed:
            target = 0.0
        a = 1.0 - math.exp(-dt / P.TAU_CHARGER)
        self.i_out += a * (target - self.i_out)
        if not contactor_closed:
            self.i_out = 0.0
        return self.i_out

    def meter(self, v_pack_true, i_cmd, rng):
        """What the charger reports to the BMS over the charging link."""
        v = v_pack_true + self.i_out * P.R_CABLE + rng.normal(0, P.SIG_CHG_V)
        i_shown = self.i_out if self.honest_meter else min(max(i_cmd, 0.0), P.ATTACK_I[1])
        return v, i_shown + rng.normal(0, P.SIG_CHG_I)
