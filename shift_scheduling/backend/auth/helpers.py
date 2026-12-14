"Helpers shared by admin auth and staff portal auth"

import re
from datetime import timedelta

from fastapi import HTTPException, status

from models import User, Staff
from auth.auth import (
    create_access_token,
    create_staff_access_token,
    ACCESS_TOKEN_EXPIRE_MINUTES,
)


def validate_password(password: str):
    PASSWORD_PATTERN = r"^[a-zA-Z0-9@!_-]*$"

    if len(password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password is too short",
        )

    if not re.fullmatch(PASSWORD_PATTERN, password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password can only contain Numbers, Letters and @!_-",
        )


def admin_auth_response(user: User):
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token({"user": user.username}, access_token_expires)
    return {
        "token": access_token,
        "user": {"id": user.id, "username": user.username, "role": "admin"},
    }


def staff_auth_response(staff: Staff):
    return {
        "token": create_staff_access_token(staff),
        "user": {
            "id": staff.id,
            "username": f"{staff.first_name} {staff.last_name}",
            "role": "staff",
        },
    }
