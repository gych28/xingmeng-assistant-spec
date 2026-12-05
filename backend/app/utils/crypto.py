"""敏感字段加密：AES-256-GCM。

密文布局（与 开发文档/数据库设计.md 2.6 一致）：
    [ 1B 密钥版本 ][ 12B nonce ][ N B ciphertext ][ 16B tag ]
"""

import base64
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import settings

NONCE_SIZE = 12
TAG_SIZE = 16
HEADER_SIZE = 1 + NONCE_SIZE


class CryptoError(Exception):
    """密钥缺失、密文损坏或版本不匹配。"""


def _load_key() -> bytes:
    if not settings.encryption_key:
        raise CryptoError("ENCRYPTION_KEY 未配置")
    try:
        key = base64.b64decode(settings.encryption_key, validate=True)
    except (ValueError, TypeError) as exc:
        raise CryptoError("ENCRYPTION_KEY 不是合法的 base64") from exc
    if len(key) != 32:
        raise CryptoError("ENCRYPTION_KEY 必须是 32 字节")
    return key


def encrypt_text(text: str) -> bytes:
    """加密 UTF-8 文本，返回带版本前缀的二进制密文。"""
    version = settings.encryption_key_version
    if not 0 <= version <= 255:
        raise CryptoError("ENCRYPTION_KEY_VERSION 必须在 0-255 之间")

    nonce = os.urandom(NONCE_SIZE)
    ciphertext = AESGCM(_load_key()).encrypt(nonce, text.encode("utf-8"), None)
    return bytes([version]) + nonce + ciphertext


def decrypt_text(blob: bytes) -> str:
    """解密并校验密钥版本；密文被篡改时抛出 CryptoError。"""
    if len(blob) < HEADER_SIZE + TAG_SIZE:
        raise CryptoError("密文长度不合法")

    version = blob[0]
    if version != settings.encryption_key_version:
        raise CryptoError("密文密钥版本不匹配")

    nonce = blob[1:HEADER_SIZE]
    ciphertext = blob[HEADER_SIZE:]
    try:
        plaintext = AESGCM(_load_key()).decrypt(nonce, ciphertext, None)
    except Exception as exc:
        raise CryptoError("密文解密失败") from exc
    return plaintext.decode("utf-8")
