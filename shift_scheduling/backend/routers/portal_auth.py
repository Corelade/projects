"Staff portal auth: sign in by email, create a password, reset it"

from fastapi import APIRouter, HTTPException, status
from sqlmodel import select

from db import SessionDep
from models import Staff
from structs.auth_struct import (
    AuthResponse,
    PortalCredentials,
    EmailRequest,
    PasswordRequest,
    AccountStatusResponse,
    # InviteSetup,
)
from auth.auth import (
    get_password_hash,
    verify_password,
    # hash_invite_token,
)
from auth.helpers import validate_password, staff_auth_response

router = APIRouter(prefix="/portal", tags=["portal auth"])


# Invite links: for a real deployment where staff have working emails. Disabled
# while staff emails are placeholders; staff use /portal/create-password instead.
# INVALID_INVITE = "This invite link is invalid or has expired. Ask your manager for a new one."


# def staff_from_invite(token: str, db) -> Staff:
#     staff = db.exec(
#         select(Staff).where(Staff.invite_token_hash == hash_invite_token(token))
#     ).first()

#     if (
#         not staff
#         or staff.deleted
#         or staff.invite_expires_at is None
#         or staff.invite_expires_at < datetime.datetime.now()
#     ):
#         raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=INVALID_INVITE)

#     return staff


@router.post("/login", response_model=AuthResponse)
def portal_login(data: PortalCredentials, db: SessionDep):
    "Staff-only sign in, by email. Admins sign in at /auth/login"
    staff = db.exec(
        select(Staff).where(Staff.email == data.email.strip(), Staff.deleted == False)
    ).first()

    if staff and staff.password is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You haven't created a password yet. Use Create password first.",
        )

    if not staff or not verify_password(data.password, staff.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials"
        )

    return staff_auth_response(staff)


# Invite links: for a real deployment where staff have working emails. Disabled
# while staff emails are placeholders; staff use /portal/create-password instead.
# @router.get("/invite")
# def get_invite(token: str, db: SessionDep):
#     "Who an invite link is for, so the setup page can greet them"
#     staff = staff_from_invite(token, db)
#     return {
#         "first_name": staff.first_name,
#         "last_name": staff.last_name,
#         "email": staff.email,
#     }


# @router.post("/setup", response_model=AuthResponse)
# def setup_account(data: InviteSetup, db: SessionDep):
#     "Staff create (or reset) their password from an invite link, and are signed in"
#     staff = staff_from_invite(data.token, db)
#     validate_password(data.password)

#     staff.password = get_password_hash(data.password)
#     staff.invite_token_hash = None
#     staff.invite_expires_at = None
#     db.commit()
#     db.refresh(staff)

#     return staff_auth_response(staff)


def active_staff_by_email(email: str, db) -> Staff:
    staff = db.exec(
        select(Staff).where(Staff.email == email.strip(), Staff.deleted == False)
    ).first()
    if not staff:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No staff member has that email. Check it with your manager.",
        )
    return staff


# NOTE: without real, verified emails nothing proves the person typing an email
# is that staff member. Fine while emails are placeholders; for a real
# deployment, put email verification (or the invite links above) back in front
# of create-password and reset-password.


@router.post("/account-status", response_model=AccountStatusResponse)
def account_status(data: EmailRequest, db: SessionDep):
    "Whether this staff email already has a password, so the UI knows to create or sign in"
    staff = active_staff_by_email(data.email, db)
    return {"has_account": staff.has_account}


@router.post("/create-password", response_model=AuthResponse)
def create_password(data: PasswordRequest, db: SessionDep):
    "First-time set-up: staff without a password create one, and are signed in"
    staff = active_staff_by_email(data.email, db)

    if staff.has_account:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have a password. Sign in, or use Forgot password to set a new one.",
        )

    validate_password(data.password)
    staff.password = get_password_hash(data.password)
    db.commit()
    db.refresh(staff)

    return staff_auth_response(staff)


@router.post("/reset-password", response_model=AuthResponse)
def reset_password(data: PasswordRequest, db: SessionDep):
    "Forgot password: staff who already have a password set a new one, and are signed in"
    staff = active_staff_by_email(data.email, db)

    if not staff.has_account:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You haven't created a password yet. Use Create password instead.",
        )

    validate_password(data.password)
    staff.password = get_password_hash(data.password)
    db.commit()
    db.refresh(staff)

    return staff_auth_response(staff)
