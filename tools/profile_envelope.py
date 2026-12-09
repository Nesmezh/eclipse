"""Eclipse 1.0.2 ProfileEnvelope, verified against original users.xml and .bak."""
import hashlib
import hmac
import zlib
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.padding import PKCS7

HEADER = bytes.fromhex("8ec15a0201")
EXPECTED = "83bbb4037f7f92d4f8db59390cd5bcb978492ab0bb4ca4df1f20c347444c2eb4"

def keys():
    # ProfileEnvelope.Master (ARM64 0x246b8a8) and EnsureKeys (0x246ab04).
    state = 0xbbfae2fada408901
    salt = 0xd46f83eb1614bc96
    mask = (1 << 64) - 1
    seed = bytearray()
    for i in range(64):
        state ^= (state << 13) & mask
        state ^= state >> 7
        state ^= (state << 17) & mask
        seed.append(((salt >> ((i * 8) & 56)) ^ (i * 157) ^ (state >> 24)) & 255)
    master = hashlib.sha256(seed).digest()
    return tuple(hmac.digest(master, bytes([i]), "sha256") for i in (1, 2, 3))

def seal(plain):
    encryption, mac, ivkey = keys()
    c = zlib.compressobj(6, zlib.DEFLATED, -15)
    data = c.compress(plain) + c.flush()
    iv = hmac.digest(ivkey, data, "sha256")[:16]
    pad = PKCS7(128).padder()
    padded = pad.update(data) + pad.finalize()
    aes = Cipher(algorithms.AES(encryption), modes.CBC(iv)).encryptor()
    body = HEADER + iv + aes.update(padded) + aes.finalize()
    return body + hmac.digest(mac, body, "sha256")

def unseal(blob):
    encryption, mac, ivkey = keys()
    assert blob[:5] == HEADER and len(blob) >= 69 and (len(blob)-53)%16 == 0
    assert hmac.compare_digest(blob[-32:], hmac.digest(mac, blob[:-32], "sha256"))
    iv = blob[5:21]
    aes = Cipher(algorithms.AES(encryption), modes.CBC(iv)).decryptor()
    data = aes.update(blob[21:-32]) + aes.finalize()
    pad = PKCS7(128).unpadder()
    data = pad.update(data) + pad.finalize()
    assert hmac.compare_digest(iv, hmac.digest(ivkey, data, "sha256")[:16])
    return zlib.decompress(data, -15)

def verify_seed(blob):
    assert hashlib.sha256(blob).hexdigest() == EXPECTED, "seed bytes differ from locally verified envelope"
    plain = unseal(blob)
    w = ET.fromstring(plain).find("./Warriors/Warrior")
    assert w is not None
    assert all(w.get(k) == v for k,v in {"Money":"999999999","Bonus":"999999999","Level":"52"}.items())
    assert seal(plain) == blob
    return plain

if __name__ == "__main__":
    plain = Path(sys.argv[1]).read_bytes()
    blob = seal(plain)
    assert verify_seed(blob) == plain
    Path(sys.argv[2]).write_bytes(blob)
    print("Verified original-format ProfileEnvelope:", len(blob), hashlib.sha256(blob).hexdigest())
