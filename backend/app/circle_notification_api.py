from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field, StrictBool, field_validator
from .circle_notifications import CircleNotifications
from .notification_api import Acknowledge
from .profile_api import StrictModel, local_only
from .profile_vault import InvalidLogin, Missing


class CircleScheduleConsent(StrictModel):
    time_utc: str = Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")
    consent: StrictBool
    consent_version: Literal["synthetic-circle-notifications-v1"]

    @field_validator("consent")
    @classmethod
    def required(cls, value):
        if not value:
            raise ValueError("Explicit consent required")
        return value


class RecipientConsent(StrictModel):
    consent: StrictBool
    consent_version: Literal["synthetic-circle-notifications-v1"]

    @field_validator("consent")
    @classmethod
    def required(cls, value):
        if not value:
            raise ValueError("Explicit consent required")
        return value


def circle_notification_router(vault):
    store = CircleNotifications(vault)
    router = APIRouter(prefix="/local", dependencies=[Depends(local_only)])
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

    owner = "/profiles/{profile}/circle/{share}/notifications"
    recipient = "/circle/shares/{share}/notifications"

    @router.get(owner)
    def owner_settings(profile: str, share: str, session: str = Depends(token)):
        return {"settings": call(store.settings, session, share, profile)}

    @router.put(owner, status_code=204)
    def enable(profile: str, share: str, data: CircleScheduleConsent, session: str = Depends(token)):
        call(store.owner_enable, session, profile, share, data.time_utc)
        return Response(status_code=204)

    @router.delete(owner, status_code=204)
    def disable(profile: str, share: str, session: str = Depends(token)):
        call(store.owner_disable, session, profile, share)
        return Response(status_code=204)

    @router.get(recipient)
    def recipient_settings(share: str, session: str = Depends(token)):
        return {"settings": call(store.settings, session, share)}

    @router.put(recipient, status_code=204)
    def accept(share: str, data: RecipientConsent, session: str = Depends(token)):
        call(store.recipient_consent, session, share, True)
        return Response(status_code=204)

    @router.delete(recipient, status_code=204)
    def revoke(share: str, session: str = Depends(token)):
        call(store.recipient_consent, session, share, False)
        return Response(status_code=204)

    @router.get("/circle/scheduled-notifications")
    def feed(session: str = Depends(token)):
        return {"events": call(store.feed, session)}

    @router.post("/circle/scheduled-notifications/ack", status_code=204)
    def ack(data: Acknowledge, session: str = Depends(token)):
        call(store.acknowledge, session, data.id)
        return Response(status_code=204)

    return router
