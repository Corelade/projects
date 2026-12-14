"Availability-request helpers shared by the staff portal and the admin side"

from fastapi import HTTPException, status

from models import Staff, AvailabilityRequest
from utils import check_staff_hours, staff_exclusions

REQUEST_KINDS = ("pending", "approved", "rejected", "cancelled")


def full_name(staff: Staff) -> str:
    return f"{staff.first_name} {staff.last_name}"


def request_json(request: AvailabilityRequest) -> dict:
    current_days, current_shifts = staff_exclusions(request.staff)
    return {
        "id": request.id,
        "staff_id": request.staff_id,
        "staff_name": full_name(request.staff),
        "status": request.status,
        "day_exclusions": request.day_exclusions,
        "shift_exclusions": request.shift_exclusions,
        "current_day_exclusions": current_days,
        "current_shift_exclusions": current_shifts,
        "note": request.note,
        "admin_note": request.admin_note,
        "created_at": request.created_at,
        "reviewed_at": request.reviewed_at,
    }


def validate_availability(staff: Staff, days: list[str], shifts: list[str]):
    try:
        check_staff_hours(
            staff.first_name, staff.contract_hours, staff.min_hours, shifts, days
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
