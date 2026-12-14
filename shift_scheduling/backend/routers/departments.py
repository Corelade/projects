"Admin department management: list, create, update, delete"

from fastapi import APIRouter, HTTPException, status
from sqlmodel import select
from sqlalchemy.exc import IntegrityError

from db import SessionDep
from models import Department
from structures import (
    DepartmentCreateRequest,
    DepartmentUpdateRequest,
    DepartmentResponse,
)
from auth.auth import UserQuery

router = APIRouter(tags=["departments"])


@router.get(
    "/departments",
    response_model=list[DepartmentResponse],
    status_code=status.HTTP_200_OK,
)
def list_departments(db: SessionDep, user: UserQuery):
    statement = select(Department).where(
        Department.deleted == False, Department.creator == user
    )
    department_list = db.exec(statement).all()

    return department_list


@router.post(
    "/create_department",
    response_model=DepartmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_department(data: DepartmentCreateRequest, db: SessionDep, user: UserQuery):
    # if department existed, recover the deleted instance
    statement = select(Department).where(
        Department.name == data.name.lower(),
        Department.deleted.is_(True),
        Department.creator_id == user.id,
    )
    department = db.exec(statement).first()

    if department:
        department.deleted = False
        db.add(department)
        db.commit()
        db.refresh(department)
        return department

    # No department exists, create new one
    department = Department(
        name=data.name.lower(),
        min_staff=data.min_staff,
        max_staff=data.max_staff,
        creator=user,
    )

    try:
        db.add(department)
        db.commit()
        db.refresh(department)
    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Department already exists"
        )

    return department


@router.patch(
    "/departments/{id}",
    response_model=DepartmentResponse,
    status_code=status.HTTP_200_OK,
)
def update_department(
    id, data: DepartmentUpdateRequest, db: SessionDep, user: UserQuery
):
    department = db.get(Department, id)

    if not department or department.deleted:
        raise HTTPException(
            status_code=404,
            detail="Department not found",
        )

    if not department.creator == user:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorised to modify this resource",
        )

    updates = data.model_dump(exclude_unset=True)

    for field, value in updates.items():
        setattr(department, field, value)

    db.commit()
    db.refresh(department)

    return department


@router.delete("/departments/{id}")
def delete_department(id, db: SessionDep, user: UserQuery):
    department = db.get(Department, id)

    if not department or department.deleted:
        raise HTTPException(
            status_code=404,
            detail="Department not found",
        )

    if not department.creator == user:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorised to modify this resource",
        )

    department.deleted = True

    db.commit()
    db.refresh(department)

    return department
