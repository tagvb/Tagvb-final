from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthTokenResponse,
    CustomerRegisterRequest,
    LoginRequest,
    VendorRegisterRequest,
)
from app.schemas.user import ProfileUpdateRequest, UserOut
from app.services import auth_service

router = APIRouter()


@router.post(
    "/register/customer",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_customer(
    payload: CustomerRegisterRequest,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    """Register a new Customer account and return a JWT access token."""
    return auth_service.register_customer(db, payload)


@router.post(
    "/register/vendor",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_vendor(
    payload: VendorRegisterRequest,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    """Register a new Vendor account with pending verification and return a JWT access token."""
    return auth_service.register_vendor(db, payload)


@router.post("/login", response_model=AuthTokenResponse)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    """Authenticate Customer, Vendor, or Admin credentials and issue a JWT access token."""
    return auth_service.authenticate_user(db, payload)


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    """Fetch the currently authenticated user's account and role profile."""
    return UserOut.model_validate(current_user)


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    """Update basic account and role profile details for the authenticated user."""
    updated_user = auth_service.update_current_user_profile(db, current_user, payload)
    return UserOut.model_validate(updated_user)
