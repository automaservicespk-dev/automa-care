"""Local synthetic Care Circle permissions. Sharing requires two explicit actions."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field, SecretStr, StrictBool, field_validator

from .circle_store import CircleDenied, CircleStore
from .profile_api import StrictModel, local_only
from .profile_vault import Conflict, InvalidLogin, Missing, ProfileVault


class CircleInvite(StrictModel):
    recipient_handle: str = Field(pattern=r"^synthetic_[a-z0-9_]{1,22}$")
    consent: StrictBool
    consent_version: Literal["synthetic-circle-v1"]

    @field_validator("consent")
    @classmethod
    def require_consent(cls, value):
        if not value:
            raise ValueError("Explicit consent required")
        return value


class CircleCode(StrictModel):
    code: SecretStr = Field(min_length=43, max_length=43)


class CircleAccept(CircleCode):
    consent: StrictBool
    consent_version: Literal["synthetic-circle-v1"]

    @field_validator("consent")
    @classmethod
    def require_consent(cls, value):
        if not value:
            raise ValueError("Explicit consent required")
        return value


def circle_router(vault: ProfileVault):
    store = CircleStore(vault)
    router = APIRouter(prefix="/local", dependencies=[Depends(local_only)], tags=["local synthetic circle"])
    bearer = HTTPBearer(auto_error=False)

    def token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        if not credentials or credentials.scheme.lower() != "bearer" or len(credentials.credentials) > 128:
            raise HTTPException(401, "Session required")
        return credentials.credentials

    def call(operation, *args, **kwargs):
        try:
            return operation(*args, **kwargs)
        except InvalidLogin:
            raise HTTPException(401, "Invalid session") from None
        except Missing:
            raise HTTPException(404, "Resource not found") from None
        except CircleDenied:
            raise HTTPException(403, "Share code rejected") from None
        except Conflict:
            raise HTTPException(409, "Share limit or duplicate invitation") from None

    @router.post("/profiles/{profile}/circle", status_code=201)
    def invite(profile: str, data: CircleInvite, session: str = Depends(token)):
        return call(store.invite, session, profile, data.recipient_handle)

    @router.get("/profiles/{profile}/circle")
    def owned(profile: str, session: str = Depends(token)):
        return {"shares": call(store.owned, session, profile)}

    @router.delete("/profiles/{profile}/circle/{share}", status_code=204)
    def revoke(profile: str, share: str, session: str = Depends(token)):
        call(store.close, session, share, owner_profile=profile)
        return Response(status_code=204)

    @router.get("/circle/inbox")
    def inbox(session: str = Depends(token)):
        return {"shares": call(store.inbox, session)}

    @router.get("/circle/audit")
    def audit(session: str = Depends(token)):
        return {"events": call(store.audit, session)}

    @router.get("/circle/notifications")
    def notifications(session: str = Depends(token)):
        return {"events": call(store.notifications, session)}

    @router.post("/circle/shares/{share}/accept", status_code=204)
    def accept(share: str, data: CircleAccept, session: str = Depends(token)):
        call(store.accept, session, share, data.code.get_secret_value())
        return Response(status_code=204)

    @router.post("/circle/shares/{share}/summary")
    def summary(share: str, data: CircleCode, session: str = Depends(token)):
        return call(store.read, session, share, data.code.get_secret_value())

    @router.delete("/circle/shares/{share}", status_code=204)
    def decline(share: str, session: str = Depends(token)):
        call(store.close, session, share)
        return Response(status_code=204)

    return router
