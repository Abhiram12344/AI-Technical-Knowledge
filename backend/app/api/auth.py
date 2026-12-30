import logging
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.dependencies import get_current_user, get_db
from app.core.security import (
    create_access_token,
    ensure_utc,
    generate_secure_token,
    get_password_hash,
    hash_token,
    send_password_reset_email,
    verify_dummy_password,
    verify_password,
)
from app.database.models import (
    AuthAuditLog,
    PasswordResetToken,
    RefreshToken,
    User,
    UserSettings,
)
from app.schemas.auth import (
    AuthAuditLogResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LogoutRequest,
    RefreshTokenRequest,
    ResetPasswordRequest,
    SessionResponse,
    TokenResponse,
    UpdateProfileRequest,
    UserLogin,
    UserRegister,
    UserResponse,
)

logger = logging.getLogger("app.auth")

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _client_meta(request: Request) -> Tuple[str, str]:
    """Extract client IP (proxy-aware) and bounded User-Agent string."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        ip = forwarded.split(",")[0].strip()[:64]
    elif request.client and request.client.host:
        ip = request.client.host[:64]
    else:
        ip = "unknown"
    ua = (request.headers.get("user-agent") or "unknown")[:255]
    return ip, ua


def _record_audit(
    db: Session,
    event_type: str,
    request: Request,
    user: Optional[User] = None,
    email: Optional[str] = None,
    details: Optional[str] = None,
) -> None:
    ip, ua = _client_meta(request)
    log = AuthAuditLog(
        user_id=user.id if user else None,
        email=(email or (user.email if user else None)),
        event_type=event_type,
        ip_address=ip,
        user_agent=ua,
        details=details[:255] if details else None,
    )
    db.add(log)
    db.commit()


def _issue_session_tokens(
    db: Session,
    user: User,
    request: Request,
    remember_me: bool = True,
) -> TokenResponse:
    """Create a short-lived JWT access token and a DB-persisted hashed refresh token."""
    ip, ua = _client_meta(request)
    access_ttl = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(subject=user.id, expires_delta=access_ttl)

    raw_refresh = generate_secure_token()
    refresh_ttl = (
        timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        if remember_me
        else timedelta(hours=settings.SESSION_REFRESH_EXPIRE_HOURS)
    )
    now = datetime.now(timezone.utc)
    db_refresh = RefreshToken(
        user_id=user.id,
        token_hash=hash_token(raw_refresh),
        ip_address=ip,
        user_agent=ua,
        remember_me=remember_me,
        expires_at=now + refresh_ttl,
    )
    db.add(db_refresh)
    db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        token_type="bearer",
        expires_in=int(access_ttl.total_seconds()),
        user=UserResponse.model_validate(user),
    )


def _revoke_all_user_sessions(db: Session, user_id: int) -> int:
    """Revoke every active refresh token belonging to the user."""
    now = datetime.now(timezone.utc)
    count = (
        db.query(RefreshToken)
        .filter(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .update({RefreshToken.revoked_at: now}, synchronize_session=False)
    )
    db.commit()
    return count


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(data: UserRegister, request: Request, db: Session = Depends(get_db)):
    """Register a new user account in the database, initialize settings, and start a session."""
    normalized_email = data.email.lower().strip()
    existing_user = db.query(User).filter(User.email == normalized_email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered. Please sign in instead.",
        )

    now = datetime.now(timezone.utc)
    new_user = User(
        name=data.name.strip(),
        email=normalized_email,
        password_hash=get_password_hash(data.password),
        role="user",
        is_active=True,
        is_verified=False,
        failed_login_attempts=0,
        last_login_at=now,
    )
    db.add(new_user)
    try:
        db.commit()
        db.refresh(new_user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered. Please sign in instead.",
        )

    # Initialize default UserSettings
    user_settings = UserSettings(
        user_id=new_user.id,
        llm_provider=settings.LLM_PROVIDER or "ollama",
        ollama_model=settings.OLLAMA_MODEL or "llama3.2",
        gemini_model=settings.GEMINI_MODEL or "gemini-3.6-flash",
    )
    db.add(user_settings)
    db.commit()

    _record_audit(db, "register", request, user=new_user, details="Account created")
    return _issue_session_tokens(db, new_user, request, remember_me=data.remember_me)


@router.post("/login", response_model=TokenResponse)
def login(data: UserLogin, request: Request, db: Session = Depends(get_db)):
    """Authenticate user against the database with lockout protection and rotating refresh tokens."""
    normalized_email = data.email.lower().strip()
    now = datetime.now(timezone.utc)
    user = db.query(User).filter(User.email == normalized_email).first()

    if not user:
        verify_dummy_password(data.password)
        _record_audit(db, "login_failed", request, email=normalized_email, details="Unknown email")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if user.is_active is False:
        _record_audit(db, "login_blocked", request, user=user, details="Account deactivated")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated. Please contact support.",
        )

    # Check temporary brute-force lockout
    locked_until = ensure_utc(user.locked_until)
    if locked_until and locked_until > now:
        remaining_minutes = max(1, int((locked_until - now).total_seconds() // 60) + 1)
        _record_audit(db, "login_locked", request, user=user, details=f"Locked for {remaining_minutes}m")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Account temporarily locked due to too many failed attempts. Try again in {remaining_minutes} minute(s).",
        )

    # Verify bcrypt password
    if not verify_password(data.password, user.password_hash):
        user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
        if user.failed_login_attempts >= settings.RATE_LIMIT_LOGIN_MAX_ATTEMPTS:
            user.locked_until = now + timedelta(minutes=settings.RATE_LIMIT_LOGIN_WINDOW_MINUTES)
            db.commit()
            _record_audit(
                db,
                "login_locked",
                request,
                user=user,
                details=f"Lockout triggered after {user.failed_login_attempts} failures",
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"Too many failed login attempts. Your account is locked for "
                    f"{settings.RATE_LIMIT_LOGIN_WINDOW_MINUTES} minutes for security."
                ),
            )
        db.commit()
        attempts_left = settings.RATE_LIMIT_LOGIN_MAX_ATTEMPTS - user.failed_login_attempts
        _record_audit(db, "login_failed", request, user=user, details=f"Bad password ({attempts_left} left)")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    # Successful login: reset counters and update last_login_at
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    db.commit()
    db.refresh(user)

    _record_audit(
        db,
        "login_success",
        request,
        user=user,
        details="Remembered session" if data.remember_me else "Browser session",
    )
    return _issue_session_tokens(db, user, request, remember_me=data.remember_me)


@router.post("/refresh", response_model=TokenResponse)
def refresh_access_token(data: RefreshTokenRequest, request: Request, db: Session = Depends(get_db)):
    """Rotate a valid DB-stored refresh token and issue a fresh access/refresh token pair."""
    now = datetime.now(timezone.utc)
    token_hash = hash_token(data.refresh_token)
    db_token = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()

    if not db_token or db_token.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked refresh token. Please sign in again.",
        )

    expires_at = ensure_utc(db_token.expires_at)
    if not expires_at or expires_at <= now:
        db_token.revoked_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
        )

    user = db.query(User).filter(User.id == db_token.user_id).first()
    if not user or user.is_active is False:
        db_token.revoked_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is no longer active.",
        )

    # Rotate: revoke old token and issue new pair
    db_token.revoked_at = now
    db.commit()

    return _issue_session_tokens(db, user, request, remember_me=db_token.remember_me)


@router.post("/logout")
def logout(data: LogoutRequest, request: Request, db: Session = Depends(get_db)):
    """Revoke the provided refresh token in the database so it cannot be reused."""
    if data.refresh_token:
        token_hash = hash_token(data.refresh_token)
        db_token = db.query(RefreshToken).filter(
            RefreshToken.token_hash == token_hash,
            RefreshToken.revoked_at.is_(None),
        ).first()
        if db_token:
            db_token.revoked_at = datetime.now(timezone.utc)
            db.commit()
            user = db.query(User).filter(User.id == db_token.user_id).first()
            _record_audit(db, "logout", request, user=user, details="Session revoked")
    return {"message": "Signed out successfully."}


@router.post("/logout-all")
def logout_all_sessions(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke every active session/refresh token for the authenticated user."""
    revoked_count = _revoke_all_user_sessions(db, current_user.id)
    _record_audit(
        db,
        "logout_all",
        request,
        user=current_user,
        details=f"Revoked {revoked_count} active session(s)",
    )
    return {"message": f"Signed out of {revoked_count} active session(s)."}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """Get profile of current authenticated user."""
    return UserResponse.model_validate(current_user)


