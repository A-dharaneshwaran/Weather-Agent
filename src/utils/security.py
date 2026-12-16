"""Security utilities: keyring storage, secret masking, and log redaction."""

from __future__ import annotations

import re
from typing import Optional
import keyring

KEYRING_SERVICE = "weather_email_agent_gmail"


def store_gmail_password(sender_email: str, app_password: str) -> None:
    """Store Gmail App Password securely in the OS keyring."""
    if not sender_email or not app_password:
        raise ValueError("Sender email and app password must not be empty.")
    keyring.set_password(KEYRING_SERVICE, sender_email.strip().lower(), app_password)


def get_gmail_password(sender_email: str) -> Optional[str]:
    """Retrieve Gmail App Password from the OS keyring."""
    if not sender_email:
        return None
    return keyring.get_password(KEYRING_SERVICE, sender_email.strip().lower())


def delete_gmail_password(sender_email: str) -> None:
    """Remove stored Gmail App Password from the OS keyring."""
    if not sender_email:
        return
    try:
        keyring.delete_password(KEYRING_SERVICE, sender_email.strip().lower())
    except keyring.errors.PasswordDeleteError:
        pass


def mask_secret(secret: Optional[str], visible_chars: int = 4) -> str:
    """Mask a secret string for safe terminal display."""
    if not secret:
        return "<not set>"
    if len(secret) <= visible_chars * 2:
        return "*" * len(secret)
    return f"{secret[:visible_chars]}...{secret[-visible_chars:]}"


def redact_secrets(text: str, extra_secrets: Optional[list[str]] = None) -> str:
    """Redact API keys, passwords, and bearer tokens from text/logs."""
    if not text:
        return text
    redacted = text
    # Redact Groq-style keys (gsk_...)
    redacted = re.sub(r"gsk_[A-Za-z0-9_\-]{10,}", "gsk_***REDACTED***", redacted)
    # Redact generic Bearer tokens
    redacted = re.sub(
        r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*",
        r"\1***REDACTED***",
        redacted,
        flags=re.IGNORECASE,
    )
    if extra_secrets:
        for secret in extra_secrets:
            if secret and len(secret) >= 4:
                redacted = redacted.replace(secret, "***REDACTED***")
    return redacted
