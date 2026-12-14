"Admin notifications. Staff notifications live in routers/portal.py"

from fastapi import APIRouter, status

from db import SessionDep
from structures import NotificationListResponse, MarkReadRequest
from auth.auth import UserQuery
from services.notifications import notification_list, mark_read

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=NotificationListResponse)
def admin_notifications(db: SessionDep, user: UserQuery):
    return notification_list(db, user_id=user.id)


@router.post("/read", status_code=status.HTTP_204_NO_CONTENT)
def read_admin_notifications(data: MarkReadRequest, db: SessionDep, user: UserQuery):
    mark_read(db, data.ids, user_id=user.id)
