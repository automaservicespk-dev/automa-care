"""Synthetic reminder endpoints for authenticated local profiles."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field, StrictBool, field_validator

from .profile_api import StrictModel, local_only
from .profile_vault import Conflict, InvalidLogin, Missing
from .reminder_store import ReminderStore


class ReminderCreate(StrictModel):
    label: str = Field(pattern=r"^synthetic_[a-z0-9_]{1,22}$")
    time_utc: str = Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")
    synthetic_only: StrictBool
    consent: StrictBool
    consent_version: Literal["synthetic-reminder-v1"]

    @field_validator("synthetic_only", "consent")
    @classmethod
    def require_true(cls, value):
        if not value:
            raise ValueError("Explicit consent and synthetic data required")
        return value


class ReminderMark(StrictModel):
    status: Literal["done", "skipped"]


def reminder_router(vault):
    store = ReminderStore(vault)
    router = APIRouter(prefix="/local/profiles/{profile}/reminders",
                       dependencies=[Depends(local_only)], tags=["local synthetic reminders"])
    bearer = HTTPBearer(auto_error=False)

    def token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        if not credentials or credentials.scheme.lower() != "bearer" or len(credentials.credentials) > 128:
            raise HTTPException(401, "Session required")
        return credentials.credentials

    def call(operation, *args):
        try:
            return operation(*args)
        except InvalidLogin:
            raise HTTPException(401, "Invalid session") from None
        except Missing:
            raise HTTPException(404, "Resource not found") from None
        except Conflict:
            raise HTTPException(409, "Reminder limit reached or reminder not due") from None

    @router.get("")
    def list_reminders(profile: str, session: str = Depends(token)):
        return call(store.list, session, profile)

    @router.post("", status_code=201)
    def create(profile: str, data: ReminderCreate, session: str = Depends(token)):
        return call(store.create, session, profile, data.label, data.time_utc)

    @router.put("/{reminder}/today", status_code=204)
    def mark(profile: str, reminder: str, data: ReminderMark, session: str = Depends(token)):
        call(store.mark, session, profile, reminder, data.status)
        return Response(status_code=204)

    @router.delete("/{reminder}", status_code=204)
    def delete(profile: str, reminder: str, session: str = Depends(token)):
        call(store.delete, session, profile, reminder)
        return Response(status_code=204)

    return router
