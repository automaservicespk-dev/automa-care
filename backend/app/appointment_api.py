"""Local notes and a read-only map. No external booking or device access."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field, StrictBool, field_validator

from .appointment_store import AppointmentStore
from .profile_api import StrictModel, local_only
from .profile_vault import Conflict, InvalidLogin, Missing
from .reminder_store import ReminderStore


class AppointmentCreate(StrictModel):
    label: str = Field(pattern=r"^synthetic_[a-z0-9_]{1,22}$")
    day: str = Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
    time_utc: str = Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")
    synthetic_only: StrictBool
    consent: StrictBool
    consent_version: Literal["synthetic-appointment-v1"]

    @field_validator("day")
    @classmethod
    def valid_day(cls, value):
        date.fromisoformat(value)
        return value

    @field_validator("synthetic_only", "consent")
    @classmethod
    def require_true(cls, value):
        if not value:
            raise ValueError("Explicit consent and synthetic data required")
        return value


def appointment_router(vault):
    store = AppointmentStore(vault)
    reminders = ReminderStore(vault)
    router = APIRouter(prefix="/local/profiles/{profile}", dependencies=[Depends(local_only)],
                       tags=["local synthetic health map"])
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
            raise HTTPException(409, "Appointment limit reached") from None

    @router.post("/appointments", status_code=201)
    def create(profile: str, data: AppointmentCreate, session: str = Depends(token)):
        return call(store.create, session, profile, data.label, data.day, data.time_utc)

    @router.get("/appointments")
    def list_appointments(profile: str, session: str = Depends(token)):
        return {"appointments": call(store.list, session, profile)}

    @router.post("/appointments/{appointment}/cancel", status_code=204)
    def cancel(profile: str, appointment: str, session: str = Depends(token)):
        call(store.cancel, session, profile, appointment)
        return Response(status_code=204)

    @router.delete("/appointments/{appointment}", status_code=204)
    def delete(profile: str, appointment: str, session: str = Depends(token)):
        call(store.delete, session, profile, appointment)
        return Response(status_code=204)

    @router.get("/health-map")
    def health_map(profile: str, session: str = Depends(token)):
        appointments = call(store.list, session, profile)
        today = call(reminders.list, session, profile)
        entries = [{"kind": "appointment", "id": item["id"], "label": item["label"],
                    "day": item["day"], "time_utc": item["time_utc"], "status": item["status"]}
                   for item in appointments]
        entries.extend({"kind": "reminder", "id": item["id"], "label": item["label"],
                        "day": today["day_utc"], "time_utc": item["time_utc"], "status": item["status"]}
                       for item in today["reminders"])
        return {"entries": sorted(entries, key=lambda item: (item["day"], item["time_utc"], item["id"])),
                "day_utc": today["day_utc"]}

    return router
