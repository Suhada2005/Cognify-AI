import logging
from typing import Optional
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.config import settings
from backend.app.db.session import get_db
from backend.app.core.security import get_current_user, hash_token
from backend.app.models.user import User
from backend.app.schemas.auth import (
    UserRegisterRequest,
    UserLoginRequest,
    GoogleAuthRequest,
    RefreshTokenRequest,
    UserUpdateRequest,
    TokenResponse,
    UserResponse,
)
from backend.app.services.auth_service import (
    register_user,
    login_user,
    refresh_session,
    authenticate_google_user,
    revoke_user_refresh_tokens,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register New User",
    description="Creates a new student account using email and password, hashing the password with Argon2id.",
)
async def register(
    req: UserRegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    user, access_token, refresh_token, expires_in = await register_user(db, req)
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in,
        refresh_token=refresh_token,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate User",
    description="Authenticates with email and password, returning a JWT access token and refresh token.",
)
async def login(
    req: UserLoginRequest,
    db: AsyncSession = Depends(get_db),
):
    user, access_token, refresh_token, expires_in = await login_user(db, req)
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in,
        refresh_token=refresh_token,
        user=UserResponse.model_validate(user),
    )


@router.get(
    "/google/config",
    status_code=status.HTTP_200_OK,
    summary="Google OAuth Public Configuration",
    description="Returns whether Google OAuth is enabled and the public Client ID (never exposes Client Secret).",
)
async def google_oauth_config():
    client_id = settings.GOOGLE_CLIENT_ID.strip() if settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_ID.strip() else None
    return {
        "enabled": bool(client_id),
        "client_id": client_id,
    }


@router.post(
    "/google",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Google OAuth Sign-In",
    description="Verifies a Google OpenID Connect ID token and returns a Cognify AI JWT session.",
)
async def google_login(
    req: GoogleAuthRequest,
    db: AsyncSession = Depends(get_db),
):
    user, access_token, refresh_token, expires_in = await authenticate_google_user(db, req.id_token)
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in,
        refresh_token=refresh_token,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Refresh Session Tokens",
    description="Rotates the refresh token and issues a new access token and refresh token pair.",
)
async def refresh(
    req: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
):
    user, access_token, refresh_token, expires_in = await refresh_session(db, req.refresh_token)
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in,
        refresh_token=refresh_token,
        user=UserResponse.model_validate(user),
    )


@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Current User Profile",
    description="Returns the authenticated user's profile details based on Bearer token.",
)
async def get_me(
    current_user: User = Depends(get_current_user),
):
    return UserResponse.model_validate(current_user)


@router.patch(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Update Current User Profile",
    description="Updates authenticated user's full name, institution, and major.",
)
async def update_me(
    req: UserUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if req.full_name is not None and req.full_name.strip():
        current_user.full_name = req.full_name.strip()
    if req.institution is not None:
        current_user.institution = req.institution.strip() or None
    if req.major is not None:
        current_user.major = req.major.strip() or None
    await db.flush()
    await db.refresh(current_user)
    return UserResponse.model_validate(current_user)


@router.post(
    "/logout",
    status_code=status.HTTP_200_OK,
    summary="User Logout",
    description="Revokes the active refresh token and invalidates the session.",
)
async def logout(
    req: Optional[RefreshTokenRequest] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    token_hash = hash_token(req.refresh_token.strip()) if (req and req.refresh_token) else None
    await revoke_user_refresh_tokens(db, current_user.id, token_hash)
    return {"message": "Successfully logged out. Session revoked."}

