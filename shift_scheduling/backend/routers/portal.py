"Staff portal views: profile, weekly schedule, availability requests and notifications"

import datetime
from datetime import timedelta

from fastapi import APIRouter, HTTPException, status
from sqlmodel import select
from sqlalchemy.orm import selectinload

from db import SessionDep
from models import Staff, ScheduleWeek, Schedule, AvailabilityRequest
from structures import (
    ExclusionType,
    PortalProfileResponse,
    PortalWeekResponse,
    AvailabilityRequestCreate,
    AvailabilityRequestResponse,
    NotificationListResponse,
    MarkReadRequest,
)
from auth.auth import PortalQuery, PortalViewer
from utils import staff_exclusions, notify
from services.availability import full_name, request_json, validate_availability
from services.notifications import notification_list, mark_read

router = APIRouter(prefix="/portal", tags=["portal"])


def portal_staff(viewer: PortalViewer, staff_id: int | None, db) -> Staff:
    "The staff member whose portal is being viewed. Staff only see themselves"
    if viewer.staff:
        if staff_id is not None and staff_id != viewer.staff.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only view your own schedule",
            )
        return viewer.staff

    if staff_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Choose a staff member to view",
        )

    staff = db.get(Staff, staff_id)
    if not staff or staff.deleted or staff.creator_id != viewer.user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Staff not found"
        )

    return staff


def staff_only(viewer: PortalViewer) -> Staff:
    "Requests are the staff member's own; an admin viewing the portal can't make them"
    if not viewer.staff:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only staff can do this. Change availability from the Staff page.",
        )
    return viewer.staff


# ---------------------------------------------------------------------------
# Profile and schedule
# ---------------------------------------------------------------------------


@router.get("/me", response_model=PortalProfileResponse)
def portal_profile(db: SessionDep, viewer: PortalQuery, staff_id: int | None = None):
    staff = portal_staff(viewer, staff_id, db)

    return {
        "id": staff.id,
        "first_name": staff.first_name,
        "last_name": staff.last_name,
        "email": staff.email,
        "position": staff.position,
        "contract_hours": staff.contract_hours,
        "min_hours": staff.min_hours,
        "day_exclusions": [
            e.value for e in staff.exclusions if e.type == ExclusionType.day
        ],
        "shift_exclusions": [
            e.value for e in staff.exclusions if e.type == ExclusionType.shift
        ],
        "has_account": staff.has_account,
    }


@router.get("/schedule", response_model=PortalWeekResponse)
def portal_schedule(
    week_start: str, db: SessionDep, viewer: PortalQuery, staff_id: int | None = None
):
    staff = portal_staff(viewer, staff_id, db)

    try:
        start = datetime.datetime.strptime(week_start, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="week_start must be a date in YYYY-MM-DD format",
        )

    week = db.exec(
        select(ScheduleWeek).where(
            ScheduleWeek.week_start == start,
            ScheduleWeek.creator_id == staff.creator_id,
        )
    ).first()

    rows = []
    if week:
        rows = db.exec(
            select(Schedule)
            .where(Schedule.week_id == week.id, Schedule.staff_id == staff.id)
            .options(selectinload(Schedule.department))
        ).all()

    shift_order = {"morning": 0, "afternoon": 1, "evening": 2}
    rows = sorted(rows, key=lambda r: (r.week_date, shift_order.get(r.time, 3)))

    return {
        "week_start": start,
        "week_end": start + timedelta(days=6),
        "published": bool(week and week.complete),
        "hours": 4 * len(rows),
        "shifts": [
            {
                "date": row.week_date,
                "day": row.week_day,
                "shift": row.time,
                "department_id": row.department_id,
                "department_name": row.department.name,
            }
            for row in rows
        ],
    }


# ---------------------------------------------------------------------------
# Availability requests
# ---------------------------------------------------------------------------


@router.get(
    "/availability-requests", response_model=list[AvailabilityRequestResponse]
)
def my_availability_requests(db: SessionDep, viewer: PortalQuery):
    staff = staff_only(viewer)
    requests = db.exec(
        select(AvailabilityRequest)
        .where(AvailabilityRequest.staff_id == staff.id)
        .order_by(AvailabilityRequest.created_at.desc(), AvailabilityRequest.id.desc())
        .limit(20)
    ).all()
    return [request_json(r) for r in requests]


@router.post(
    "/availability-requests",
    response_model=AvailabilityRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
def request_availability_change(
    data: AvailabilityRequestCreate, db: SessionDep, viewer: PortalQuery
):
    "Create a request, or replace the pending one. The admin is notified"
    staff = staff_only(viewer)
    days = list(dict.fromkeys(data.day_exclusions))
    shifts = list(dict.fromkeys(data.shift_exclusions))

    current_days, current_shifts = staff_exclusions(staff)
    if sorted(days) == sorted(current_days) and sorted(shifts) == sorted(
        current_shifts
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="That's already your availability.",
        )

    validate_availability(staff, days, shifts)

    request = db.exec(
        select(AvailabilityRequest).where(
            AvailabilityRequest.staff_id == staff.id,
            AvailabilityRequest.status == "pending",
        )
    ).first()
    replacing = request is not None

    if request is None:
        request = AvailabilityRequest(staff_id=staff.id, creator_id=staff.creator_id)
        db.add(request)

    request.day_exclusions = days
    request.shift_exclusions = shifts
    request.note = (data.note or "").strip() or None
    request.created_at = datetime.datetime.now()
    db.flush()

    notify(
        db,
        user_id=staff.creator_id,
        kind="availability_requested",
        message=(
            f"{full_name(staff)} updated their availability request."
            if replacing
            else f"{full_name(staff)} requested an availability change."
        ),
        request_id=request.id,
    )
    db.commit()
    db.refresh(request)

    return request_json(request)


@router.post(
    "/availability-requests/{id}/cancel",
    response_model=AvailabilityRequestResponse,
)
def cancel_availability_request(id: int, db: SessionDep, viewer: PortalQuery):
    staff = staff_only(viewer)
    request = db.get(AvailabilityRequest, id)

    if not request or request.staff_id != staff.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Request not found"
        )
    if request.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only a pending request can be cancelled.",
        )

    request.status = "cancelled"
    request.reviewed_at = datetime.datetime.now()
    db.commit()
    db.refresh(request)

    return request_json(request)


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------


@router.get("/notifications", response_model=NotificationListResponse)
def my_notifications(db: SessionDep, viewer: PortalQuery):
    return notification_list(db, staff_id=staff_only(viewer).id)


@router.post("/notifications/read", status_code=status.HTTP_204_NO_CONTENT)
def read_my_notifications(data: MarkReadRequest, db: SessionDep, viewer: PortalQuery):
    mark_read(db, data.ids, staff_id=staff_only(viewer).id)
