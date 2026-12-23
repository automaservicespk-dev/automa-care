"""Local-only synthetic OCR and explicitly reviewed encrypted report history."""
from contextlib import closing
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field, StrictBool, field_validator
from starlette.concurrency import run_in_threadpool

from .profile_api import StrictModel, local_only
from .profile_vault import Conflict, InvalidLogin, Missing, ProfileVault
from .report_history import ReportHistory, ReviewTickets, VERSION, extract_fields
from .report_ocr import InvalidImage, MAX_BYTES, OcrBusy, OcrUnavailable, TesseractOcr


class ReportFields(StrictModel):
    test: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9 ./%+_-]+$")
    result: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9 ./%+_<>=-]+$")
    units: str = Field(max_length=80, pattern=r"^[A-Za-z0-9 ./%+_=-]*$")
    reference_range: str = Field(max_length=80, pattern=r"^[A-Za-z0-9 ./%+_<>==-]*$")


class ReportReview(StrictModel):
    ticket: str = Field(min_length=20, max_length=128)
    fields: ReportFields
    verified: StrictBool
    synthetic_only: StrictBool
    consent: StrictBool
    consent_version: Literal["synthetic-report-history-v1"]

    @field_validator("verified", "synthetic_only", "consent")
    @classmethod
    def explicit(cls, value):
        if not value:
            raise ValueError("Verification and consent required")
        return value


def report_router(vault: ProfileVault, engine: TesseractOcr | None = None) -> APIRouter:
    router = APIRouter(prefix="/local/profiles/{profile}/reports", dependencies=[Depends(local_only)],
                       tags=["local synthetic reports"])
    bearer = HTTPBearer(auto_error=False)
    history, tickets = ReportHistory(vault), ReviewTickets()

    def token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        if not credentials or credentials.scheme.lower() != "bearer" or len(credentials.credentials) > 128:
            raise HTTPException(401, "Session required")
        try:
            vault._session(credentials.credentials)
        except InvalidLogin:
            raise HTTPException(401, "Invalid session") from None
        return credentials.credentials

    def call(operation, *args):
        try:
            return operation(*args)
        except InvalidLogin:
            raise HTTPException(401, "Invalid session") from None
        except Missing:
            raise HTTPException(404, "Profile or review not found") from None
        except Conflict:
            raise HTTPException(409, "Report or review limit reached") from None

    @router.post("/scan")
    async def scan(profile: str, request: Request, session: str = Depends(token)):
        owner = vault._session(session).owner
        with closing(vault._connect()) as con:
            if not con.execute("SELECT 1 FROM profiles WHERE id=? AND owner=?", (profile, owner)).fetchone():
                raise HTTPException(404, "Profile not found")
        if engine is None:
            raise HTTPException(503, "Local OCR unavailable")
        if (request.headers.get("content-type", "").lower() != "image/png"
                or request.headers.get("x-synthetic-only") != "true"
                or request.headers.get("x-consent-version") != "synthetic-ocr-v1"):
            raise HTTPException(422, "Synthetic PNG consent required")
        length = request.headers.get("content-length")
        if length is not None:
            try:
                declared = int(length)
            except ValueError:
                raise HTTPException(400, "Invalid length") from None
            if declared < 0 or declared > MAX_BYTES:
                raise HTTPException(413, "Image too large")
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_BYTES:
                raise HTTPException(413, "Image too large")
            body.extend(chunk)
        try:
            result = await run_in_threadpool(engine.scan, bytes(body))
        except InvalidImage:
            raise HTTPException(422, "Invalid synthetic image") from None
        except OcrBusy:
            raise HTTPException(429, "OCR is busy") from None
        except OcrUnavailable:
            raise HTTPException(503, "Local OCR unavailable") from None
        result["fields"] = extract_fields(result["text"])
        result["review_ticket"] = call(tickets.issue, owner, profile)
        return result

    @router.get("")
    def list_reports(profile: str, session: str = Depends(token)):
        return {"reports": call(history.list, session, profile)}

    @router.post("", status_code=201)
    def save(profile: str, data: ReportReview, session: str = Depends(token)):
        owner = vault._session(session).owner
        return call(tickets.save, data.ticket, owner, profile,
                    lambda: history.save(session, profile, data.fields.model_dump()))

    @router.delete("/{report}", status_code=204)
    def delete(profile: str, report: str, session: str = Depends(token)):
        call(history.delete, session, profile, report)
        return Response(status_code=204)

    return router
