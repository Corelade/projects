"""
App entry point: creates the FastAPI app, sets up CORS and plugs in the routers.

Endpoints live in routers/, one file per area:
    auth.py           admin sign up / sign in / password reset / security questions
    portal_auth.py    staff portal sign in, create password, reset password
    portal.py         staff portal views: profile, schedule, availability, notifications
    schedule.py       admin schedule: view, generate, edit a cell
    staff.py          admin staff management
    departments.py    admin department management
    availability.py   admin review of availability requests
    notifications.py  admin notifications
    chat.py           AskAI websocket

Helpers used by more than one router are in services/ and auth/helpers.py.
"""

from contextlib import asynccontextmanager
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from db import create_db_and_tables
from routers import (
    auth,
    portal_auth,
    portal,
    schedule,
    staff,
    departments,
    availability,
    notifications,
    chat,
)

# logging.basicConfig(level=logging.INFO)
# logger = logging.getLogger(__name__)

# python3 -m fastapi dev api.py for running server


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup logic
    create_db_and_tables()
    yield

    # Shutdown logic
    # print("Shutting down app")


app = FastAPI(lifespan=lifespan)


origins = [
    # "http://localhost:5173",
    os.getenv("FRONTEND_URL"),
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth.router)
app.include_router(portal_auth.router)
app.include_router(portal.router)
app.include_router(schedule.router)
app.include_router(staff.router)
app.include_router(departments.router)
app.include_router(availability.router)
app.include_router(notifications.router)
app.include_router(chat.router)
