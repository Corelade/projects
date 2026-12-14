"Admin side of availability requests: list, approve, reject"

import datetime

from fastapi import APIRouter, HTTPException, Query, status
from sqlmodel import select

from db import SessionDep
from models import User, Staff, AvailabilityRequest
from structures import (
    AvailabilityApprove,
    AvailabilityReject,
    AvailabilityRequestResponse,
)
from auth.auth import UserQuery
from utils import set_staff_exclusions, notify
from services.availability import REQUEST_KINDS, request_json, validate_availability

router = APIRouter(prefix="/availability-requests", tags=["availability requests"])


def admin_request(id: int, db, user: User) -> AvailabilityRequest:
    "A pending request for one of this admin's (non-deleted) staff"
    request = db.get(AvailabilityRequest, id)

    if not request or request.creator_id != user.id or request.staff.deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Request not found"
        )
    if request.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This request has already been {request.status}.",
        )

    return request


@router.get("", response_model=list[AvailabilityRequestResponse])
def list_availability_requests(
    db: SessionDep,
    user: UserQuery,
    status_filter: str | None = Query(None, alias="status"),
):
    statement = (
        select(AvailabilityRequest)
        .join(Staff)
        .where(AvailabilityRequest.creator_id == user.id, Staff.deleted == False)
        .order_by(AvailabilityRequest.created_at.desc(), AvailabilityRequest.id.desc())
        .limit(100)
    )
    if status_filter:
        if status_filter not in REQUEST_KINDS:
            raise HTTPException(status_code=400, detail="Unknown status")
        statement = statement.where(AvailabilityRequest.status == status_filter)

    return [request_json(r) for r in db.exec(statement).all()]


@router.post("/{id}/approve", response_model=AvailabilityRequestResponse)
def approve_availability_request(
    id: int, data: AvailabilityApprove, db: SessionDep, user: UserQuery
):
    "Apply the request, or the admin's adjusted version of it, and notify the staff member"
    request = admin_request(id, db, user)
    staff = request.staff

    days = list(
        dict.fromkeys(
            data.day_exclusions
            if data.day_exclusions is not None
            else request.day_exclusions
        )
    )
    shifts = list(
        dict.fromkeys(
            data.shift_exclusions
            if data.shift_exclusions is not None
            else request.shift_exclusions
        )
    )
    adjusted = sorted(days) != sorted(request.day_exclusions) or sorted(
        shifts
    ) != sorted(request.shift_exclusions)

    validate_availability(staff, days, shifts)
    set_staff_exclusions(db, staff, days, shifts)

    request.status = "approved"
    request.admin_note = (data.admin_note or "").strip() or None
    request.reviewed_at = datetime.datetime.now()

    message = (
        "Your availability change was approved with some changes by your manager."
        if adjusted
        else "Your availability change was approved."
    )
    if request.admin_note:
        message += f" Note: {request.admin_note}"
    notify(
        db,
        staff_id=staff.id,
        kind="availability_approved",
        message=message,
        request_id=request.id,
    )

    db.commit()
    db.refresh(request)

    return request_json(request)


@router.post("/{id}/reject", response_model=AvailabilityRequestResponse)
def reject_availability_request(
    id: int, data: AvailabilityReject, db: SessionDep, user: UserQuery
):
    request = admin_request(id, db, user)

    request.status = "rejected"
    request.admin_note = (data.admin_note or "").strip() or None
    request.reviewed_at = datetime.datetime.now()

    message = "Your availability change was declined."
    if request.admin_note:
        message += f" Reason: {request.admin_note}"
    notify(
        db,
        staff_id=request.staff_id,
        kind="availability_rejected",
        message=message,
        request_id=request.id,
    )

    db.commit()
    db.refresh(request)

    return request_json(request)
