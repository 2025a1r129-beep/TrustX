"""Authentication & profile API routes."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import User
from app.schemas import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.security import (
    create_access_token,
    get_current_user,
    hash_password,
    limiter,
    record_audit_log,
    sanitize_text_input,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
settings = get_settings()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("20/minute")
def register_user(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    email_norm = payload.email.lower().strip()
    existing = db.scalar(select(User).where(User.email == email_norm))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    user = User(
        email=email_norm,
        full_name=sanitize_text_input(payload.full_name, max_length=120),
        hashed_password=hash_password(payload.password),
        role=payload.role,
        is_active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    record_audit_log(
        db,
        action="user_registered",
        resource_type="user",
        resource_id=str(user.id),
        user_id=user.id,
        request=request,
        status_code=201,
        details={"role": user.role},
    )

    token = create_access_token(user.id, user.email, user.role)
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.access_token_expire_minutes,
        user=UserResponse.model_validate(user),
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit("30/minute")
def login_user(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    email_norm = payload.email.lower().strip()
    user = db.scalar(select(User).where(User.email == email_norm))
    if user is None or not verify_password(payload.password, user.hashed_password):
        record_audit_log(
            db,
            action="login_failed",
            resource_type="auth",
            resource_id=email_norm,
            request=request,
            status_code=401,
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled.")

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    record_audit_log(
        db,
        action="login_success",
        resource_type="auth",
        resource_id=str(user.id),
        user_id=user.id,
        request=request,
        status_code=200,
    )

    token = create_access_token(user.id, user.email, user.role)
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.access_token_expire_minutes,
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse)
def get_profile(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)
