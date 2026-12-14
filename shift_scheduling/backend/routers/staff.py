"Admin staff management: create, list, update and delete staff"

from fastapi import APIRouter, HTTPException, status
from sqlmodel import select
from sqlalchemy.orm import selectinload
from sqlalchemy.exc import IntegrityError

from db import SessionDep
from models import Staff, Exclusion
from classes import StaffData
from structures import (
    ExclusionType,
    StaffCreateRequest,
    StaffUpdateRequest,
    StaffResponse,
)
from auth.auth import UserQuery
from utils import set_staff_exclusions, notify

router = APIRouter(tags=["staff"])


@router.post("/create_staff", response_model=StaffResponse)
def create_staff(data: StaffCreateRequest, db: SessionDep, user: UserQuery):
    try:
        StaffData(
            name=data.first_name,
            id=None,
            shift_exclusion_list=data.shift_exclusions,
            day_exclusion_list=data.day_exclusions,
            contract_hours=data.contract_hours,
            min_hours=data.min_hours,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    staff = Staff(
        first_name=data.first_name,
        last_name=data.last_name,
        position=data.position,
        contract_hours=int(data.contract_hours),
        email=data.email,
        min_hours=data.min_hours,
        creator=user,
    )

    try:
        db.add(staff)
        db.commit()
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Email already exists")

    db.refresh(staff)

    exclusions = []

    for shift in data.shift_exclusions:
        exclusions.append(
            Exclusion(staff_id=staff.id, type=ExclusionType.shift, value=shift)
        )

    for day in data.day_exclusions:
        exclusions.append(
            Exclusion(staff_id=staff.id, type=ExclusionType.day, value=day)
        )

    db.add_all(exclusions)
    db.commit()

    StaffData.reset()

    return staff


@router.get("/list_staff", response_model=list[StaffResponse])
def list_staff(db: SessionDep, user: UserQuery):
    statement = (
        select(Staff)
        .where(Staff.deleted == False, Staff.creator == user)
        .options(selectinload(Staff.exclusions))
    )
    staff_list = db.exec(statement).all()
    return staff_list


@router.patch("/staff/{id}", response_model=StaffResponse)
def update_staff(id: int, data: StaffUpdateRequest, db: SessionDep, user: UserQuery):
    statement = (
        select(Staff)
        .where(Staff.id == id, Staff.creator == user)
        .options(selectinload(Staff.exclusions))
    )

    staff_instance = db.exec(statement).first()

    if not staff_instance:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Staff not found",
        )

    if not staff_instance.creator == user:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorised to modify this resource",
        )

    updates = data.model_dump(
        exclude_unset=True,
        exclude={"day_exclusions", "shift_exclusions"},
    )

    for field, value in updates.items():
        setattr(staff_instance, field, value)

    availability_changed = set_staff_exclusions(
        db,
        staff_instance,
        days=(
            data.day_exclusions or []
            if "day_exclusions" in data.model_fields_set
            else None
        ),
        shifts=(
            data.shift_exclusions or []
            if "shift_exclusions" in data.model_fields_set
            else None
        ),
    )

    if availability_changed:
        notify(
            db,
            staff_id=staff_instance.id,
            kind="availability_updated",
            message="Your manager updated your availability.",
        )

    db.commit()
    db.refresh(staff_instance)

    return staff_instance


@router.delete("/staff/{id}", response_model=StaffResponse)
def delete_staff(id, db: SessionDep, user: UserQuery):
    staff_instance = db.get(Staff, id)

    if not staff_instance or staff_instance.deleted:
        raise HTTPException(
            status_code=404,
            detail="Department not found",
        )

    if not staff_instance.creator == user:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorised to modify this resource",
        )

    staff_instance.deleted = True

    db.commit()
    db.refresh(staff_instance)

    return staff_instance


# Invite links: for a real deployment where staff have working emails. Disabled
# while staff emails are placeholders; staff use /portal/create-password instead.
# @router.post("/staff/{id}/invite", response_model=InviteResponse)
# def invite_staff(id: int, db: SessionDep, user: UserQuery):
#     """
#     A one-time link for the staff member to set their password. Issuing a new
#     one replaces the old, and doubles as a password reset for an active account.
#     """
#     staff = db.get(Staff, id)

#     if not staff or staff.deleted or staff.creator_id != user.id:
#         raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff not found")

#     token, token_hash, expires_at = new_invite_token()
#     staff.invite_token_hash = token_hash
#     staff.invite_expires_at = expires_at
#     db.commit()

#     return {"token": token, "expires_at": expires_at.isoformat()}
