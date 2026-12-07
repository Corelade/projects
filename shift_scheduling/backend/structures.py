from pydantic import BaseModel
from typing import Literal, TypedDict
from sqlmodel import SQLModel
from datetime import date
from models import *
from pydantic import EmailStr, model_validator, RootModel

SHIFTS = Literal["morning", "afternoon", "evening"]
DAY = Literal[
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"
]


class ExclusionType(str, Enum):
    shift = "shift"
    day = "day"


class SecurityQuestionCreateObject(BaseModel):
    security_question_id: int
    answer: str

class SecurityQuestionCreate(BaseModel):
    answers: list[SecurityQuestionCreateObject]
    
class ForgotPasswordData(BaseModel):
    username: str


class ResetQuestionResponse(BaseModel):
    "One of the user's security questions, and the token that ties the answer to it"
    token: str
    question: str


class ResetAnswerData(BaseModel):
    token: str
    answer: str


class ResetPasswordData(ResetAnswerData):
    password: str

class StaffCreateRequest(BaseModel):
    first_name: str
    last_name: str
    position: str
    contract_hours: int
    min_hours: int = 8
    email: EmailStr
    shift_exclusions: list[SHIFTS]
    day_exclusions: list[DAY]

    @model_validator(mode="after")
    def validate_hours(self):
        if not (8 <= self.min_hours <= self.contract_hours):
            raise ValueError(f"min_hours must be between 8 and {self.contract_hours}.")

        return self


class StaffUpdateRequest(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    position: str | None = None
    contract_hours: int | None = None
    min_hours: int | None = None
    day_exclusions: list[DAY] | None = None
    shift_exclusions: list[SHIFTS] | None = None

    @model_validator(mode="after")
    def validate_hours(self):
        if not (8 <= self.min_hours <= self.contract_hours):
            raise ValueError(f"min_hours must be between 8 and {self.contract_hours}.")

        return self


class DepartmentCreateRequest(BaseModel):
    name: str
    min_staff: int = 1
    max_staff: int = 1
    # include: bool = True

    @model_validator(mode="after")
    def validate_staff_range(self):
        if self.min_staff > self.max_staff:
            raise ValueError("min_staff cannot be greater than max_staff")

        return self


class DepartmentUpdateRequest(BaseModel):
    name: str | None = None
    min_staff: int | None = Field(default=None, ge=1)
    max_staff: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def validate_staff_range(self):
        if (
            self.min_staff is not None
            and self.max_staff is not None
            and self.min_staff > self.max_staff
        ):
            raise ValueError("min_staff cannot be greater than max_staff")

        return self


class DepartmentResponse(BaseModel):
    id: int
    name: str
    min_staff: int = 1
    max_staff: int = 1


class ExclusionRead(SQLModel):
    id: int
    type: ExclusionType
    value: str


class StaffResponse(BaseModel):
    id: int
    first_name: str
    last_name: str
    position: str
    contract_hours: int
    min_hours: int
    email: EmailStr
    exclusions: list[ExclusionRead] = []
    has_account: bool = False


class ScheduleItem(BaseModel):
    id: int
    department: str
    staff: str
    week_day: str
    week_date: date
    time: str


class ScheduleResponse(BaseModel):
    week_start: str
    week_end: str
    generated_at: str
    schedule: dict[str, dict[int, dict[str, list[dict]]]]


class StaffProp(TypedDict):
    staff_id: int
    staff_name: str


class ScheduleCellResponse(BaseModel):
    department_id: int
    day: DAY
    shift: SHIFTS
    staff: list[StaffProp]


class UpdateCellRequest(BaseModel):
    week_start: str
    department_id: int
    day: DAY
    shift: SHIFTS
    staff_ids: list[int]


class WeekRequest(BaseModel):
    week_start: str


class PortalProfileResponse(BaseModel):
    id: int
    first_name: str
    last_name: str
    email: str
    position: str
    contract_hours: int
    min_hours: int
    day_exclusions: list[DAY]
    shift_exclusions: list[SHIFTS]
    has_account: bool


class PortalShift(BaseModel):
    date: date
    day: DAY
    shift: SHIFTS
    department_id: int
    department_name: str


class PortalWeekResponse(BaseModel):
    week_start: date
    week_end: date
    published: bool
    hours: int
    shifts: list[PortalShift]


class AvailabilityRequestCreate(BaseModel):
    "Staff: the full availability they're asking for"
    day_exclusions: list[DAY]
    shift_exclusions: list[SHIFTS]
    note: str | None = Field(default=None, max_length=500)


class AvailabilityApprove(BaseModel):
    "Admin: approve as requested, or send adjusted exclusions to approve with changes"
    day_exclusions: list[DAY] | None = None
    shift_exclusions: list[SHIFTS] | None = None
    admin_note: str | None = Field(default=None, max_length=500)


class AvailabilityReject(BaseModel):
    admin_note: str | None = Field(default=None, max_length=500)


class AvailabilityRequestResponse(BaseModel):
    id: int
    staff_id: int
    staff_name: str
    status: str
    day_exclusions: list[str]
    shift_exclusions: list[str]
    # The staff member's availability right now, to compare against the request
    current_day_exclusions: list[str]
    current_shift_exclusions: list[str]
    note: str | None
    admin_note: str | None
    created_at: datetime
    reviewed_at: datetime | None


class NotificationResponse(BaseModel):
    id: int
    kind: str
    message: str
    request_id: int | None
    read: bool
    created_at: datetime


class NotificationListResponse(BaseModel):
    unread: int
    items: list[NotificationResponse]


class MarkReadRequest(BaseModel):
    "No ids marks everything read"
    ids: list[int] | None = None

