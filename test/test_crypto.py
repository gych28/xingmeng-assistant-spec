"""AES-256-GCM 加解密测试。"""

import base64

import pytest

from app.core.config import settings
from app.utils.crypto import CryptoError, decrypt_text, encrypt_text


def test_roundtrip() -> None:
    plaintext = "天秤座 · 事业/情感"
    blob = encrypt_text(plaintext)

    assert blob[0] == settings.encryption_key_version
    assert len(blob) > 1 + 12 + 16
    assert plaintext.encode("utf-8") not in blob
    assert decrypt_text(blob) == plaintext


def test_tampered_ciphertext_fails() -> None:
    blob = bytearray(encrypt_text("原始内容"))
    blob[-1] ^= 0xFF

    with pytest.raises(CryptoError):
        decrypt_text(bytes(blob))


def test_short_ciphertext_fails() -> None:
    with pytest.raises(CryptoError):
        decrypt_text(b"\x01\x02")


def test_key_version_mismatch_fails(monkeypatch) -> None:
    blob = encrypt_text("内容")
    monkeypatch.setattr(settings, "encryption_key_version", 2)

    with pytest.raises(CryptoError):
        decrypt_text(blob)


def test_invalid_key_fails(monkeypatch) -> None:
    monkeypatch.setattr(settings, "encryption_key", base64.b64encode(b"short").decode())

    with pytest.raises(CryptoError):
        encrypt_text("内容")
