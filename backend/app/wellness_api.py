from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Response, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import StrictBool, field_validator
from .profile_api import StrictModel, local_only
from .profile_vault import InvalidLogin, Missing
from .wellness_store import WellnessStore


class WellnessCheckin(StrictModel):
    energy: Literal["low", "medium", "high", "unspecified"]
    mood: Literal["low", "steady", "good", "unspecified"]
    sleep: Literal["short", "usual", "long", "unspecified"]
    synthetic_only: StrictBool
    consent: StrictBool
    consent_version: Literal["synthetic-wellness-v1"]

    @field_validator("synthetic_only", "consent")
    @classmethod
    def required(cls, value):
        if not value:
            raise ValueError("Explicit synthetic consent required")
        return value


def wellness_router(vault):
    store = WellnessStore(vault)
    router = APIRouter(prefix="/local/profiles/{profile}/wellness", dependencies=[Depends(local_only)])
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

    @router.get("")
    def history(profile: str, before: str = Query("9999-99-99", pattern=r"^\d{4}-\d{2}-\d{2}$"),
                session: str = Depends(token)):
        return {"checkins": call(store.list, session, profile, before)}

    @router.get("/today")
    def summary(profile: str, session: str = Depends(token)):
        from .reminder_store import ReminderStore
        from .wellness_store import utc_now
        day = utc_now().date().isoformat()
        rows = call(store.list, session, profile)
        reminders = call(ReminderStore(vault).list, session, profile)
        return {"day_utc": day, "checkin": next((r for r in rows if r["day_utc"] == day), None),
                "reminder_counts": reminders["summary"]}

    @router.put("/today")
    def save(profile: str, data: WellnessCheckin, session: str = Depends(token)):
        return call(store.save, session, profile, data.model_dump(exclude={"synthetic_only", "consent", "consent_version"}))

    @router.delete("/{day}", status_code=204)
    def delete(profile: str, day: str, session: str = Depends(token)):
        call(store.delete, session, profile, day)
        return Response(status_code=204)

    return router
