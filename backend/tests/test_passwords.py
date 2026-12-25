import base64
import hashlib

import pytest

from pps_access_manager.security import hash_password, verify_password


def test_hash_is_salted_pbkdf2_sha512():
    hashed = hash_password("S3cret-pass")
    scheme, iterations, salt, digest = hashed.split("$")
    assert (scheme, iterations) == ("pbkdf2_sha512", "220000")
    expected = hashlib.pbkdf2_hmac("sha512", b"S3cret-pass", base64.b64decode(salt), 220_000)
    assert base64.b64decode(digest) == expected
    assert hash_password("S3cret-pass") != hashed  # a new salt every time


def test_verify_password():
    hashed = hash_password("Pässwörd-1")
    assert verify_password("Pässwörd-1", hashed)
    assert not verify_password("Pässwörd-2", hashed)


@pytest.mark.parametrize("hashed", ["", "x", "$argon2id$v=19$m=1,t=1,p=1$c2FsdA$aGFzaA", "a$b$c$d"])
def test_unknown_hash_formats_are_rejected(hashed):
    assert not verify_password("anything", hashed)
