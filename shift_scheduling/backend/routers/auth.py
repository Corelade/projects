"Admin auth: sign up, sign in, token refresh, forgot/reset password and security questions"

import re
import secrets

from fastapi import APIRouter, HTTPException, status
from sqlmodel import select, func
from sqlalchemy.exc import IntegrityError

from db import SessionDep
from models import User, SecurityQuestions, SecurityQuestionAnswer
from structures import (
    ForgotPasswordData,
    ResetQuestionResponse,
    ResetAnswerData,
    ResetPasswordData,
    SecurityQuestionCreate,
)
from structs.auth_struct import AuthResponse, Credentials
from auth.auth import (
    get_password_hash,
    get_user,
    verify_password,
    UserQuery,
    PortalQuery,
    create_reset_token,
    user_from_reset_token,
)
from auth.helpers import validate_password, admin_auth_response, staff_auth_response

router = APIRouter(tags=["auth"])


@router.post("/auth/signup", status_code=status.HTTP_201_CREATED)
def signup(data: Credentials, db: SessionDep):
    username = data.username.lower().strip()
    password = data.password.lower().strip()

    USERNAME_PATTERN = r"^[a-zA-Z][a-zA-Z0-9._-]*$"

    validate_password(password)

    if not re.fullmatch(USERNAME_PATTERN, username):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid username",
        )

    try:
        hashed_password = get_password_hash(password)
        user = User(username=username, password=hashed_password)
        db.add(user)
        db.commit()

    except IntegrityError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username is not available",
        )

    return


@router.post("/auth/login", response_model=AuthResponse)
def login(data: Credentials, db: SessionDep):
    "This is to return a token user will use in subsequent requests"
    user = get_user(data.username, db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Invalid credentials"
        )

    if not verify_password(data.password, user.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials"
        )

    return admin_auth_response(user)


@router.post("/auth/refresh", response_model=AuthResponse)
def refresh_token(viewer: PortalQuery):
    "Swap a still-valid token (admin or staff) for a fresh one, so an active session doesn't expire"
    if viewer.staff:
        return staff_auth_response(viewer.staff)
    return admin_auth_response(viewer.user)


# ---------------------------------------------------------------------------
# Forgot / reset password
# ---------------------------------------------------------------------------

INVALID_RESET = "This reset has expired. Start again from Forgot password."


@router.post("/auth/forgot-password", response_model=ResetQuestionResponse)
def forgot_password(data: ForgotPasswordData, db: SessionDep):
    "Start a password reset: one of the user's security questions, picked at random"
    user = get_user(data.username.strip(), db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No account with that username",
        )

    answer = db.exec(
        select(SecurityQuestionAnswer)
        .where(SecurityQuestionAnswer.user_id == user.id)
        .order_by(func.random())
    ).first()
    if not answer:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This account has no security questions set, so its password can't be reset",
        )

    return {
        "token": create_reset_token(user, answer.security_question_id),
        "question": answer.security_question.question,
    }


def verify_reset_answer(data: ResetAnswerData, db) -> User:
    "The user a reset is for, once the token is valid and the answer matches"
    reset = user_from_reset_token(data.token, db)
    if reset is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=INVALID_RESET)
    user, question_id = reset

    stored = db.exec(
        select(SecurityQuestionAnswer).where(
            SecurityQuestionAnswer.user_id == user.id,
            SecurityQuestionAnswer.security_question_id == question_id,
        )
    ).first()
    # Answers are saved lowercased by /set-security-questions
    given = data.answer.strip().lower()
    if not stored or not secrets.compare_digest(
        given.encode(), stored.answer.strip().lower().encode()
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="That answer doesn't match",
        )
    return user


@router.post("/auth/forgot-password/verify")
def verify_forgot_password_answer(data: ResetAnswerData, db: SessionDep):
    "Check the security answer before asking for a new password"
    verify_reset_answer(data, db)
    return {"success": True}


@router.post("/auth/reset-password")
def reset_password(data: ResetPasswordData, db: SessionDep):
    "Re-checks the answer rather than trusting the verify step happened"
    user = verify_reset_answer(data, db)
    validate_password(data.password)

    user.password = get_password_hash(data.password)
    db.add(user)
    db.commit()

    return {"success": True}


# ---------------------------------------------------------------------------
# Security questions
# ---------------------------------------------------------------------------


@router.get("/check-security-questions", response_model=bool)
def has_security_questions(db: SessionDep, user: UserQuery):
    "to check if a user has set security questions"
    statement = select(SecurityQuestionAnswer).where(
        SecurityQuestionAnswer.user_id == user.id
    )

    questions = db.exec(statement).first()

    if not questions:
        return False
    return True


@router.get("/security-questions", response_model=list[SecurityQuestions])
def security_questions(db: SessionDep):
    statement = select(SecurityQuestions)
    questions = db.exec(statement).all()

    return questions


@router.post("/set-security-questions")
def set_security_question_answer(
    db: SessionDep, user: UserQuery, data: SecurityQuestionCreate
):
    "for saving answer to security question"

    # check if the user has previously set answers
    statement = select(SecurityQuestionAnswer).where(
        SecurityQuestionAnswer.user_id == user.id
    )

    questions = db.exec(statement).first()
    if questions:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Security questions have been set already",
        )

    security_questions_answer = [d.model_dump() for d in data.answers]

    answer_instances = []
    for question_answer in security_questions_answer:
        sqa = SecurityQuestionAnswer(
            security_question_id=question_answer['security_question_id'],
            user_id=user.id,
            answer=question_answer['answer'].lower()
        )
        answer_instances.append(sqa)

    db.add_all(answer_instances)
    db.commit()

    return {
        'success': True
    }