@router.put("/me", response_model=UserResponse)
def update_profile(
    data: UpdateProfileRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update authenticated user's profile information in the database."""
    current_user.name = data.name.strip()
    db.commit()
    db.refresh(current_user)
    _record_audit(db, "profile_updated", request, user=current_user, details="Updated display name")
    return UserResponse.model_validate(current_user)


@router.post("/change-password")
def change_password(
    data: ChangePasswordRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Verify current password, update hash in DB, and invalidate all existing refresh tokens."""
    if not verify_password(data.current_password, current_user.password_hash):
        _record_audit(db, "password_change_failed", request, user=current_user, details="Incorrect current password")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    if verify_password(data.new_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from your current password.",
        )

    current_user.password_hash = get_password_hash(data.new_password)
    current_user.failed_login_attempts = 0
    current_user.locked_until = None
    db.commit()

    revoked_count = _revoke_all_user_sessions(db, current_user.id)
    _record_audit(
        db,
        "password_changed",
        request,
        user=current_user,
        details=f"Password updated; revoked {revoked_count} session(s)",
    )
    return {"message": "Password changed successfully. Please sign in again on other devices."}


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(data: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    """
    Create a one-time expiring password reset token in the database.
    Returns a uniform message to prevent email enumeration.
    """
    normalized_email = data.email.lower().strip()
    user = db.query(User).filter(User.email == normalized_email, User.is_active.is_(True)).first()
    generic_message = (
        "If an account exists for that email address, we've sent password reset instructions."
    )

    if not user:
        _record_audit(db, "password_reset_requested", request, email=normalized_email, details="No matching account")
        return ForgotPasswordResponse(message=generic_message, email_sent=False)

    now = datetime.now(timezone.utc)
    # Invalidate prior unused reset tokens for this user
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.used_at.is_(None),
    ).update({PasswordResetToken.used_at: now}, synchronize_session=False)

    raw_token = generate_secure_token()
    reset_record = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=now + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
    )
    db.add(reset_record)
    db.commit()

    sent, status_msg = send_password_reset_email(user.email, user.name, raw_token)
    _record_audit(
        db,
        "password_reset_requested",
        request,
        user=user,
        details="Email sent" if sent else status_msg,
    )

    # Never leak reset tokens in production; expose only in local dev when SMTP isn't configured
    dev_token = raw_token if (not settings.is_production and not sent) else None
    return ForgotPasswordResponse(
        message=generic_message,
        email_sent=sent,
        dev_reset_token=dev_token,
    )


@router.post("/reset-password")
def reset_password(data: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    """Consume a valid DB-stored password reset token and update the user's password."""
    now = datetime.now(timezone.utc)
    token_hash = hash_token(data.token.strip())
    record = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == token_hash).first()

    if not record or record.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This password reset link is invalid or has already been used.",
        )

    expires_at = ensure_utc(record.expires_at)
    if not expires_at or expires_at <= now:
        record.used_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This password reset link has expired. Please request a new one.",
        )

    user = db.query(User).filter(User.id == record.user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account associated with this reset link no longer exists.",
        )

    user.password_hash = get_password_hash(data.new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    record.used_at = now
    db.commit()

    revoked_count = _revoke_all_user_sessions(db, user.id)
    _record_audit(
        db,
        "password_reset_completed",
        request,
        user=user,
        details=f"Password reset via token; revoked {revoked_count} session(s)",
    )
    return {"message": "Your password has been reset successfully. You can now sign in."}


@router.get("/sessions", response_model=List[SessionResponse])
def list_active_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all active (non-revoked, non-expired) database sessions for the current user."""
    now = datetime.now(timezone.utc)
    sessions = (
        db.query(RefreshToken)
        .filter(
            RefreshToken.user_id == current_user.id,
            RefreshToken.revoked_at.is_(None),
            RefreshToken.expires_at > now,
        )
        .order_by(RefreshToken.created_at.desc())
        .all()
    )
    return [SessionResponse.model_validate(s) for s in sessions]


@router.delete("/sessions/{session_id}")
def revoke_session(
    session_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke a specific active session belonging to the current user."""
    db_token = (
        db.query(RefreshToken)
        .filter(
            RefreshToken.id == session_id,
            RefreshToken.user_id == current_user.id,
            RefreshToken.revoked_at.is_(None),
        )
        .first()
    )
    if not db_token:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")

    db_token.revoked_at = datetime.now(timezone.utc)
    db.commit()
    _record_audit(db, "logout", request, user=current_user, details=f"Revoked session #{session_id}")
    return {"message": "Session revoked."}


@router.get("/audit-logs", response_model=List[AuthAuditLogResponse])
def get_auth_audit_logs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return the latest 20 authentication and security events for the current user."""
    logs = (
        db.query(AuthAuditLog)
        .filter(AuthAuditLog.user_id == current_user.id)
        .order_by(AuthAuditLog.created_at.desc())
        .limit(20)
        .all()
    )
    return [AuthAuditLogResponse.model_validate(l) for l in logs]
