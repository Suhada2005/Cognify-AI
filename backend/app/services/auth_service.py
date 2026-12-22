import logging
from datetime import datetime, timezone, timedelta
from typing import Tuple, Optional

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from google.oauth2 import id_token as google_id_token
from google.auth.transport import requests as google_requests

from backend.app.config import settings
from backend.app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    generate_refresh_token_string,
    hash_token,
)
from backend.app.models.user import User
from backend.app.models.oauth import OAuthAccount
from backend.app.models.token import RefreshToken
from backend.app.schemas.auth import UserRegisterRequest, UserLoginRequest

logger = logging.getLogger(__name__)


async def _create_tokens_for_user(db: AsyncSession, user: User) -> Tuple[str, str, int]:
    """Helper to generate a JWT access token and store a hashed refresh token."""
    expires_in_seconds = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    access_token = create_access_token(user_id=user.id, email=user.email)

    raw_refresh_token = generate_refresh_token_string()
    hashed_rf = hash_token(raw_refresh_token)
    rf_expires_at = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    db_rf = RefreshToken(
        user_id=user.id,
        token_hash=hashed_rf,
        expires_at=rf_expires_at,
        revoked=False,
    )
    db.add(db_rf)
    await db.flush()

    return access_token, raw_refresh_token, expires_in_seconds


async def register_user(db: AsyncSession, req: UserRegisterRequest) -> Tuple[User, str, str, int]:
    """Registers a new user with unique email and secure Argon2 password hash."""
    clean_email = req.email.strip().lower()

    # Check for existing account
    stmt = select(User).where(User.email == clean_email)
    res = await db.execute(stmt)
    existing_user = res.scalar_one_or_none()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    pw_hash = hash_password(req.password)
    new_user = User(
        email=clean_email,
        password_hash=pw_hash,
        full_name=req.full_name.strip(),
        institution=req.institution.strip() if req.institution else None,
        major=req.major.strip() if req.major else None,
        is_active=True,
        is_verified=False,
    )

    db.add(new_user)
    await db.flush()
    await db.refresh(new_user)

    access_token, refresh_token, expires_in = await _create_tokens_for_user(db, new_user)
    return new_user, access_token, refresh_token, expires_in


async def login_user(db: AsyncSession, req: UserLoginRequest) -> Tuple[User, str, str, int]:
    """Authenticates a user via email and password."""
    clean_email = req.email.strip().lower()

    stmt = select(User).where(User.email == clean_email)
    res = await db.execute(stmt)
    user = res.scalar_one_or_none()

    # Generic 401 error to avoid user enumeration timing attacks
    if not user or not user.password_hash:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not verify_password(req.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Please contact support.",
        )

    access_token, refresh_token, expires_in = await _create_tokens_for_user(db, user)
    return user, access_token, refresh_token, expires_in


async def refresh_session(db: AsyncSession, raw_refresh_token: str) -> Tuple[User, str, str, int]:
    """
    Validates a refresh token, revokes it (token rotation), and issues a new
    access token and refresh token pair.
    """
    if not raw_refresh_token or not raw_refresh_token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is required.",
        )

    hashed_rf = hash_token(raw_refresh_token.strip())
    now = datetime.now(timezone.utc)

    stmt = select(RefreshToken).where(RefreshToken.token_hash == hashed_rf)
    res = await db.execute(stmt)
    token_record = res.scalar_one_or_none()

    if not token_record or token_record.revoked:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid, expired, or revoked refresh token.",
        )

    # Ensure timezone-aware comparison across both PostgreSQL and SQLite
    expires_at = token_record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid, expired, or revoked refresh token.",
        )

    # Token Rotation: Revoke previous refresh token
    token_record.revoked = True
    await db.flush()

    # Load associated user
    stmt_user = select(User).where(User.id == token_record.user_id, User.is_active == True)
    res_user = await db.execute(stmt_user)
    user = res_user.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Associated user account not found or deactivated.",
        )

    new_access_token, new_refresh_token, expires_in = await _create_tokens_for_user(db, user)
    return user, new_access_token, new_refresh_token, expires_in


async def authenticate_google_user(db: AsyncSession, id_token_str: str) -> Tuple[User, str, str, int]:
    """
    Verifies a Google OAuth 2.0 OpenID Connect ID token and upserts the
    corresponding User and OAuthAccount records.
    """
    if not id_token_str or not id_token_str.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing Google ID token credential.",
        )

    try:
        # Verify cryptographically with Google public certs
        audience = settings.GOOGLE_CLIENT_ID.strip() if settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_ID.strip() else None
        id_info = google_id_token.verify_oauth2_token(
            id_token_str.strip(),
            google_requests.Request(),
            audience=audience,
        )
    except Exception as e:
        logger.warning("Google ID token verification failed: %s", e)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Google authentication token.",
        )

    google_sub = id_info.get("sub")
    email = id_info.get("email", "").strip().lower()
    email_verified = id_info.get("email_verified", True)
    full_name = id_info.get("name", "Google User").strip() or "Google User"
    avatar_url = id_info.get("picture")

    if not google_sub or not email or email_verified is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google ID token does not contain a verified email or user ID.",
        )

    # 1. Check if OAuthAccount exists for this Google subject
    stmt_oauth = select(OAuthAccount).where(
        OAuthAccount.provider == "google",
        OAuthAccount.provider_user_id == google_sub,
    )
    res_oauth = await db.execute(stmt_oauth)
    oauth_acc = res_oauth.scalar_one_or_none()

    if oauth_acc:
        # User already linked
        stmt_user = select(User).where(User.id == oauth_acc.user_id, User.is_active == True)
        res_user = await db.execute(stmt_user)
        user = res_user.scalar_one_or_none()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account associated with this Google profile is deactivated.",
            )
    else:
        # 2. Check if a User already exists by email
        stmt_user = select(User).where(User.email == email)
        res_user = await db.execute(stmt_user)
        user = res_user.scalar_one_or_none()

        if user:
            if not user.is_active:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Account associated with this email is deactivated.",
                )
            # Link existing email account to Google OAuth safely
            user.is_verified = True
            if not user.avatar_url and avatar_url:
                user.avatar_url = avatar_url
            new_oauth = OAuthAccount(
                user_id=user.id,
                provider="google",
                provider_user_id=google_sub,
            )
            db.add(new_oauth)
        else:
            # Create new user and OAuthAccount
            user = User(
                email=email,
                full_name=full_name,
                avatar_url=avatar_url,
                password_hash=None,
                is_active=True,
                is_verified=True,  # Google verified email
            )
            db.add(user)
            await db.flush()
            await db.refresh(user)

            new_oauth = OAuthAccount(
                user_id=user.id,
                provider="google",
                provider_user_id=google_sub,
            )
            db.add(new_oauth)

        await db.flush()

    access_token, refresh_token, expires_in = await _create_tokens_for_user(db, user)
    return user, access_token, refresh_token, expires_in


async def revoke_user_refresh_tokens(
    db: AsyncSession,
    user_id: str,
    specific_token_hash: Optional[str] = None,
) -> None:
    """Revokes refresh tokens upon user logout."""
    if specific_token_hash:
        stmt = (
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.token_hash == specific_token_hash)
            .values(revoked=True)
        )
    else:
        stmt = (
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id)
            .values(revoked=True)
        )
    await db.execute(stmt)

