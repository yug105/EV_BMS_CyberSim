"""Checks that the building blocks do what the report claims.  Run:  .venv/bin/python -m pytest tests"""
import hashlib
import hmac
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from evbms.battery import ocv, soc_from_ocv                                   # noqa: E402
from evbms.security import (Manufacturer, build_firmware, patch_firmware, secure_boot, make_tag, check_tag)  # noqa: E402
from evbms.sim import simulate, DETECTION, FULL                               # noqa: E402


def test_hmac_sha256_rfc4231_case2():
    # RFC 4231, test case 2: Python's HMAC-SHA256 (used for the message tags) matches the standard
    tag = hmac.new(b'Jefe', b'what do ya want for nothing?', hashlib.sha256).hexdigest()
    assert tag == '5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843'


def test_tag_rejects_changed_and_replayed_frames():
    key, p = b'k' * 16, [4.1, 4.1, 4.1, 12.3, 4.4, 30.0, 30.0, 30.0]
    tag = make_tag(key, 1, 10, 1.0, p)
    assert check_tag(key, 1, 10, 1.0, p, tag)
    assert not check_tag(key, 1, 10, 1.0, [4.0] + p[1:], tag)    # changed data
    assert not check_tag(key, 1, 11, 1.1, p, tag)                # new counter / timestamp on old frame


def test_secure_boot_refuses_patched_image():
    m = Manufacturer()
    img = build_firmware()
    sig = m.sign(img)
    assert secure_boot(m.public_key, img, sig)
    assert not secure_boot(m.public_key, patch_firmware(img, 1.5, 0.8), sig)


def test_ocv_inverse():
    for s in [0.1, 0.35, 0.5, 0.77, 0.95]:
        assert abs(soc_from_ocv(ocv(s)) - s) < 1e-9


def _thr():
    with open(os.path.join(ROOT, 'results', 'thresholds.json')) as f:
        return json.load(f)


def test_attack_free_charge_has_no_alarm_and_stays_below_limit():
    o = simulate(seed=7, duration=3600, soc0=0.4, i_cc_c=1.0, defences=DETECTION, thresholds=_thr())
    assert not o['first_alarm']
    assert o['rec']['vmax_true'].max() < 4.21


def test_fdi_is_stopped_before_overcharge():
    o = simulate(seed=7, attack='fdi_bias', level='high', t0=600, duration=3600, soc0=0.4, i_cc_c=1.0,
                 defences=FULL, thresholds=_thr())
    assert o['stopped_at'] is not None and o['stopped_at'] - 600 < 1.0
    assert o['rec']['vmax_true'].max() < 4.2
