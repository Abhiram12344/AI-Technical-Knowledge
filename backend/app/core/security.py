import hashlib
import hmac
import logging
import re
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any, List, Optional, Tuple, Union

import bcrypt
from jose import jwt

from app.core.config import settings

logger = logging.getLogger("app.security")

# Pre-computed dummy hash so failed login checks run in constant-ish time (reduces timing user enumeration)
_DUMMY_BCRYPT_HASH = bcrypt.hashpw(b"timing-mitigation-dummy-password", bcrypt.gensalt(rounds=10)).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against the stored bcrypt hash."""
    try:
        pw_bytes = plain_password.encode("utf-8")[:72]
        hash_bytes = hashed_password.encode("utf-8")
        return bcrypt.checkpw(pw_bytes, hash_bytes)
    except Exception:
        return False


def verify_dummy_password(plain_password: str) -> None:
    """Burn bcrypt time when user does not exist to mitigate timing attacks."""
    verify_password(plain_password, _DUMMY_BCRYPT_HASH)


def get_password_hash(password: str) -> str:
    """Hash a password using bcrypt with configurable work factor."""
    pw_bytes = password.encode("utf-8")[:72]
    salt = bcrypt.gensalt(rounds=max(4, min(settings.BCRYPT_ROUNDS, 14)))
    return bcrypt.hashpw(pw_bytes, salt).decode("utf-8")


def validate_password_strength(password: str) -> List[str]:
    """Validate password complexity and return a list of unmet requirements."""
    errors: List[str] = []
    if len(password) < 8:
        errors.append("at least 8 characters")
    if len(password) > 128:
        errors.append("no more than 128 characters")
    if settings.ENFORCE_STRONG_PASSWORDS:
        if not re.search(r"[A-Z]", password):
            errors.append("one uppercase letter")
        if not re.search(r"[a-z]", password):
            errors.append("one lowercase letter")
        if not re.search(r"\d", password):
            errors.append("one number")
        if not re.search(r"[^A-Za-z0-9]", password):
            errors.append("one special character")
    return errors


def create_access_token(subject: Union[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Create a signed short-lived JWT access token."""
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode = {
        "sub": str(subject),
        "type": "access",
        "iss": settings.JWT_ISSUER,
        "iat": now,
        "exp": expire,
        "jti": secrets.token_hex(12),
    }
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def generate_secure_token() -> str:
    """Generate a cryptographically strong opaque token for refresh or reset flows."""
    return secrets.token_urlsafe(48)


def hash_token(raw_token: str) -> str:
    """SHA-256 hash an opaque token before storing or querying in the database."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def constant_time_equals(val_a: str, val_b: str) -> bool:
    """Constant-time string comparison."""
    return hmac.compare_digest(val_a.encode("utf-8"), val_b.encode("utf-8"))


def ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """Normalize naive datetimes returned by SQLite to UTC-aware datetimes."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def send_password_reset_email(recipient_email: str, recipient_name: str, reset_token: str) -> Tuple[bool, str]:
    """
    Send a real password reset email via configured SMTP server.
    Returns (sent_bool, status_message).
    """
    if not settings.smtp_configured:
        return False, "SMTP is not configured on this server."

    reset_url = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={reset_token}"
    msg = EmailMessage()
    msg["Subject"] = f"Reset your {settings.PROJECT_NAME} password"
    msg["From"] = settings.SMTP_FROM_EMAIL
    msg["To"] = recipient_email
    msg.set_content(
        f"Hi {recipient_name},\n\n"
        f"We received a request to reset your password for {settings.PROJECT_NAME}.\n\n"
        f"Click the link below to set a new password (expires in {settings.PASSWORD_RESET_EXPIRE_MINUTES} minutes):\n"
        f"{reset_url}\n\n"
        f"If you did not request this, you can safely ignore this email.\n"
    )

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return True, "Password reset email sent."
    except Exception as exc:
        logger.error(f"Failed to send password reset email: {exc}")
        return False, "Failed to deliver email via SMTP."
