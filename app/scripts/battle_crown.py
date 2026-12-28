"""The one golden fighter of /battle belongs to the person who made ClaudeDive. Their computer signs each match with a key that only it has;
every other ClaudeDive checks the signature with the public number below. It changes how the fighter looks, never how strong it is."""
from __future__ import annotations

import hashlib

N = int("""
96acafb43e5d1166030634859ba05ae91e60ad91c493be8df003b501e13d6e6007e610d489f71690bd7b21992a52e8b52d24c3523b0eba5a2910a590b77d86b5
2c882bbd5731060a5f1e56452c0c00aff3366fb108eecf4922a2ec0ceeb48006318ec602917aa4efeeeb9217f548fa6fbd0acf270981a1d0022c233964490a05
1b78d869703631465e66847f195a98552a50d968ebd7b8455f1232702b5162d3e535541dbf25f9bd17054328a546a81b6bc6b20bda9137bd9ad0dcf259bd1bd2
be7cbd050b417e36ab4787dfd2380ca833035ab7c3b34f09c3b45c5817e099d4f80f9d22a7b67b0ef885b1bbe3aedfcc253e572aa1f18f98e281a30f56b6855d
""".replace("\n", ""), 16)  # the public part
E, SIZE, NAME = 65537, 256, "ClaudeDive battle creator"
_KIND = bytes.fromhex("3031300d060960864801650304020105000420")  # SHA-256, as PKCS #1 writes it


def _block(data: bytes) -> bytes:
    tail = _KIND + hashlib.sha256(b"ClaudeDive battle crown\0" + data).digest()
    return b"\0\1" + b"\xff" * (SIZE - len(tail) - 3) + b"\0" + tail


def good(sign: bytes, data: bytes) -> bool:
    n = int.from_bytes(sign, "big")
    return bool(N) and len(sign) == SIZE and n < N and pow(n, E, N).to_bytes(SIZE, "big") == _block(data)


def signer():
    """The way to sign on the computer of the creator, None everywhere else. The key stays in the Credential Manager of Windows."""
    if not N:
        return None
    try:
        import win32cred
        d = int(win32cred.CredRead(NAME, win32cred.CRED_TYPE_GENERIC)["CredentialBlob"].decode("utf-16-le"), 16)
    except Exception:  # noqa: BLE001 - no Windows, no key, not a number: an ordinary player
        return None

    def sign(data: bytes) -> bytes:
        return pow(int.from_bytes(_block(data), "big"), d, N).to_bytes(SIZE, "big")
    return sign if good(sign(b"try"), b"try") else None
