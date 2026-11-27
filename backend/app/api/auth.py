from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.database.session import get_db
from app.models.entities import PaperPortfolio, User
from app.schemas.auth import (
    AuthTokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register_user(
    payload: UserRegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role="researcher",
        organization=(payload.organization or "VIT Pune / Chatake Innoworks").strip(),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Create default paper-trading portfolio for the researcher
    portfolio = PaperPortfolio(
        user_id=user.id,
        name="Primary Research Paper Portfolio",
        initial_capital=100000.0,
        cash_balance=100000.0,
    )
    db.add(portfolio)
    db.commit()

    record_audit_log(
        db,
        action="USER_REGISTERED",
        resource_type="user",
        resource_id=str(user.id),
        user_id=user.id,
        details={"email": user.email, "organization": user.organization},
        ip_address=request.client.host if request.client else None,
    )

    token = create_access_token(user_id=user.id, email=user.email, role=user.role)
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/login", response_model=AuthTokenResponse)
def login_user(
    payload: UserLoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        record_audit_log(
            db,
            action="USER_LOGIN_FAILED",
            resource_type="user",
            status="FAILURE",
            details={"email": payload.email.lower()},
            ip_address=request.client.host if request.client else None,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated.",
        )

    record_audit_log(
        db,
        action="USER_LOGIN",
        resource_type="user",
        resource_id=str(user.id),
        user_id=user.id,
        details={"email": user.email},
        ip_address=request.client.host if request.client else None,
    )

    token = create_access_token(user_id=user.id, email=user.email, role=user.role)
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)
