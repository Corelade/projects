"Notification helpers shared by the staff portal and the admin side"

import datetime

from sqlmodel import select

from models import Notification


def notification_list(db, *, user_id: int | None = None, staff_id: int | None = None):
    "Latest 20 notifications for one recipient, plus their total unread count"
    recipient = (
        Notification.recipient_user_id == user_id
        if user_id is not None
        else Notification.recipient_staff_id == staff_id
    )
    items = db.exec(
        select(Notification)
        .where(recipient)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(20)
    ).all()
    unread = len(
        db.exec(
            select(Notification.id).where(recipient, Notification.read_at == None)
        ).all()
    )
    return {
        "unread": unread,
        "items": [
            {
                "id": n.id,
                "kind": n.kind,
                "message": n.message,
                "request_id": n.request_id,
                "read": n.read_at is not None,
                "created_at": n.created_at,
            }
            for n in items
        ],
    }


def mark_read(db, ids: list[int] | None, *, user_id=None, staff_id=None):
    recipient = (
        Notification.recipient_user_id == user_id
        if user_id is not None
        else Notification.recipient_staff_id == staff_id
    )
    statement = select(Notification).where(recipient, Notification.read_at == None)
    if ids is not None:
        statement = statement.where(Notification.id.in_(ids))

    now = datetime.datetime.now()
    for n in db.exec(statement).all():
        n.read_at = now
    db.commit()
