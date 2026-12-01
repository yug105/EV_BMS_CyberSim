"""Prevention layer recommended by Murlidharan et al. (2025):
  - message authentication (HMAC) over counter + timestamp + data, so changed or replayed frames are rejected
  - secure boot: the charger only runs firmware whose digital signature is valid
  - frequency hopping (FHSS) on the wireless sensor link, against jamming
"""
import hashlib
import hmac
import struct

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from . import params as P


# ---------------- message authentication (SecOC-style) ----------------
def frame_bytes(msg_id, ctr, ts, payload):
    return struct.pack(f'<HId{len(payload)}d', msg_id, ctr, ts, *payload)


def make_tag(key, msg_id, ctr, ts, payload):
    full = hmac.new(key, frame_bytes(msg_id, ctr, ts, payload), hashlib.sha256).digest()
    return full[:P.HMAC_TAG_BYTES]


def check_tag(key, msg_id, ctr, ts, payload, tag):
    if tag is None:
        return False
    return hmac.compare_digest(make_tag(key, msg_id, ctr, ts, payload), tag)


# ---------------- firmware signing and secure boot ----------------
FW_MAGIC = b'EVCHGFW1'


def build_firmware(gain=1.0, offset=0.0, size=4096):
    """A charger firmware image. The current-loop constants sit right after the header."""
    body = bytes((i * 37 + 11) % 256 for i in range(size))      # stands in for the compiled code
    return FW_MAGIC + struct.pack('<dd', gain, offset) + body


def read_constants(image):
    gain, offset = struct.unpack('<dd', image[len(FW_MAGIC):len(FW_MAGIC) + 16])
    return gain, offset


def patch_firmware(image, gain, offset):
    """What the attacker does: overwrite the 16 bytes that hold the current-loop constants."""
    n = len(FW_MAGIC)
    return image[:n] + struct.pack('<dd', gain, offset) + image[n + 16:]


class Manufacturer:
    """Holds the signing key. The charger only stores the public key (in ROM)."""

    def __init__(self, seed=b'evbms-demo-signing-key-000000000'):
        self._key = Ed25519PrivateKey.from_private_bytes(hashlib.sha256(seed).digest())
        self.public_key = self._key.public_key()

    def sign(self, image):
        return self._key.sign(image)


def secure_boot(public_key, image, signature):
    """True if the image's signature is valid. Any changed byte makes it invalid."""
    try:
        public_key.verify(signature, image)
        return True
    except InvalidSignature:
        return False


# ---------------- frequency hopping ----------------
def hop_channel(seed, ctr):
    """Channel used for frame number ctr. Sender and receiver share the seed; the jammer does not."""
    h = hashlib.sha256(seed + ctr.to_bytes(4, 'little')).digest()
    return h[0] % P.FHSS_CHANNELS
