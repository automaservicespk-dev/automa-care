from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field, StrictBool, field_validator
from .notification_store import NotificationStore
from .profile_api import StrictModel, local_only
from .profile_vault import InvalidLogin, Missing


class NotificationConsent(StrictModel):
    summary_time_utc: str = Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")
    consent: StrictBool
    consent_version: Literal["synthetic-notifications-v1"]

    @field_validator("consent")
    @classmethod
    def require_consent(cls, value):
        if not value:
            raise ValueError("Explicit consent required")
        return value


class Acknowledge(StrictModel):
    id: str = Field(min_length=1, max_length=100)


def notification_router(vault):
    store = NotificationStore(vault)
    router = APIRouter(prefix="/local/profiles/{profile}/notifications", dependencies=[Depends(local_only)])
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
    def feed(profile: str, session: str = Depends(token)):
        return {"events": call(store.events, session, profile)}

    @router.get("/settings")
    def settings(profile: str, session: str = Depends(token)):
        return {"settings": call(store.preferences, session, profile)}

    @router.put("/settings", status_code=204)
    def enable(profile: str, data: NotificationConsent, session: str = Depends(token)):
        call(store.enable, session, profile, data.summary_time_utc)
        return Response(status_code=204)

    @router.delete("/settings", status_code=204)
    def disable(profile: str, session: str = Depends(token)):
        call(store.disable, session, profile)
        return Response(status_code=204)

    @router.post("/ack", status_code=204)
    def ack(profile: str, data: Acknowledge, session: str = Depends(token)):
        call(store.acknowledge, session, profile, data.id)
        return Response(status_code=204)

    return router
