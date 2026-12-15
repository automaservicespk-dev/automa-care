"""Loopback-only API for explicitly synthetic local profiles."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, SecretStr, StrictBool, field_validator

from .profile_vault import Busy, Conflict, InvalidLogin, Missing, ProfileVault


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Credentials(StrictModel):
    handle: str = Field(pattern=r"^synthetic_[a-z0-9_]{1,22}$")
    password: SecretStr

    @field_validator("password")
    @classmethod
    def password_length(cls, value: SecretStr) -> SecretStr:
        if not 12 <= len(value.get_secret_value()) <= 128:
            raise ValueError("Password length must be between 12 and 128")
        return value


class ProfileData(StrictModel):
    label: str = Field(pattern=r"^synthetic_[a-z0-9_]{1,24}$")
    age_band: Literal["child", "adult", "older_adult", "unspecified"]
    synthetic_only: StrictBool

    @field_validator("synthetic_only")
    @classmethod
    def synthetic_required(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Synthetic data required")
        return value


class ProfileCreate(ProfileData):
    consent: StrictBool
    consent_version: Literal["synthetic-profile-v1"]

    @field_validator("consent")
    @classmethod
    def consent_required(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Explicit consent required")
        return value


def local_only(request: Request):
    host = request.url.hostname
    peer = request.client.host if request.client else None
    if host not in {"127.0.0.1", "localhost", "::1"} or peer not in {"127.0.0.1", "::1"}:
        raise HTTPException(403, "Local access required")
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/"):
        raise HTTPException(403, "Origin rejected")


def profile_router(vault: ProfileVault) -> APIRouter:
    router = APIRouter(prefix="/local", dependencies=[Depends(local_only)], tags=["local synthetic profiles"])
    bearer = HTTPBearer(auto_error=False)

    def token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
        if not credentials or credentials.scheme.lower() != "bearer" or len(credentials.credentials) > 128:
            raise HTTPException(401, "Session required")
        return credentials.credentials

    def call(operation, *args):
        try:
            return operation(*args)
        except InvalidLogin:
            raise HTTPException(401, "Invalid credentials or session") from None
        except Missing:
            raise HTTPException(404, "Profile not found") from None
        except Conflict:
            raise HTTPException(409, "Handle exists or profile limit reached") from None
        except Busy:
            raise HTTPException(429, "Try again later", headers={"Retry-After": "60"}) from None

    @router.post("/accounts", status_code=201)
    def register(data: Credentials):
        call(vault.register, data.handle, data.password.get_secret_value())
        return {"created": True}

    @router.post("/sessions", status_code=201)
    def login(data: Credentials):
        return {"token": call(vault.login, data.handle, data.password.get_secret_value()),
                "expires_in": vault.session_seconds}

    @router.delete("/sessions/current", status_code=204)
    def logout(session: str = Depends(token)):
        call(vault._session, session)
        vault.logout(session)
        return Response(status_code=204)

    @router.post("/profiles", status_code=201)
    def create(data: ProfileCreate, session: str = Depends(token)):
        payload = data.model_dump(exclude={"consent", "consent_version"})
        return call(vault.create_profile, session, payload, data.consent_version)

    @router.get("/profiles")
    def list_profiles(session: str = Depends(token)):
        return {"profiles": call(vault.list_profiles, session)}

    @router.put("/profiles/{profile}")
    def update(profile: str, data: ProfileData, session: str = Depends(token)):
        return call(vault.update_profile, session, profile, data.model_dump())

    @router.delete("/profiles/{profile}", status_code=204)
    def revoke(profile: str, session: str = Depends(token)):
        call(vault.revoke_profile, session, profile)
        return Response(status_code=204)

    @router.get("/consent")
    def consent(session: str = Depends(token)):
        return {"events": call(vault.consent_history, session)}

    return router
