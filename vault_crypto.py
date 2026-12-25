"""Encryption for the Secure Vault.

Uses Fernet (AES-128-CBC with HMAC-SHA256, from the `cryptography` package).
The key comes from the VAULT_KEY environment variable and is NEVER stored in the database.
Lose the key and the vault cannot be decrypted. Keep a copy somewhere safe.
"""
import os

from cryptography.fernet import Fernet, InvalidToken


class VaultNotConfigured(RuntimeError):
    pass


class VaultDecryptError(RuntimeError):
    pass


def _fernet() -> Fernet:
    key = os.getenv("VAULT_KEY", "")
    if not key:
        raise VaultNotConfigured("VAULT_KEY is not set")
    try:
        return Fernet(key.encode("utf-8"))
    except (ValueError, TypeError):
        raise VaultNotConfigured("VAULT_KEY is not a valid Fernet key")


def encrypt_bytes(data: bytes) -> bytes:
    return _fernet().encrypt(data)


def decrypt_bytes(token: bytes) -> bytes:
    try:
        return _fernet().decrypt(token)
    except InvalidToken:
        raise VaultDecryptError("stored file could not be decrypted with the current VAULT_KEY")
