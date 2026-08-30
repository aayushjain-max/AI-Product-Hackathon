import os
import base64
import hashlib
from cryptography.fernet import Fernet
from dotenv import load_dotenv

from app.services.auth_service import get_secret_key

load_dotenv()

raw_key = os.getenv("TOKEN_ENCRYPTION_KEY") or get_secret_key()
# Generate standard 32-byte urlsafe base64 key from secret key
derived_key = base64.urlsafe_b64encode(hashlib.sha256(raw_key.encode()).digest())
cipher_suite = Fernet(derived_key)


def encrypt_token(token: str) -> str:
    """Encrypts sensitive OAuth tokens before storing in database."""
    if not token:
        return ""
    return cipher_suite.encrypt(token.encode("utf-8")).decode("utf-8")


def decrypt_token(encrypted_token: str) -> str:
    """Decrypts OAuth tokens for authorized API calls."""
    if not encrypted_token:
        return ""
    try:
        return cipher_suite.decrypt(encrypted_token.encode("utf-8")).decode("utf-8")
    except Exception:
        return ""
