"Admin schedule: view a week, generate it, edit a single cell"

from fastapi import APIRouter, HTTPException

from db import SessionDep
from classes import StaffData, DepartmentData
from structures import (
    ScheduleResponse,
    ScheduleCellResponse,
    UpdateCellRequest,
    WeekRequest,
)
from auth.auth import UserQuery
from app import update_schedule, ScheduleError
from utils import get_week_schedule, create_schedule, get_week, save_schedule

router = APIRouter(prefix="/schedule", tags=["schedule"])


@router.get("", response_model=ScheduleResponse | dict)
def home(week_start: str, db: SessionDep, user: UserQuery):
    week_end, generated_at, schedule = get_week_schedule(
        user=user, week_start=week_start, db=db
    )
    # if not schedule:
    #     raise HTTPException(
    #         status_code=status.HTTP_200_OK,
    #         detail="No Schedule for this week",
    #     )

    return {
        "week_start": str(week_start),
        "week_end": str(week_end),
        "schedule": schedule,
        "generated_at": str(generated_at),
    }


@router.post("/generate", response_model=ScheduleResponse)
def generate_schedule(data: WeekRequest, db: SessionDep, user: UserQuery):
    week_start = data.week_start

    try:
        schedule = create_schedule(week_start, db, user)
    except ScheduleError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))

    week_end, generated_at, schedule = get_week_schedule(
        user=user, db=db, week_start=week_start
    )

    return {
        "week_start": str(week_start),
        "week_end": str(week_end),
        "schedule": schedule,
        "generated_at": str(generated_at),
    }


@router.post("/update", response_model=ScheduleCellResponse)
def update_cell(data: UpdateCellRequest, db: SessionDep, user: UserQuery):
    week_start = data.week_start
    department_id = data.department_id
    day = data.day
    shift = data.shift
    staff_ids = data.staff_ids

    _, _, schedule = get_week_schedule(
        user=user, db=db, week_start=week_start, regenerate=True
    )

    department_instances = DepartmentData.list_departments()
    staff_instances = StaffData.list_staff_members()

    department_instance = [
        dept for dept in department_instances if dept.id == department_id
    ][0]
    staff_members = [stf for stf in staff_instances if stf.id in staff_ids]

    schedule[day][department_instance][shift] = staff_members

    res = update_schedule(schedule, department_instances, staff_instances)["result"]

    current_week = get_week(week_start, db, user)

    if res:
        save_schedule(user=user, res=res, current_week=current_week, db=db)

    return {
        "department_id": department_id,
        "day": day,
        "shift": shift,
        "staff": [
            {"staff_id": stf.id, "staff_name": stf.name}
            for stf in res[day][department_instance][shift]
        ],
    }
